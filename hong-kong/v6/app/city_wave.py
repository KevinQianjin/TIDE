"""Optional independent SWMM dynamic-wave audit for complete affected drain
components. Never reuses a window or gives the observer ground truth.
"""

import ctypes as ct
import os
import math
from pathlib import Path
import numpy as np
from common import scratch
from city_map import arrays
from city_rain import branches, available, simulate, END
from drain import LOCK, library


def reaches(net):
    d = arrays("drain")
    component = d["component"][d["a"]]
    target = net.get("components", np.unique(component[net["points"]]))
    on = np.isin(component, target)
    ix = np.r_[np.flatnonzero(on), len(component) + np.flatnonzero(on[net["extra"]])]
    j = np.unique(net["a"][ix])
    return ix, j, len(target)


def deck(net, level, step=0.5, mesh=0):
    d = arrays("drain")
    ix, j, count = reaches(net)
    if not len(ix):
        raise ValueError("No affected component")
    top = d["top"]
    m = len(top)
    up = net["a"]
    down = net["b"]
    free = net["sink"]
    distances = np.array([net["offsets"][i] for i in net["extra"]])
    bed = np.r_[d["inv"], d["inv"][down[len(d["a"]) :]] + 0.004 * distances]
    cap = available(net, level)
    headers = [
        "[TITLE]",
        "TIDE - full affected components",
        "[OPTIONS]",
        "FLOW_UNITS CMS",
        "FLOW_ROUTING DYNWAVE",
        "LINK_OFFSETS DEPTH",
        "START_DATE 01/01/2025",
        "START_TIME 00:00:00",
        "REPORT_START_DATE 01/01/2025",
        "REPORT_START_TIME 00:00:00",
        "END_DATE 01/01/2025",
        "END_TIME 00:34:00",
        "REPORT_STEP 00:01:00",
        "WET_STEP 00:01:00",
        "DRY_STEP 00:01:00",
        f"ROUTING_STEP {step:.4f}",
        "VARIABLE_STEP 0",
        "INERTIAL_DAMPING PARTIAL",
        "NORMAL_FLOW_LIMITED BOTH",
        "MIN_SURFAREA 1.35",
        "MIN_SLOPE 0",
        "MAX_TRIALS 28",
        "HEAD_TOLERANCE 0.00005",
        "ALLOW_PONDING NO",
        "[REPORT]",
        "INPUT NO",
        "CONTROLS NO",
        "NODES NONE",
        "LINKS NONE",
    ]
    nodes = ["[JUNCTIONS]"]
    outfall = ["[OUTFALLS]"]
    lines = ["[CONDUITS]"]
    section = ["[XSECTIONS]"]
    inflow = ["[INFLOWS]"]
    curves = ["[TIMESERIES]"]
    rates = (net["rate"] - 1.2).clip(0) * net["effective"] / 3600000
    series = set()
    for k in j:
        depth = top[k] - bed[k] if k < m else 1.25 / 1.35
        nodes.append(f"J{k} {bed[k]:.5f} {depth:.5f} 0 0 0")
        if rates[k] > 0:
            delay = round(net["tau"][k])
            if delay not in series:
                series.add(delay)
                for t in range(0, END + 61, 60):
                    curves.append(f"R{delay} 00:{t // 60:02d} {1.0 - math.exp(-t / delay):.8f}")
            inflow.append(f"J{k} FLOW R{delay} FLOW 1 {rates[k]:.9f} 0")
    for i in ix:
        a, b = up[i], down[i]
        if i < len(d["a"]):
            u, v = max(0.0, d["iu"][i] - bed[a]), max(0.0, d["iv"][i] - bed[b])
            r = d["rough"][i]
            length = d["length"][i]
            kind = ["CIRCULAR", "RECT_CLOSED", "RECT_OPEN"][d["shape"][i]]
            h = d["height"][i]
            width = 0 if kind == "CIRCULAR" else d["width"][i]
            barrels = d["barrels"][i]
        else:
            u = v = 0.0
            r = 0.013
            length = distances[i - len(d["a"])]
            kind = "CIRCULAR"
            h = 0.225
            width = 0
            barrels = 1
        target = f"J{b}"
        if free[b]:
            # SWMM allows one link per outfall. Each terminal mouth receives
            # its own free boundary at the recorded invert, never a cut mid-link.
            target = f"O{i}"
            outfall.append(f"{target} {bed[b]:.5f} FREE NO")
        limit = 0.0 if cap[i] >= net["cap"][i] else max(0.00000001, cap[i])
        # Optional longitudinal refinement. Sealed interior vertices have
        # no lateral inflow or surface outlet. Only the first section is throttled.
        parts = max(1, int(math.ceil(length / mesh))) if mesh else 1
        # Keep a recorded self-return closed. A sealed intermediate node splits it into two valid conduits.
        if a == b:
            parts = max(2, parts)
        tail = f"J{a}"
        for mpart in range(parts):
            head = target if mpart + 1 == parts else f"K{i}_{mpart}"
            if head != target:
                w = (mpart + 1) / parts
                elev = (1.0 - w) * (bed[a] + u) + w * (bed[b] + v)
                nodes.append(f"{head} {elev:.6f} {h + 0.001:.4f} 0 40 0")
            label = f"P{i}_{mpart}"
            lines.append(
                f"{label} {tail} {head} {length / parts:.7f} {r} {u if not mpart else 0:.5f} {v if head == target else 0:.5f} 0 {limit if not mpart else 0:.10f}"
            )
            section.append(f"{label} {kind} {h:.4f} {width:.4f} 0 0 {barrels}")
            tail = head
    if len(outfall) < 2:
        raise ValueError("No documented terminal")
    return "\n".join(headers + nodes + outfall + lines + section + inflow + curves) + "\n", ix, j, count


def compare(world, step=0.5, mesh=0, components=None, prepared=None, cancel=None, progress=None):
    level, coords, env, local = world
    if prepared is None:
        net = branches(arrays("drain"), level, coords, env, local)
        spill, _, _, _ = simulate(net, level, {})
    else:
        net, spill = prepared
    if components is not None:
        net["components"] = np.asarray(components, int)
    code, ix, j, count = deck(net, level, step, mesh)
    tau = net["tau"][j].round()
    rate = (net["rate"][j] - 1.2).clip(0) * net["effective"][j] / 3600000.0
    ts = np.arange(0, END + 1, 60.0, dtype=float)
    ramp = 1.0 - np.exp(-ts[None, :] / tau[:, None])
    weight = float(np.sum(60 * (ramp.sum(1) - 0.5 * ramp[:, -1]) * rate))
    quick = float(spill[:, j].sum())
    with LOCK, scratch() as name:
        dll = library()
        folder = Path(name)
        inp = folder / "wave.inp"
        rpt = folder / "wave.rpt"
        inp.write_text(code, encoding="ascii")
        opened = running = False

        def check(rc):
            if rc:
                buf = ct.create_string_buffer(250)
                dll.swmm_getError(buf, 250)
                raise RuntimeError("SWMM " + str(rc) + " " + buf.value.decode(errors="replace"))

        try:
            paths = [os.fsencode(os.path.relpath(p)) for p in (inp, rpt, folder / "wave.out")]
            status = dll.swmm_open(*paths)
            opened = True
            check(status)
            check(dll.swmm_start(0))
            running = True
            nodes = [dll.swmm_getIndex(2, f"J{k}".encode()) for k in j]
            if min(nodes) < 0:
                raise RuntimeError("SWMM missing junction")
            value = dll.swmm_getValue
            elapsed = ct.c_double()
            sec = ct.byref(elapsed)
            v = 0.0
            # The audit integrates node discharge at a two-second sampling period.
            stride = max(1, round(2 / step))
            for k in range(1, round(END / step) + 1):
                if cancel is not None and not k % 64 and cancel():
                    raise InterruptedError("Audit cancelled")
                check(dll.swmm_step(sec))
                if progress and k % max(1, round(60 / step)) == 0:
                    progress(k * step, END)
                if k % stride == 0:
                    v += sum(max(0.0, value(308, i)) for i in nodes) * stride * step
            if abs(elapsed.value * 86400 - END) > 0.1:
                raise RuntimeError("SWMM ended before horizon")
            warnings = dll.swmm_getWarnings()
            check(dll.swmm_end())
            running = False
            err = ct.c_float()
            water = ct.c_float()
            quality = ct.c_float()
            check(dll.swmm_getMassBalErr(ct.byref(water), ct.byref(err), ct.byref(quality)))
            if not math.isfinite(err.value) or not math.isfinite(v):
                raise RuntimeError("SWMM non-finite state")
            return dict(
                engine="SWMM 5.2.4",
                segments=len(ix),
                junctions=len(j),
                groups=count,
                step=float(step),
                mesh=float(mesh),
                warnings=int(warnings),
                error=round(float(err.value), 6),
                inflow=round(weight, 5),
                approximate=round(quick, 4),
                wave=round(v, 4),
                ok=bool(abs(err.value) < 0.1),
            )
        finally:
            if running:
                dll.swmm_end()
            if opened:
                dll.swmm_close()
