"""Reproduce a frozen local SWMM case without rewriting release evidence.

Vary only the routing step. A completed run is not a passed continuity check.
"""
import argparse
import ctypes as ct
import hashlib
import json
import math
import os
from pathlib import Path
import sys

from common import ROOT, NATIVE, scratch

sys.path.insert(0, str(ROOT / "tools"))
from convergence import study, records
from city_wave import deck
from drain import LOCK, library, version
from city_rain import END

CLOCK_TOLERANCE = 1e-6


def step_count(step):
    if not math.isfinite(step) or not 0.0001 <= step <= 0.5 or step != round(step, 4):
        raise ValueError("use routing steps from 0.0001 to 0.5 seconds with at most four decimal places")
    # Integer decimal ticks avoid accepting a rounded floating-point quotient.
    units = round(step * 10000)
    horizon = END * 10000
    if horizon % units:
        raise ValueError("routing step must divide the simulation horizon exactly")
    return horizon // units


def run_at_horizon(code, step):
    ticks = step_count(step)
    with LOCK, scratch() as folder:
        folder = Path(folder)
        inp, rpt, out = (folder / name for name in ("case.inp", "case.rpt", "case.out"))
        inp.write_text(code, encoding="ascii")
        dll = library()
        opened = running = False

        def check(rc):
            if rc:
                msg = ct.create_string_buffer(512)
                dll.swmm_getError(msg, 512)
                raise RuntimeError("SWMM " + str(rc) + " " + msg.value.decode(errors="replace"))

        try:
            opened = True
            check(dll.swmm_open(*(os.fsencode(os.path.relpath(p)) for p in (inp, rpt, out))))
            check(dll.swmm_start(0))
            running = True
            elapsed = ct.c_double()
            for tick in range(1, ticks + 1):
                check(dll.swmm_step(ct.byref(elapsed)))
                observed = elapsed.value * 86400
                if not math.isfinite(observed) or abs(observed - tick * step) > CLOCK_TOLERANCE:
                    raise ValueError("Observed SWMM simulation time differs from the requested horizon clock")
            check(dll.swmm_end())
            running = False
            rain, water, quality = ct.c_float(), ct.c_float(), ct.c_float()
            check(dll.swmm_getMassBalErr(ct.byref(rain), ct.byref(water), ct.byref(quality)))
            if not math.isfinite(water.value):
                raise ValueError("Nonfinite continuity error")
            warnings = dll.swmm_getWarnings()
        finally:
            try:
                if running:
                    dll.swmm_end()
            finally:
                if opened:
                    dll.swmm_close()
        return float(water.value), ticks, warnings, rpt.read_text(errors="replace"), observed


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=int, default=7)
    parser.add_argument("--steps", type=float, nargs="+", default=[0.5, 0.25, 0.125])
    parser.add_argument("--clear-control", action="store_true", help="also run a separately labelled all-clear obstruction control")
    parser.add_argument("--output", type=Path)
    opt = parser.parse_args()
    if not opt.steps or len(set(opt.steps)) != len(opt.steps):
        parser.error("use distinct routing steps")
    try:
        for step in opt.steps:
            step_count(step)
    except ValueError as error:
        parser.error(str(error))
    rows, _ = records()
    if not 0 <= opt.case < len(rows):
        parser.error("case index outside the frozen local-case list")
    output = (opt.output or ROOT / f".work/swmm-case-{opt.case}").resolve()
    if not output.is_relative_to((ROOT / ".work").resolve()) or output == (ROOT / ".work").resolve():
        parser.error("output must be a new directory inside hong-kong/v6/.work")
    output.mkdir(parents=True, exist_ok=False)
    evidence = ROOT / "reports/city/wave-check.json"
    before = digest(evidence)
    world, net = study(opt.case)
    report = dict(
        case=opt.case, site=rows[opt.case]["id"], engine=version(),
        thresholdPercent=0.1, frozenCase=rows[opt.case],
        scope="Synthetic complete-component SWMM continuity; no surface or field validation",
        sources={p.relative_to(ROOT).as_posix(): digest(p) for p in [
            evidence, ROOT / "app/city_wave.py", ROOT / "tools/convergence.py", NATIVE / "swmm5.dll",
        ]}, runs=[],
    )
    settings = [("frozen", world[0])]
    if opt.clear_control:
        settings.append(("clear-control", world[0] * 0))
    for label, level, step in ((label, level, step) for label, level in settings for step in opt.steps):
        code, reaches, junctions, groups = deck(net, level, step=step)
        name = f"{label}-step-{step:g}"
        (output / (name + ".inp")).write_text(code, encoding="ascii")
        error, ticks, warnings, text, observed = run_at_horizon(code, step)
        (output / (name + ".rpt")).write_text(text, encoding="utf8")
        row = dict(scenario=label, stepSeconds=step, observedEndSeconds=observed,
                   requestedEndSeconds=END, continuityErrorPercent=error,
                   passedContinuity=abs(error) < 0.1, ticks=ticks, warnings=warnings,
                   reaches=len(reaches), junctions=len(junctions), groups=groups)
        report["runs"].append(row)
        (output / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
        print(json.dumps(row), flush=True)
    if digest(evidence) != before:
        raise RuntimeError("Frozen evidence changed during investigation")
    report["frozenEvidenceUnchanged"] = True
    report["allPassedContinuity"] = all(r["passedContinuity"] for r in report["runs"])
    (output / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(json.dumps({"output": str(output), "allPassedContinuity": report["allPassedContinuity"]}))


if __name__ == "__main__":
    main()
