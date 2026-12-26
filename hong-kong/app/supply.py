"""Pressure-driven distribution, using the OWA EPANET 2.2 project API.

Each mapped reach contains a service test point. At the point an unknown leak
is a pressure-dependent emitter. The public road layout is not WSD network data.
"""

import ctypes as ct
from ctypes import c_int as I, c_double as D, c_char_p as S, c_void_p as H, byref
from functools import lru_cache
from pathlib import Path
import numpy as np
import os
from common import NATIVE, TIMES, leak_coefficient, scratch, simple


@lru_cache(maxsize=1)
def toolkit():
    dll = ct.CDLL(str(NATIVE / "epanet22.dll"))
    for name, types in dict(
        createproject=[ct.POINTER(H)],
        deleteproject=[H],
        open=[H, S, S, S],
        close=[H],
        openH=[H],
        closeH=[H],
        initH=[H, I],
        runH=[H, ct.POINTER(ct.c_long)],
        getversion=[ct.POINTER(I)],
        geterror=[I, S, I],
        getnodeindex=[H, S, ct.POINTER(I)],
        getlinkindex=[H, S, ct.POINTER(I)],
        getnodevalue=[H, I, I, ct.POINTER(D)],
        setnodevalue=[H, I, I, D],
        getlinkvalue=[H, I, I, ct.POINTER(D)],
    ).items():
        f = getattr(dll, "EN_" + name)
        f.argtypes = types
        f.restype = I
    return dll


def version():
    v = I()
    toolkit().EN_getversion(byref(v))
    return v.value


def deck(z):
    lines = ["[TITLE]", "TIDE HK - synthetic district service", "[JUNCTIONS]"]
    for i, v in enumerate(z["nodes"][1:], 1):
        lines.append(f"J{i} {v['elevation']} {v['demand']}")
    for i, v in enumerate(z["links"]):
        lines.append(f"M{i} {v['elevation']} 0")
    lines += ["[RESERVOIRS]", f"J0 {z['head']}", "[PIPES]"]
    for i, e in enumerate(z["links"]):
        # Roughness, feeder classification and service diameter are engineering assumptions.
        a = e["a"]
        b = e["b"]
        half_length = e["l"] * 0.5
        d = e["d"]
        lines.extend(
            [
                f"A{i} J{a} M{i} {half_length:.3f} {d} 120 0 Open",
                f"B{i} M{i} J{b} {half_length:.3f} {d} 120 0 Open",
            ]
        )
    lines += [
        "[OPTIONS]",
        "UNITS LPS",
        "HEADLOSS H-W",
        "DEMAND MODEL PDA",
        "MINIMUM PRESSURE 0",
        "REQUIRED PRESSURE 15",
        "PRESSURE EXPONENT 0.5",
        "EMITTER EXPONENT 0.5",
        "ACCURACY 0.00001",
        "TRIALS 160",
        "UNBALANCED STOP",
        "[TIMES]",
        "DURATION 0",
        "[REPORT]",
        "STATUS NO",
        "SUMMARY NO",
        "[END]",
    ]
    return "\n".join(lines) + "\n"


class Model:
    def __init__(self, z):
        self.z = z
        self.api = toolkit()
        self.h = H()
        self.opened = False
        self.hyd = False
        self.folder = None

    def call(self, key, *args):
        status = getattr(self.api, "EN_" + key)(self.h, *args)
        if status:
            msg = ct.create_string_buffer(360)
            self.api.EN_geterror(status, msg, 360)
            raise RuntimeError(
                "EPANET " + key + " " + str(status) + " " + msg.value.decode(errors="replace")
            )

    def __enter__(self):
        self.folder = scratch()
        folder = Path(self.folder.name)
        try:
            (folder / "p.inp").write_text(deck(self.z), encoding="ascii")
            self.api.EN_createproject(byref(self.h))
            if not self.h.value:
                raise RuntimeError("EPANET project not created")
            # Native ANSI I/O accepts relative names even in a Chinese user profile.
            self.call(
                "open", *[os.fsencode(os.path.relpath(folder / f)) for f in ("p.inp", "p.rpt")], b""
            )
            self.opened = True
            self.call("openH")
            self.hyd = True

            def index(prefix, n, kind="node"):
                ids = []
                for i in range(n):
                    idx = I()
                    self.call("get" + kind + "index", (prefix + str(i)).encode(), byref(idx))
                    ids.append(idx.value)
                return ids

            self.j = index("J", len(self.z["nodes"]))[1:]
            self.mid = index("M", len(self.z["links"]))
            self.inlet = index("A", len(self.mid), "link")
            self.outlet = index("B", len(self.mid), "link")
            return self
        except:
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
            if self.folder:
                self.folder.cleanup()

    def run(self, faults, load):
        for i, c in zip(
            self.mid, leak_coefficient(faults) * (0.14 if self.z["base"] == "figure3" else 1)
        ):
            self.call("setnodevalue", i, 3, float(c))
        for i, v in zip(self.j, self.z["nodes"][1:]):
            self.call(
                "setnodevalue",
                i,
                1,
                float(v["demand"]) * load * (0.20 if self.z["base"] == "figure3" else 1),
            )
        self.call("initH", 10)
        self.call("runH", byref(ct.c_long()))

        def get(ids, k, src="node"):
            values = np.empty(len(ids))
            for n, i in enumerate(ids):
                v = D()
                self.call("get" + src + "value", i, k, byref(v))
                values[n] = v.value
            return values

        p = get(self.mid, 11)
        pin = get(self.inlet, 8, "link")
        pout = get(self.outlet, 8, "link")
        lost = np.maximum(0, (pin - pout))
        used = get(self.j, 9)
        supply = sum(
            (1 if e["a"] == 0 else 0) * pin[k] - (1 if e["b"] == 0 else 0) * pout[k]
            for k, e in enumerate(self.z["links"])
        )
        check = abs(supply - used.sum() - lost.sum())
        return dict(
            pressure=simple(p, 3),
            flow=simple(pin, 4),
            leak=simple(lost, 4),
            low=int(np.sum(p < 15)),
            minimum=round(float(p.min()), 2),
            loss=round(float(lost.sum()), 4),
            inlet=round(float(supply), 4),
            delivered=round(float(used.sum()), 4),
            error=round(float(check / max(0.001, supply)), 8),
        )


def simulate(z, faults, loads, plan=None):
    """Minute snapshots plus exact intervention transition for the volume integral."""
    plan = plan or {}
    lag = plan.get("delay", 999)
    residual = np.array(plan.get("after", faults))

    # A district-scale demand pulse, shared identically across all counterfactuals.
    def multiplier(m):
        return float(np.clip(np.mean(loads) / 100, 0.72, 1.30)) * (1 + 0.23 * m / 30)

    with Model(z) as model:
        snapshots = []
        lossVolume = 0
        last = None
        for t in sorted(set(TIMES) | ({lag} if 0 < lag < 30 else set())):
            if t <= lag:
                side = model.run(faults, multiplier(t))
            else:
                side = model.run(residual, multiplier(t))
            if last is not None:
                lossVolume += (t - last[0]) * 60 * 0.0005 * (last[1] + side["loss"])
            if t == lag:
                side = model.run(residual, multiplier(t))
            last = t, side["loss"]
            if t in TIMES:
                snapshots.append(dict(t=t, **side, lost=round(lossVolume, 2)))
    return dict(
        frames=snapshots,
        metrics=dict(
            volume=round(lossVolume, 2),
            minimum=min(f["minimum"] for f in snapshots),
            pressure=snapshots[-1]["minimum"],
            low=snapshots[-1]["low"],
            loss=snapshots[-1]["loss"],
            error=max(f["error"] for f in snapshots),
        ),
    )
