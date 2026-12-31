"""Dynamic wave routing in SWMM 5.2.4 plus an explicitly separate surface model.

The cut edge has free discharge. Runoff, wet-weather response and restriction
rating are assumed, whereas link ids, diameters, inverts, connectivity and lengths
come from DSD. One-way coupling exports node overflow volumes to a 5 m raster.
"""

import ctypes as ct
from ctypes import c_int as I, c_double as D, c_char_p as S, c_float as F, byref
from functools import lru_cache
from threading import Lock
from pathlib import Path
import math
import numpy as np
import os
from common import DATA, DT, NATIVE, capacity, scratch, simple
import base64
import zlib

LOCK = Lock()
WARM = 180
INTERVAL = 10
END = WARM + 1800


@lru_cache(maxsize=1)
def library():
    lib = ct.CDLL(str(NATIVE / "swmm5.dll"))
    for key, types in dict(
        getVersion=[],
        open=[S, S, S],
        start=[I],
        step=[ct.POINTER(D)],
        getError=[S, I],
        getIndex=[I, S],
        getValue=[I, I],
        setValue=[I, I, D],
        getMassBalErr=[ct.POINTER(F)] * 3,
        getWarnings=[],
        setLinkParam=[I, I, D],
        getLinkParam=[I, I, ct.POINTER(D)],
        end=[],
        close=[],
    ).items():
        f = getattr(lib, "swmm_" + key)
        f.argtypes = types
        f.restype = D if key == "getValue" else None if key == "setValue" else I
    return lib


def version():
    return library().swmm_getVersion()


def limit(e, loss):
    # Residual capacity of a restricted cross-section. Flow limit is CMS.
    # SWMM interprets a literal zero as unbounded, hence a tiny positive
    # surrogate (10^-8 m³/s) when the section is completely occluded.
    return max(1e-8, capacity(e) * (1 - float(loss) * 0.01)) if loss > 0 else 0.0


MESH = 4.0


def segments(e, mesh=MESH):
    return max(1, math.ceil(e["l"] / mesh))


def section_name(i, j):
    return f"L{i}" if j == 0 else f"C{i}_{j}"


def deck(z, rain, substeps, mesh=MESH):
    jun = ["[JUNCTIONS]"]
    pipes = ["[CONDUITS]"]
    gates = ["[ORIFICES]"]
    xsec = ["[XSECTIONS]"]
    infl = ["[INFLOWS]"]
    ts = ["[TIMESERIES]"]
    out = ["[OUTFALLS]"]
    for i, n in enumerate(z["nodes"][:-1]):
        h = n["top"] - n["invert"]
        jun.append(f"J{i} {n['invert']:.3f} {h:.3f} 0 0 0")
    out.append(f"J12 {z['nodes'][-1]['invert']:.3f} FREE NO")
    for i, e in enumerate(z["links"]):
        a = e["a"]
        b = e["b"]
        d = e["d"] / 1000
        ua = max(0, e["u"] - z["nodes"][a]["invert"])
        db = max(0, e["v"] - z["nodes"][b]["invert"])
        # Equal lengths. Internal nodes are sealed under surcharge. Their
        # invert elevations interpolate the two published pipe levels. Only
        # real endpoints can receive runoff or spill onto the terrain.
        n = segments(e, mesh)
        vertices = [f"J{a}"] + [f"B{i}_{j}" for j in range(1, n)] + [f"J{b}"]
        for j in range(1, n):
            v = (e["u"] * (n - j) + e["v"] * j) / n
            jun.append(f"B{i}_{j} {v:.6f} {d + 0.001:.3f} 0 40 0")
        for j in range(n):
            label = section_name(i, j)
            pipes.append(
                f"{label} {vertices[j]} {vertices[j + 1]} {e['l'] / n:.7f} 0.013 {ua if not j else 0:.4f} {db if j == n - 1 else 0:.4f} 0 0"
            )
            xsec.append(f"{label} CIRCULAR {d:.4f} 0 0 0 1")
        # Equivalent runoff hydrograph from nearest-inlet area (m²), a surface
        # coefficient, 1.2 mm/h initial loss rate and a linear reservoir ramp.
        q = max(0, float(rain[i]) - 1.2) * e["area"] * e["imperv"] / 3600000
        infl.append(f"J{a} FLOW R{i} FLOW 1 1 0")
        tau = 110 + float(e["area"]) ** 0.5 * 0.65
        for t in range(0, END + 1, 60):
            ts.append(f"R{i} 00:{t // 60:02d} {q * (1 - math.exp(-t / tau)):.8f}")
    options = [
        "[TITLE]",
        "TIDE HK - synthetic surface exchange",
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
        f"ROUTING_STEP {1 / substeps:.4f}",
        "VARIABLE_STEP 0",
        "INERTIAL_DAMPING PARTIAL",
        "NORMAL_FLOW_LIMITED BOTH",
        "MIN_SURFAREA 0.45",
        "MIN_SLOPE 0",
        "MAX_TRIALS 45",
        "HEAD_TOLERANCE 0.00001",
        "ALLOW_PONDING NO",
        "[REPORT]",
        "INPUT NO",
        "CONTROLS NO",
        "NODES NONE",
        "LINKS NONE",
    ]
    return "\n".join(options + jun + out + pipes + gates + xsec + infl + ts) + "\n"


def run(z, faults, rain, plan=None, debug=False, substeps=2, mesh=MESH):
    plan = plan or {}
    lag = int(plan.get("delay", 99) * 60) + WARM
    with LOCK, scratch() as work:
        folder = Path(work)
        inp = folder / "r.inp"
        report = folder / "r.rpt"
        inp.write_text(deck(z, rain, substeps, mesh), encoding="ascii")
        dll = library()
        elapsed = D()
        opened = started = False

        def check(rc):
            if rc:
                msg = ct.create_string_buffer(400)
                dll.swmm_getError(msg, 400)
                raise RuntimeError("SWMM " + str(rc) + " " + msg.value.decode(errors="replace"))

        try:
            files = [os.fsencode(os.path.relpath(path)) for path in (inp, report, folder / "r.out")]
            rc = dll.swmm_open(*files)
            opened = True
            check(rc)
            check(dll.swmm_start(0))
            started = True

            def indices(obj, name):
                vals = [dll.swmm_getIndex(obj, (name + str(i)).encode()) for i in range(12)]
                if min(vals) < 0:
                    raise RuntimeError("Unknown SWMM object")
                return vals

            nodes = indices(2, "J")
            links = indices(3, "L")
            sections = [
                [dll.swmm_getIndex(3, section_name(i, j).encode()) for j in range(segments(e, mesh))]
                for i, e in enumerate(z["links"])
            ]
            if min(map(min, sections)) < 0:
                raise RuntimeError("Missing SWMM section")
            get = dll.swmm_getValue

            def throttle(loss):
                # Each blockage restricts only the upstream section of its public reach.
                for i, e, value in zip(links, z["links"], loss):
                    check(dll.swmm_setLinkParam(i, 3, limit(e, value)))

            throttle(faults)
            spill = np.zeros((END // INTERVAL, 12))
            state = []
            for step in range(1, END * substeps + 1):
                tick = step / substeps
                if step == lag * substeps + 1:
                    throttle(plan["after"])
                check(dll.swmm_step(byref(elapsed)))
                secs = round(elapsed.value * 86400, 4) or END
                if abs(secs - tick) > 0.01:
                    raise RuntimeError("Unexpected SWMM routing step " + str(secs))
                bucket = spill[(step - 1) // (substeps * INTERVAL)]
                for j, k in enumerate(nodes):
                    bucket[j] += max(0.0, get(308, k)) / substeps
                if tick >= WARM and (tick - WARM) % (DT * 60) == 0:
                    level = [get(303, k) for k in nodes]
                    power = [get(410, k) for k in links]
                    depth = [sum(get(411, i) for i in group) / len(group) for group in sections]
                    pct = [min(1, v / max(0.001, e["d"] * 0.001)) for v, e in zip(depth, z["links"])]
                    state.append(
                        dict(
                            t=int((tick - WARM) / 60),
                            water=simple(level, 3),
                            flow=simple(power, 4),
                            fill=simple(pct, 3),
                            overflow=simple(spill[: int(tick // INTERVAL)].sum(axis=0), 2),
                        )
                    )
                    if debug:
                        v = D()
                        check(dll.swmm_getLinkParam(links[0], 3, byref(v)))
                        print("limit measured", tick, v.value, power[0])
            warnings = dll.swmm_getWarnings()
            check(dll.swmm_end())
            started = False
            runoff = F()
            err = F()
            quality = F()
            check(dll.swmm_getMassBalErr(byref(runoff), byref(err), byref(quality)))
            error = float(err.value)
        finally:
            if started:
                dll.swmm_end()
            if opened:
                dll.swmm_close()
            if debug and report.exists():
                print(
                    "\n".join(
                        x
                        for x in report.read_text(errors="ignore").splitlines()
                        if any(
                            q in x
                            for q in (
                                "Continuity Error",
                                "External Inflow",
                                "External Outflow",
                                "Flooding Loss",
                            )
                        )
                    )
                )
        if not np.isfinite(spill).all() or not math.isfinite(error):
            raise RuntimeError("Nonfinite SWMM output")
        return state, spill, error, warnings


@lru_cache(maxsize=60)
def grids(key):
    with np.load(DATA / "zones" / (key + ".npz")) as f:
        return tuple(f[k] for k in ("height", "road", "wall", "src"))


def encode(depth):
    """A compact little-endian millimetre grid, row-major north to south."""
    buf = np.clip(np.rint(depth * 1000), 0, 65535).astype("<u2")
    return base64.b64encode(zlib.compress(buf.tobytes(), 4)).decode("ascii")


def surface(z, spill, state, plan, render):
    height, road, wall, src = grids(z["id"])
    height = height.astype(float)
    h = np.zeros_like(height)
    src_i, src_j = src.T
    height[wall] = 1e5
    infil = np.where(road, 0.0, 0.002 * INTERVAL / 3600)
    # Open raster boundaries. Drainage across the edge is accounted separately.
    rim = np.zeros_like(wall)
    rim[0, :] = True
    rim[-1, :] = True
    rim[:, 0] = True
    rim[:, -1] = True
    vol = pumped = deep = loss = out = area = 0.0
    hit = None
    idx = 0
    pumps = plan.get("pumps", [])
    if pumps:
        yy, xx = np.ogrid[: h.shape[0], : h.shape[1]]
        catch = np.zeros_like(wall)
        for i in pumps:
            catch |= ((xx - src_j[i]) ** 2 + (yy - src_i[i]) ** 2) <= 6**2
    rate = INTERVAL * 0.065 * len(pumps)
    for k, series in enumerate(spill):
        now = (k + 1) * INTERVAL - WARM
        vol += float(series.sum())
        np.add.at(h, (src_i, src_j), series / 25)
        if vol:
            # Positive downslope face transfers. At most four faces take 23% each
            # of the donor's available depth in one substep, independently of slope.
            # A flat face moves no water. The donor and receiver use the same flux.
            for _ in range(2):
                s = height + h
                fx = 0.23 * np.clip(s[:, 1:] - s[:, :-1], -h[:, :-1], h[:, 1:])
                fy = 0.23 * np.clip(s[1:, :] - s[:-1, :], -h[:-1, :], h[1:, :])
                h[:, 1:] -= fx
                h[:, :-1] += fx
                h[1:, :] -= fy
                h[:-1, :] += fy
            take = np.minimum(infil, h)
            loss += float(take.sum()) * 25
            h -= take
            out += float(h[rim].sum()) * 25
            h[rim] = 0.0
            if pumps and now > plan.get("pumpDelay", plan.get("delay", 0)) * 60:
                present = float(h[catch].sum()) * 25
                if present > 0:
                    rem = min(rate, present)
                    h[catch] *= 1 - rem / present
                    pumped += rem
        peak = float(h.max()) * 100
        wet = int(np.count_nonzero(h >= 0.02)) * 25
        area = max(area, wet)
        deep = max(deep, peak)
        if hit is None and peak >= 2:
            hit = max(0, round(now / 60, 1))
        if now >= 0 and now % (DT * 60) == 0:
            road_area = int(np.count_nonzero(road & (h > 0.1))) * 25
            state[idx].update(
                cm=round(peak, 2),
                area=wet,
                road=road_area,
                pumped=round(pumped, 2),
                spill=round(vol, 2),
                wet=simple(h[src_i, src_j] * 100, 2),
                waterHeld=round(float(h.sum() * 25), 3),
            )
            if render:
                state[idx]["grid"] = encode(h)
            idx += 1
    balance = abs(vol - out - pumped - loss - h.sum() * 25) / max(vol, 1e-9)
    if balance > 1e-7 or h.min() < -1e-8:
        raise RuntimeError("Surface volume error")
    return dict(
        volume=round(vol, 2),
        maxDepth=round(deep, 2),
        finalDepth=state[-1]["cm"],
        area=int(area),
        wet=state[-1]["area"],
        road=max(f["road"] for f in state),
        pumped=round(pumped, 2),
        waterHeld=state[-1]["waterHeld"],
        infiltration=round(loss, 2),
        edge=round(out, 2),
        first=hit,
        surfaceError=round(float(balance * 100), 10),
    )


def simulate(z, faults, rain, plan=None, render=True):
    state, spill, error, warnings = run(z, faults, rain, plan)
    # One predetermined refinement if continuity fails by over one percent.
    # Keep and publish BOTH residuals. The terrain ledger is independent.
    step = 0.5
    mesh = MESH
    base_error = error
    refined = None
    if abs(error) > 1.0:
        trial = run(z, faults, rain, plan, substeps=4, mesh=2.5)
        refined = round(trial[2], 5)
        if abs(trial[2]) < abs(error):
            state, spill, error, warnings = trial
            step = 0.25
            mesh = 2.5
    metrics = surface(z, spill, state, plan or {}, render)
    metrics.update(
        error=round(error, 5),
        warnings=warnings,
        step=step,
        mesh=mesh,
        baseError=round(base_error, 5),
        refinedError=refined,
    )
    return dict(frames=state, metrics=metrics)
