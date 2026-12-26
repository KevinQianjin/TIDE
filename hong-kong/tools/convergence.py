"""Control study. All time steps preserve forcing, topology, limits and horizon."""

import json
import os
import ctypes as ct
import numpy as np
from common import ROOT, scratch
from city_map import arrays, catalogue
from city_rain import branches, END
from city_wave import deck
from drain import library
from pathlib import Path
from functools import lru_cache


@lru_cache(None)
def records():
    rows = json.loads((ROOT / "reports/city/wave-check.json").read_bytes())["cases"]
    ids = {v["id"]: j for j, v in enumerate(catalogue("drain")["links"])}
    return rows, ids


def study(i):
    rows, ids = records()
    d = arrays("drain")
    row = rows[i]
    levels = np.zeros(len(ids))
    levels[ids[row["id"]]] = row["blockage"]
    rain = np.full(len(ids), float(row["mmh"]))
    world = levels, d["mid"], rain, rain
    return world, branches(d, *world)


def solve(code, dll=None, keep=False):
    dll = library() if dll is None else dll
    with scratch() as name:
        folder = Path(name)
        inp = folder / "test.inp"
        rpt = folder / "test.rpt"
        inp.write_text(code, encoding="ascii")
        paths = [os.fsencode(os.path.relpath(p)) for p in (inp, rpt, folder / "test.out")]
        running = False

        def check(rc):
            if rc:
                msg = ct.create_string_buffer(512)
                dll.swmm_getError(msg, 512)
                raise ValueError(
                    str(rc)
                    + " "
                    + msg.value.decode("ascii", errors="replace")
                    + " "
                    + rpt.read_text(errors="replace")[-350:]
                )

        try:
            check(dll.swmm_open(*paths))
            check(dll.swmm_start(0))
            running = True
            sec = ct.c_double()
            steps = 0
            while True:
                check(dll.swmm_step(ct.byref(sec)))
                steps += 1
                if sec.value * 86400 >= END - 1e-4:
                    break
                if sec.value <= 0:
                    raise ValueError("Horizon")
            check(dll.swmm_end())
            running = False
            a = ct.c_float()
            b = ct.c_float()
            c = ct.c_float()
            check(dll.swmm_getMassBalErr(ct.byref(a), ct.byref(b), ct.byref(c)))
            warnings = dll.swmm_getWarnings()
        finally:
            if running:
                dll.swmm_end()
            dll.swmm_close()
        return b.value, steps, warnings, rpt.read_text(errors="replace") if keep else ""


def variants(raw):
    yield "paper", raw
    for area in (1.35, 0.05):
        for dt in (0.25, 0.0625, 0.015625):
            yield (
                f"fixed-{area}-{dt}",
                raw.replace("MIN_SURFAREA 1.35", f"MIN_SURFAREA {area}").replace(
                    "ROUTING_STEP 0.5000", f"ROUTING_STEP {dt}"
                ),
            )
    for opt in ["std", "tight", "shaft", "slot", "slope", "inertia", "small"]:
        code = raw.replace("VARIABLE_STEP 0", "VARIABLE_STEP 0.5\nMINIMUM_STEP 0.01")
        if opt == "tight":
            code = code.replace("0.00005\nALLOW", "0.000001\nALLOW").replace("TRIALS 28", "TRIALS 100")
        if opt == "slot":
            code = code.replace("MIN_SLOPE 0", "MIN_SLOPE 0\nSURCHARGE_METHOD SLOT")
        if opt == "inertia":
            code = code.replace("DAMPING PARTIAL", "DAMPING NONE")
        if opt == "slope":
            code = code.replace("LIMITED BOTH", "LIMITED SLOPE")
        if opt == "small":
            code = code.replace("MIN_SURFAREA 1.35", "MIN_SURFAREA 0.01")
        if opt == "shaft":
            a, b = code.split("[JUNCTIONS]\n")
            junc, c = b.split("[OUTFALLS]\n")
            lines = [
                " ".join(line.split()[:4]) + " FUNCTIONAL 0 0 1.35 0 0"
                for line in junc.strip().split("\n")
            ]
            code = a + "[STORAGE]\n" + "\n".join(lines) + "\n[OUTFALLS]\n" + c
        yield opt, code


if __name__ == "__main__":
    out = ROOT / ".run/convergence"
    out.mkdir(exist_ok=True)
    for i in [7, 5, 6, 10, 12, 17, 9, 13, 16, 20, 24]:
        world, net = study(i)
        raw, ix, j, n = deck(net, world[0])
        result = {}
        for name, code in variants(raw):
            error, steps, warnings, rpt = solve(code, keep=True)
            if name == "paper":
                (out / f"{i}.rpt").write_text(rpt)
                (out / f"{i}.inp").write_text(code)
            result[name] = dict(error=error, steps=steps, warnings=warnings)
            (out / f"{i}.json").write_text(json.dumps(result, indent=2))
        print(i, {k: round(v["error"], 5) for k, v in result.items()}, flush=True)
