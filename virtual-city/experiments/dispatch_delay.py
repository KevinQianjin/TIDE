"""Offline timing experiment on public synthetic storms. No policy receives trial data.

Run with the edition's Python. The default checks the aggregate used by the
source preview. --json prints a fresh aggregate and never writes a report.
"""
import argparse
import csv
from dataclasses import dataclass
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import statistics
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "app"))
from harbour.flood.blind import SECONDS
from harbour.flood.forecast import WAIT, forward, joint_error
from harbour.flood.hydro import Case, FULL, HORIZON, Pulse, START
from harbour.flood.maintenance import Method
from harbour.flood.plant import Plant
from harbour.flood.terrain import DT

SOURCE = ROOT / "reports/economy-service.csv"
SNAPSHOT = Path(__file__).with_name("dispatch-delay.json")
DELAYS = range(0, 121, DT)


@dataclass(frozen=True)
class TimedJet(Method):
    """Keep jet recovery, targets and travel fixed. Only dispatch time changes."""
    before_dispatch: int = 0

    @property
    def delay(self):
        return self.before_dispatch + super().delay


def pairs(raw):
    """Pair by ID before selecting waits. Reject drift and incomplete controls."""
    rows = {"limited": {}, "pulsed": {}}
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8"))):
        policy, key = row["policy"], int(row["id"])
        if policy not in rows or row["task"] != "light" or key in rows[policy]:
            raise ValueError("Unexpected or duplicate service case")
        rows[policy][key] = row
    if not rows["limited"] or rows["limited"].keys() != rows["pulsed"].keys():
        raise ValueError("Incomplete policy pairing")

    for key in sorted(rows["limited"]):
        early, full = rows["limited"][key], rows["pulsed"][key]
        fields = ("count", "sites", "loss", "cells", "origins", "untreatedCm")
        if any(early[k] != full[k] for k in fields):
            raise ValueError("Mismatched storm or clogs")
        if early["option"] != "wait":
            continue
        prefix, scans = early["scans"].split(), full["scans"].split()
        if (not prefix or scans[:len(prefix)] != prefix or len(scans) <= len(prefix)
                or int(early["visits"]) != len(prefix) + 1 or int(full["visits"]) != len(scans) + 1):
            raise ValueError("Full verification must continue the same inspection sequence")
        if (early["abstain"] != "1" or early["remaining"] != early["count"]
                or early["afterCm"] != early["untreatedCm"] or full["option"] != "jet"
                or full["remaining"] != "0" or not full["targets"]
                or sorted(full["targets"].split()) != sorted(full["estimated"].split())):
            raise ValueError("Expected an unresolved wait and a verified jet plan")
        yield early, full


def plant_for(row):
    def tuples(field):
        return tuple(tuple(map(int, item.split("/"))) for item in row[field].split())

    if row["cells"].startswith("all/"):
        pulse = Pulse(int(row["cells"].split("/")[1]))
    else:
        cells = tuples("cells")
        pulse = Pulse(cells[0][1], cells[0][0], cells, tuples("origins"))
    sites = map(int, row["sites"].split("+"))
    losses = map(int, row["loss"].split())
    case = Case.from_points(zip(sites, losses, strict=True))
    if len(case.points) != int(row["count"]):
        raise ValueError("Inconsistent clog count")
    return Plant.build(pulse, case)


def rollout(plant, at, action):
    if not 0 <= action.delay < HORIZON:
        raise ValueError("Crew must finish within the replay")
    run = forward(plant.cases, np.ones(1), plant.boundary, at, plant.pipes,
                  plant.surface, np.array([0]), action)
    errors = (joint_error(run.pipes, run.surface)[1],
              run.pipes.budget_error()[1], run.surface.relative)
    if not all(math.isfinite(e) and e < 1e-8 for e in errors):
        raise ValueError("Failed water balance")
    return run


def score(run):
    loss = 100 * (1 - run.pipes.after[0] / FULL)
    return (float(run.surface.peak[0] * 100), float(run.pipes.spill[1:].sum()),
            int(np.count_nonzero(loss > .0001)))


def replay(early, full):
    plant = plant_for(early)
    at = START + SECONDS * int(early["visits"])
    visits = int(full["visits"]) - int(early["visits"])
    # Freeze the *recorded decision* rather than selecting sites from truth.
    first, *rest = map(int, full["targets"].split())
    method = Method("jet", first, tuple(rest))
    finish = visits * SECONDS + method.delay
    rain_end = int(np.flatnonzero(plant.boundary > 0)[-1]) - at

    control = rollout(plant, at, WAIT)
    baseline = score(control)
    # Also verify the original decision-time window, which starts later.
    original = score(rollout(plant, at + visits * SECONDS, method))
    for result, row in ((baseline, early), (original, full)):
        if (not math.isclose(result[0], float(row["afterCm"]), abs_tol=1e-7)
                or result[2] != int(row["remaining"])):
            raise ValueError("Could not reproduce the published service outcome")

    results = []
    for extra in DELAYS:
        jet = TimedJet("jet", first, tuple(rest), visits * SECONDS + extra)
        run = rollout(plant, at, jet)
        # A repair completed at t first affects (t, t+1]. Past spill stays put.
        before = slice(None, jet.delay + 1)
        frames = slice(None, jet.delay // run.surface.step + 1)
        if (not np.array_equal(run.pipes.spill[before], control.pipes.spill[before])
                or not np.array_equal(run.pipes.volume[before], control.pipes.volume[before])
                or not np.array_equal(run.surface.depth[frames], control.surface.depth[frames])):
            raise ValueError("Intervention changed the pre-clearance trajectory")
        result = score(run)
        if extra == 0 and not math.isclose(result[0], original[0], abs_tol=1e-7):
            raise ValueError("Earlier comparison window changed the published peak")
        results.append(result)
    return visits, finish, rain_end, baseline, results


def experiment(raw):
    runs = [replay(*pair) for pair in pairs(raw)]
    if not runs or len({r[2] for r in runs}) != 1:
        raise ValueError("Expected waits with a common rain end")
    controls = [r[3] for r in runs]

    def summary(scores):
        return dict(meanPeakCm=round(statistics.fmean(s[0] for s in scores), 6),
                    meanSpillM3=round(statistics.fmean(s[1] for s in scores), 6),
                    clogsLeft=sum(s[2] for s in scores))

    delays = []
    for i, extra in enumerate(DELAYS):
        scores = [r[4][i] for r in runs]
        lower = sum(s[0] < c[0] - 1e-7 for s, c in zip(scores, controls, strict=True))
        delays.append(dict(extraSeconds=extra, lowerPeaks=lower, **summary(scores)))
    return dict(synthetic=True, sourceSha256=sha256(raw).hexdigest(), cases=len(runs),
                horizonSeconds=HORIZON, rainEndSeconds=runs[0][2],
                extraVisits=sum(r[0] for r in runs),
                firstFinishSeconds=min(r[1] for r in runs), lastFinishSeconds=max(r[1] for r in runs),
                noRepair=summary(controls), delays=delays)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print only the public aggregate")
    args = parser.parse_args()
    result = experiment(SOURCE.read_bytes())
    if args.json:
        print(json.dumps(result, indent=2, allow_nan=False))
    elif result != json.loads(SNAPSHOT.read_bytes()):
        raise SystemExit("Dispatch timing results differ from the source preview")
    else:
        print(f"PASS {result['cases']} paired storms, {len(result['delays'])} extra delays, "
              "published controls, pre-clearance trajectories and water balance")


if __name__ == "__main__":
    main()
