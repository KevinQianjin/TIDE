"""Alternative EPA SWMM storage / rating-curve routing.

An explicit reduced-order model for controlled telemetry. Each conduit is
represented by one rated transfer and its physical storage is lumped into
the adjacent shaft(s). This is not a dynamic-wave conduit convergence fix.
The unmodified dynamic-wave audit remains separate, with its own errors.
"""

import ctypes as ct
import numpy as np
import os
from pathlib import Path
from common import scratch
from city_rain import branches, available, END
from city_map import arrays
from city_wave import reaches
from drain import LOCK, library


def storage_deck(net, levels, step=0.5, scale=None, stop=END):
    d = arrays("drain")
    ix, j, count = reaches(net)
    if not len(ix):
        raise ValueError("Empty catchment")
    a, b = net["a"], net["b"]
    off = np.array([net["offsets"][i] for i in net["extra"]])
    n = len(d["a"])
    bed = np.r_[d["inv"], d["inv"][b[n:]] + 0.004 * off]
    depth = np.r_[d["top"] - d["inv"], np.full(len(off), 1.25 / 1.35)]
    full = np.r_[d["height"], np.full(len(off), 0.225)]
    crest = np.r_[(d["iu"] - d["inv"][d["a"]]).clip(0), np.zeros(len(off))]
    capacity = available(net, levels)
    volume = net["storage"].copy()
    if scale is not None:
        scale = np.r_[scale, np.ones(len(off))]
        capacity *= scale ** (8 / 3)
        full *= scale
        volume *= scale**2
    free = net["sink"].astype(bool)
    # An open boundary cannot store conduit volume. Retain that half at
    # the last upstream cell. Spatial taper is ignored in this approximation.
    fraction = np.where(free[b], 1.0, 0.5)
    pool = np.bincount(a, weights=volume * fraction, minlength=len(depth))
    pool += np.bincount(b, weights=volume * (1.0 - fraction), minlength=len(depth))
    assert abs(pool.sum() - volume.sum()) < 1e-5
    area = 1.35 + pool / depth
    rate = (net["rate"] - 1.2).clip(0) * net["effective"] / 3600000
    headers = [
        "[TITLE]",
        "TIDE - SWMM rated storage cells",
        "[OPTIONS]",
        "FLOW_UNITS CMS",
        "FLOW_ROUTING DYNWAVE",
        "LINK_OFFSETS DEPTH",
        "START_DATE 01/01/2025",
        "START_TIME 00:00:00",
        "REPORT_START_DATE 01/01/2025",
        "REPORT_START_TIME 00:00:00",
        "END_DATE 01/01/2025",
        f"END_TIME 00:{int(stop // 60) + 1:02}:00",
        "REPORT_STEP 00:01:00",
        "WET_STEP 00:01:00",
        "DRY_STEP 00:01:00",
        f"ROUTING_STEP {step:.5f}",
        "VARIABLE_STEP 0",
        "MIN_SURFAREA 0.01",
        "MAX_TRIALS 36",
        "HEAD_TOLERANCE 0.000001",
        "ALLOW_PONDING NO",
        "[REPORT]",
        "INPUT NO",
        "CONTROLS NO",
        "NODES NONE",
        "LINKS NONE",
    ]
    nodes = ["[STORAGE]"]
    outfall = ["[OUTFALLS]"]
    links = ["[OUTLETS]"]
    curves = ["[CURVES]"]
    inflow = ["[INFLOWS]"]
    series = ["[TIMESERIES]"]
    inuse = set()
    for k in j:
        nodes.append(f"J{k} {bed[k]:.6f} {depth[k]:.6f} 0 FUNCTIONAL 0 0 {area[k]:.8f} 0 0")
        if rate[k] > 0:
            lag = round(net["tau"][k])
            if lag not in inuse:
                inuse.add(lag)
                for t in range(0, stop + 61, 60):
                    series.append(f"R{lag} 00:{t // 60:02d} {1.0 - np.exp(-t / lag):.8f}")
            inflow.append(f"J{k} FLOW R{lag} FLOW 1 {rate[k]:.9f} 0")
    ratings = {}
    for i in ix:
        u, v = a[i], b[i]
        terminal = f"J{v}"
        if free[v]:
            terminal = f"O{i}"
            outfall.append(f"{terminal} {bed[v]:.6f} FREE NO")
        # Reproduce the original maximum discharge at design head and
        # saturate it above the crown. HEAD rating explicitly senses tailwater.
        h = max(0.03, float(full[i]))
        cap = float(capacity[i])
        label = (round(h, 6), round(cap, 10))
        if label not in ratings:
            ref = f"C{len(ratings)}"
            ratings[label] = ref
            curves.append(f"{ref} RATING 0 0")
            for ratio, part in ((0.25, 0.11), (0.5, 0.49), (0.75, 0.88), (1.0, 1.0)):
                curves.append(f"{ref} {h * ratio:.8f} {cap * part:.11f}")
        ref = ratings[label]
        # SWMM head-rated transfers accept identical endpoints. At a
        # self-return the driving head is exactly zero. Keep the physical
        # pool above, never fabricate a second receiving chamber.
        links.append(f"P{i} J{u} {terminal} {crest[i]:.6f} TABULAR/HEAD {ref} YES")
    return "\n".join(headers + nodes + outfall + links + curves + inflow + series) + "\n", ix, j, count


def solve(
    world,
    components=None,
    step=0.5,
    scale=None,
    stop=END,
    stamps=(),
    sample=None,
    prepared=None,
    integrate=True,
    progress=None,
    cancel=None,
):
    level, coords, rain, local = world
    net = branches(arrays("drain"), *world) if prepared is None else dict(prepared)
    if components is not None:
        net["components"] = np.asarray(components, int)
    code, ix, j, count = storage_deck(net, level, step, scale, stop)
    times = set(round(t / step) for t in stamps)
    requested = ix if sample is None else np.asarray(sample, int)
    result = []
    with LOCK, scratch() as name:
        dll = library()
        folder = Path(name)
        inp = folder / "cell.inp"
        rpt = folder / "cell.rpt"
        inp.write_text(code, encoding="ascii")
        paths = [os.fsencode(os.path.relpath(p)) for p in (inp, rpt, folder / "cell.out")]
        running = False

        def check(rc):
            if rc:
                msg = ct.create_string_buffer(512)
                dll.swmm_getError(msg, 512)
                raise ValueError(
                    "SWMM "
                    + str(rc)
                    + " "
                    + msg.value.decode("ascii", errors="replace")
                    + " "
                    + rpt.read_text(errors="replace")[-300:]
                )

        try:
            check(dll.swmm_open(*paths))
            check(dll.swmm_start(0))
            running = True
            value = dll.swmm_getValue
            if integrate:
                heads = [dll.swmm_getIndex(2, f"J{k}".encode()) for k in j]
            if times:
                depth = [dll.swmm_getIndex(2, f"J{k}".encode()) for k in net["a"][requested]]
                flow = [dll.swmm_getIndex(3, f"P{k}".encode()) for k in requested]
                if min(depth + flow, default=0) < 0:
                    raise ValueError("Missing sensor")
            elapsed = ct.c_double()
            volume = 0.0
            stride = max(1, round(2 / step))
            for k in range(1, round(stop / step) + 1):
                if not k % 64 and cancel is not None and cancel():
                    raise InterruptedError("Cancelled")
                check(dll.swmm_step(ct.byref(elapsed)))
                if progress and k % round(60 / step) == 0:
                    progress(k * step, stop)
                if integrate and k % stride == 0:
                    volume += step * stride * sum(max(0.0, value(308, p)) for p in heads)
                if k in times:
                    result.append(
                        np.array(
                            [[value(303, node), value(410, link)] for node, link in zip(depth, flow)]
                        )
                    )
            if abs(elapsed.value * 86400 - stop) > 0.05:
                raise ValueError("Incomplete SWMM horizon")
            warn = dll.swmm_getWarnings()
            check(dll.swmm_end())
            running = False
            a = ct.c_float()
            b = ct.c_float()
            c = ct.c_float()
            check(dll.swmm_getMassBalErr(ct.byref(a), ct.byref(b), ct.byref(c)))
        finally:
            if running:
                dll.swmm_end()
            dll.swmm_close()
        if not np.isfinite(b.value) or not np.isfinite(volume) or not np.isfinite(result).all():
            raise ValueError("Non-finite SWMM result")
        rate = (net["rate"][j] - 1.2).clip(0) * net["effective"][j] / 3600000.0
        ts = np.arange(0, stop + 1, 60.0)
        ramp = 1.0 - np.exp(-ts[None, :] / net["tau"][j, None].round())
        weight = float(np.sum(60 * (ramp.sum(1) - 0.5 * ramp[:, -1]) * rate))
        return dict(
            engine="EPA SWMM 5.2.4 · storage/outlets",
            segments=len(ix),
            junctions=len(j),
            groups=count,
            step=step,
            warnings=warn,
            error=float(b.value),
            inflow=weight,
            volume=volume if integrate else None,
            ok=abs(b.value) < 0.1,
        ), np.asarray(result)
