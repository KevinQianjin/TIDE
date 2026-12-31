"""Full connected, pressure-driven Hong Kong proxy network. Each of the 31
minute states is a separate EPANET solve, including a second solve at intervention.
WSD service-reservoir locations are public. All heads and connections are modelled.
"""

import os
import ctypes as ct
from pathlib import Path
import numpy as np
from common import scratch, TIMES
from supply import toolkit
from city_native import lib
from city_map import arrays, lateral


def make_deck(net, ports, coords):
    d = net
    lines = ["[TITLE]", "TIDE - Hong Kong integrated service model", "[JUNCTIONS]"]
    z = d["elevation"]
    lines += [f"J{k} {h:.4f} {v:.7f}" for k, (h, v) in enumerate(zip(z, d["demand"]))]
    taps = {}
    for i in ports:
        dist, f, _ = lateral("supply", i, coords[i])
        level = z[d["a"][i]] * (1.0 - f) + z[d["b"][i]] * f
        lines.append(f"T{i} {level:.3f} 0")
        lines.append(f"M{i} {level:.3f} 0")
        taps[i] = (dist, f)
    lines += ["[RESERVOIRS]", f"S {d['head'][0]}", "[PIPES]"]
    # Preserve ordering for all host IDs and append second halves last.
    extras = []
    for i, (a, b, length, diam) in enumerate(zip(d["a"], d["b"], d["length"], d["diameter"])):
        if i not in taps:
            lines.append(f"P{i} J{a} J{b} {length:.6f} {diam} 120 0 Open")
            continue
        dist, f = taps[i]
        lines.append(f"P{i} J{a} T{i} {length * f:.6f} {diam} 120 0 Open")
        extras.append(f"B{i} T{i} J{b} {length * (1.0 - f):.6f} {diam} 120 0 Open")
        # A dashed off-network service has its own head loss, not an offset icon.
        branch = max(80, min(int(diam), 150))
        extras.append(f"C{i} T{i} M{i} {max(1.0, dist):.4f} {branch} 120 0 Open")
    lines += extras
    for j, i in enumerate(d["feed"]):
        lines.append(f"F{j} S J{i} 100 900 130 0 Open")
    lines += [
        "[OPTIONS]",
        "UNITS LPS",
        "HEADLOSS H-W",
        "DEMAND MODEL PDA",
        "MINIMUM PRESSURE 0",
        "REQUIRED PRESSURE 15",
        "PRESSURE EXPONENT 0.5",
        "EMITTER EXPONENT 0.5",
        "ACCURACY 0.000001",
        "TRIALS 180",
        "UNBALANCED STOP",
        "[TIMES]",
        "DURATION 0",
        "[REPORT]",
        "STATUS NO",
        "SUMMARY NO",
        "[END]",
    ]
    return "\n".join(lines) + "\n"


class Grid:
    def __init__(self, world):
        self.net = arrays("supply")
        self.levels, self.coords, loads, _ = world
        self.load = float(loads[0]) * 0.01
        self.api = toolkit()
        self.c = lib()
        self.ports = np.flatnonzero(self.levels).astype("i")
        self.n = len(self.net["a"])
        self.m = len(self.net["node"])
        self.h = ct.c_void_p()
        self.opened = False
        self.hyd = False
        self.cache = {}
        self.prev = None

    def check(self, status):
        if status:
            msg = ct.create_string_buffer(400)
            self.api.EN_geterror(status, msg, 400)
            raise RuntimeError("EPANET " + str(status) + " " + msg.value.decode(errors="replace"))

    def call(self, method, *args):
        self.check(getattr(self.api, "EN_" + method)(self.h, *args))

    def __enter__(self):
        self.work = scratch()
        folder = Path(self.work.name)
        try:
            inp = folder / "hk.inp"
            inp.write_text(make_deck(self.net, self.ports, self.coords), encoding="ascii")
            self.check(self.api.EN_createproject(ct.byref(self.h)))
            self.call(
                "open",
                os.fsencode(os.path.relpath(inp)),
                os.fsencode(os.path.relpath(folder / "hk.rpt")),
                b"",
            )
            self.opened = True
            self.call("openH")
            self.hyd = True

            def ids(kind, prefix, indices):
                result = np.empty(len(indices), "i")
                k = ct.c_int()
                for ix, i in enumerate(indices):
                    self.call("get" + kind + "index", (prefix + str(i)).encode(), ct.byref(k))
                    result[ix] = k.value
                return result

            self.j = ids("node", "J", range(self.m))
            self.meters = ids("node", "M", self.ports)
            self.host = ids("link", "P", range(self.n))
            self.service = ids("link", "C", self.ports)
            self.inlets = ids("link", "F", range(len(self.net["feed"])))
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def __exit__(self, *_):
        try:
            if self.h.value:
                if self.hyd:
                    self.api.EN_closeH(self.h)
                if self.opened:
                    self.api.EN_close(self.h)
                self.api.EN_deleteproject(self.h)
        finally:
            self.work.cleanup()

    def get(self, idx, code, link=False):
        v = np.empty(len(idx), float)
        if len(idx):
            self.check(
                self.c.values(
                    self.api.EN_getlinkvalue if link else self.api.EN_getnodevalue,
                    self.h,
                    len(idx),
                    idx,
                    code,
                    v,
                )
            )
        return v

    def set(self, idx, code, values):
        if len(idx) != len(values):
            raise ValueError("Hydraulic parameter count mismatch")
        if len(idx):
            self.check(
                self.c.node_set(
                    self.api.EN_setnodevalue,
                    self.h,
                    len(idx),
                    idx,
                    code,
                    np.ascontiguousarray(values, "d"),
                )
            )

    def solve(self, t, level):
        state = level[self.ports].tobytes()
        key = (t, state)
        if key in self.cache:
            return self.cache[key]
        if state != self.prev:
            self.set(self.meters, 3, self.net["emitter"][self.ports] * level[self.ports])
            self.prev = state
        self.set(self.j, 1, self.net["demand"] * self.load * (1.0 + 0.23 * t / 30))
        self.call("initH", 10)
        self.call("runH", ct.byref(ct.c_long()))
        pressure = self.get(self.j, 11)
        flow = self.get(self.host, 8, True)
        leak = np.zeros(self.n)
        leak[self.ports] = np.maximum(0, self.get(self.service, 8, True))
        leak[(leak < 1.0e-6) | (level <= 0)] = 0.0
        demand = self.get(self.j, 9).sum()
        supply = self.get(self.inlets, 8, True).sum()
        loss = leak.sum()
        p = (pressure[self.net["a"]] + pressure[self.net["b"]]) * 0.5
        p[self.ports] = self.get(self.meters, 11)
        if not np.isfinite(p).all() or not np.isfinite(flow).all() or not np.isfinite(loss):
            raise RuntimeError("EPANET produced a non-finite state")
        err = abs(supply - demand - loss) / max(supply, 0.001)
        self.cache[key] = (
            dict(
                t=t,
                low=int((p < 15).sum()),
                minimum=round(float(p.min()), 3),
                loss=round(float(loss), 5),
                inlet=round(float(supply), 5),
                delivered=round(float(demand), 5),
                error=round(float(err), 10),
            ),
            p.astype("f"),
            flow.astype("f"),
            leak.astype("f"),
        )
        return self.cache[key]

    def run(self, action, *, progress=None):
        lag = action.get("delay", 99) if action.get("work") else 99
        residual = np.asarray(action.get("after", self.levels), float)
        prev = None
        volume = 0.0
        frames = []
        samples = []
        for t in TIMES:
            state = self.solve(t, self.levels if t <= lag else residual)
            if prev is not None:
                volume += 0.03 * (prev + state[0]["loss"])
            if t == lag:
                state = self.solve(t, residual)
            prev = state[0]["loss"]
            frames.append(dict(**state[0], lost=round(volume, 3)))
            samples.append(state[1:])
            if progress:
                progress("pressure", int(t))
        final = frames[-1]
        return dict(
            frames=frames,
            metrics=dict(
                volume=round(volume, 3),
                minimum=min(f["minimum"] for f in frames),
                pressure=final["minimum"],
                low=final["low"],
                loss=final["loss"],
                error=max(f["error"] for f in frames),
            ),
            arrays=np.array(samples, "f"),
            surface=[],
        )
