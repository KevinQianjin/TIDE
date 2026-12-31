"""Reproduce a frozen local SWMM case without rewriting release evidence.

Vary only the routing step. A completed run is not a passed continuity check.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from common import ROOT, NATIVE

sys.path.insert(0, str(ROOT / "tools"))
from convergence import study, records, solve
from city_wave import deck
from drain import version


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
    rows, _ = records()
    if not 0 <= opt.case < len(rows):
        parser.error("case index outside the frozen local-case list")
    if not opt.steps or any(not 0.0001 <= s <= 0.5 or s != round(s, 4) for s in opt.steps) or len(set(opt.steps)) != len(opt.steps):
        parser.error("use distinct steps from 0.0001 to 0.5 seconds with at most four decimal places")
    output = (opt.output or ROOT / f".work/swmm-case-{opt.case}").resolve()
    if not output.is_relative_to((ROOT / ".work").resolve()) or output == (ROOT / ".work").resolve():
        parser.error("output must be a new directory inside hong-kong/.work")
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
        error, ticks, warnings, text = solve(code, keep=True)
        (output / (name + ".rpt")).write_text(text, encoding="utf8")
        row = dict(scenario=label, stepSeconds=step, continuityErrorPercent=error,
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
