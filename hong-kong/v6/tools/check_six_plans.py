"""Independent end-to-end numeric policy and counterfactual checks.

These are synthetic engineering fixtures. They do not enter sample scores.
"""

import json
import argparse
import sys
import time
from common import ROOT
from receipts import digest, require, canonical
from challenge_sensor import JudgeDevice
from six_observer import Investigator
from six_instrument import read_six
from blind_engine import ask, public, prediction, reading_count
from outlook_packet import solve

sys.path.insert(0, str(ROOT / "tools"))
from selection_bench import make_world  # noqa:E402


def trial(mode):
    world = make_world(mode, 96032185, 3, 3)
    for x, severity in zip(world["sites"], [2, 38, 91], strict=True):
        x[1] = severity
    world["weather"] = 90 if mode == "drain" else 100
    dev = JudgeDevice(mode, world, digest("v6-policy-fixture-" + mode), "adaptive", 100, 200)
    worker = Investigator(mode)
    row = worker.report()
    obs = []
    decisions = []
    reads = 0
    while worker.pending:
        q = ask(row)
        x = read_six(dev, q, len(obs))
        obs.append(dict(request=q, values=x, index=len(obs)))
        reads += reading_count(mode, q["site"], x)
        row = worker.accept(x)
        decisions.append(dict(result=public(row), valid=True))
    decision = prediction(row, len(obs), reads, {})
    require(row["status"] == "located" and len(decision["sites"]) == 3)
    require(any(x["request"]["ask"] == [4] for x in obs))
    before = digest(canonical(decision))
    print(mode, "inspection", row["steps"], decision["sites"], flush=True)

    def progress(plan, j, n, stage, t=None):
        if t is None:
            print(mode, plan, j, n, stage, flush=True)

    start = time.perf_counter()
    plan, body = solve(mode, "adaptive", obs, decisions, decision["sites"], progress)
    summary = plan.summary()
    require(summary["decision"] and summary["evolution"]["particles"] == 500)
    require(all(len(v) == 31 for v in body["frames"].values()))
    require(len(summary["choices"]) > 4 and plan.recommended != "wait")
    require("priority" in plan.actions and len(plan.actions["priority"]["work"]) == 2)
    if mode == "drain":
        require("tailored" in plan.actions)
    require(plan.report["dispersion"] == 2.0)
    require(all(c["metrics"]["error"] < 0.001 for c in plan.choices))
    print(mode, summary["decision"], flush=True)
    # Only now open the independent actual state for the chosen action.
    verify, remain = plan.replay(plan.recommended, dev.plant.result(), progress)
    require(before == digest(canonical(decision)))
    require(all(v >= 0 for v in remain))
    require(verify["match"] and verify["metrics"]["error"] < 0.001)
    require(digest(canonical(plan.summary())) == body["summary"])
    result = dict(
        mode=mode,
        prediction=before,
        forecast=body["summary"],
        decision=summary["decision"],
        recommendation=plan.recommended,
        measures=verify,
        tests=len(obs),
        steps=row["visits"],
        errors={q["id"]: q["metrics"]["error"] for q in plan.choices},
    )
    print(
        mode,
        plan.recommended,
        verify["observed"],
        verify["expected"],
        round(time.perf_counter() - start, 2),
        flush=True,
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    opts = parser.parse_args()
    records = [trial(m) for m in ("supply", "drain")]
    if opts.write:
        (ROOT / "reports/autonomy/forecast.json").write_text(
            json.dumps(records, indent=2) + "\n", encoding="utf8"
        )
