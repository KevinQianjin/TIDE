"""Optional conservative routing cross-check. The deployed inference never uses it.

This is a TIDE modification of US EPA SWMM 5.2.4 for a single family of
synthetic dry-start decks. It is not the stock dynamic-wave validator.
No edits to EPA's momentum, mass balance or reporting code.
"""

from functools import lru_cache
from pathlib import Path
import os
import ctypes as ct
import math

from common import ROOT, scratch
from city_wave import deck
from city_rain import END
from drain import LOCK


@lru_cache(None)
def engine(test=False):
    path = ROOT / (".work/tide_cv.dll" if test else "runtime/native/tide_cv.dll")
    dll = ct.CDLL(str(path))
    integer, string, value = ct.c_int, ct.c_char_p, ct.c_double
    for name, arg in dict(
        tide_mode=[integer],
        tide_stat=[integer],
        swmm_open=[string] * 3,
        swmm_getError=[string, integer],
        swmm_getWarnings=[],
        swmm_getVersion=[],
        swmm_start=[integer],
        swmm_step=[ct.POINTER(value)],
        swmm_getMassBalErr=[ct.POINTER(ct.c_float)] * 3,
        swmm_end=[],
        swmm_close=[],
    ).items():
        op = getattr(dll, name)
        op.argtypes = arg
        op.restype = value if name == "tide_stat" else integer
    if dll.swmm_getVersion() != 52004:
        raise RuntimeError("Unexpected TIDE routing build")
    return dll


def shafts(code):
    """Explicit 1.35 m² chambers. Sealed splitting vertices get a narrow riser.
    Any overflow at an artificial vertex invalidates the audit in the solver.
    """
    a, b = code.split("[JUNCTIONS]\n")
    junc, end = b.split("[OUTFALLS]\n")
    lines = ["[STORAGE]"]
    for r in junc.strip().splitlines():
        label, z, depth, dry, extra, pond = r.split()
        if float(pond) or float(dry):
            raise ValueError("Unsupported deck")
        if label.startswith("K") and float(extra):
            depth = f"{float(depth) + float(extra):.6f}"
            area = "0.01"
        else:
            area = "1.35"
        lines.append(f"{label} {z} {depth} 0 FUNCTIONAL 0 0 {area} 0 0")
    return a + "\n".join(lines) + "\n[OUTFALLS]\n" + end


def compare(level, net, components=None, step=0.5, test=False, cancel=None, progress=None):
    import numpy as np

    if components is not None:
        net = dict(net, components=np.asarray(components, int))
    if step not in (0.5, 0.25, 0.125, 0.0625):
        raise ValueError("Unsupported time step")
    code, ix, j, count = deck(net, level, step)
    with LOCK, scratch() as name:
        dll = engine(test)
        folder = Path(name)
        inp, rpt = folder / "cv.inp", folder / "cv.rpt"
        inp.write_text(shafts(code), encoding="ascii")
        paths = [os.fsencode(os.path.relpath(p)) for p in (inp, rpt, folder / "cv.out")]

        def check(rc):
            if rc:
                buf = ct.create_string_buffer(512)
                dll.swmm_getError(buf, 512)
                raise RuntimeError(
                    f"TIDE CV {rc}/{int(dll.tide_stat(15))} {buf.value.decode(errors='replace')}"
                )

        running = False
        try:
            check(dll.tide_mode(1))
            check(dll.swmm_open(*paths))
            check(dll.swmm_start(0))
            running = True
            sec = ct.c_double()
            t = ct.byref(sec)
            for k in range(1, round(END / step) + 1):
                if cancel is not None and not k % 64 and cancel():
                    raise InterruptedError("Audit cancelled")
                check(dll.swmm_step(t))
                if progress and k % round(60 / step) == 0:
                    progress(k * step, END)
            if abs(sec.value * 86400 - END) > 0.0001:
                raise ValueError("Incomplete horizon")
            warnings = dll.swmm_getWarnings()
            check(dll.swmm_end())
            running = False
            errors = [ct.c_float() for _ in range(3)]
            check(dll.swmm_getMassBalErr(*(ct.byref(v) for v in errors)))
            err = float(errors[1].value)
            stats = [dll.tide_stat(i) for i in range(13)]
            if not all(math.isfinite(v) for v in [*stats, err]) or stats[10] != round(END / step):
                raise ValueError("Nonfinite or incomplete routing")
            initial, inflow, outlet, volume, final, maxdiff = [v * 0.02832 for v in stats[:6]]
            residual = 100.0 * maxdiff / max(initial + inflow, 1e-12)
            return dict(
                engine="TIDE CV / derived from SWMM 5.2.4",
                segments=len(ix),
                junctions=len(j),
                groups=count,
                step=step,
                warnings=warnings,
                sampled2s=stats[12] * 0.02832,
                error=err,
                initial=initial,
                inflow=inflow,
                outlet=outlet,
                volume=volume,
                final=final,
                maxResidualM3=maxdiff,
                maxResidualPct=residual,
                maxPredictorGapM=stats[6] * 0.3048,
                aboveTolerance=int(stats[7]),
                limited=int(stats[8]),
                untransportedTrialM3=stats[9] * 0.02832,
                nodeSteps=int(stats[11]),
                ok=abs(err) < 0.1 and residual < 0.1,
            )
        finally:
            if running:
                dll.swmm_end()
            dll.swmm_close()
