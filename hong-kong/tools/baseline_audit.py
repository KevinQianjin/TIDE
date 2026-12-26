"""Paired replay of every non-exact legacy case. Ground truth is scored here only."""

import argparse
import hashlib
import json
import numpy as np
from common import ROOT
from city_map import arrays
from city_observer import Analyst
from city_plant import District

OLD = ROOT / "reports/city"
OUT = ROOT / "reports/adaptive"
BANDS = ((1, 4), (5, 9), (10, 14), (15, 34))


def legacy():
    for filename in ("supply-trials", "drain-trials", "weak-trials"):
        for line in (OLD / (filename + ".jsonl")).read_bytes().splitlines():
            obj = json.loads(line)
            obj.setdefault("mode", filename.split("-")[0])
            yield obj


def legacy_case(row):
    mode = row["mode"]
    d = arrays(mode)
    n = len(d["a"])
    seed = row["seed"]
    rng = np.random.default_rng(seed)
    k = {
        "none": 0,
        "one": 1,
        "two": 2,
        "three": 3,
        "many": int(rng.integers(4, 13)),
        "paired": 6,
        "weak": int(rng.integers(1, 9)),
        "crowd": 96,
    }[row["scenario"]]
    assert k == row["n"]
    ix = rng.choice(n, k, replace=False)
    if row["scenario"] == "paired":
        ix = d["pairs"][rng.choice(len(d["pairs"]) - 1, 3, False)].ravel()
        degree = rng.integers(60, 101, k)
        degree[::2] = rng.integers(1, 4, 3)
    else:
        degree = rng.integers(1, 101, k)
        if row["scenario"] == "weak":
            low, high = BANDS[row.get("band", 0)]
            degree = rng.integers(low, 35, k)
            degree[0] = rng.integers(low, high + 1)
    assert int(min(degree, default=0)) == row["weakest"]
    positions = d["mid"][ix] + rng.normal(0, 145, (k, 2))
    forcing = int(rng.integers(0, 221)) if mode == "drain" else int(rng.choice([88, 100, 112]))
    return ix, degree, positions, forcing, seed ^ 0xA19136


def make(mode, scenario):
    ix, degree, positions, forcing, seed = scenario
    mid = arrays(mode)["mid"].copy()
    levels = np.zeros(len(mid))
    levels[ix] = degree
    mid[ix] = positions
    env = np.full(len(mid), forcing) if mode == "drain" else [forcing]
    return District(mode, levels, env, mid, seed=seed)


def investigate(row):
    mode = row["mode"]
    case = make(mode, legacy_case(row))
    agent = Analyst(mode)
    while agent.pending:
        agent.accept(case.read(agent.pending["site"]))
    obs = agent.report()
    truth = np.flatnonzero(case.levels).tolist()
    assert row["status"] == obs["status"] and row["visits"] == obs["visits"]
    assert row["missed"] == sorted(set(truth) - set(obs["points"]))
    assert row["extra"] == sorted(set(obs["points"]) - set(truth))
    # Retrospective only. No seed, target ID or known answer sent to the analyst.
    missed = []
    for i in row["missed"]:
        k = int(agent.station[i])
        c = agent.cells.get(k)
        missed.append(
            dict(
                id=i,
                level=case.levels[i],
                pair=k,
                partnerLevels=[float(case.levels[z]) for z in agent.pairs[k] if z >= 0],
                inspected=agent.visits.get(i, 0),
                admitted=c is not None,
                priorScreen=float(agent.bounds[k]),
                posterior=c.info[i]["p"] if c else None,
                raw=agent.signal[k].tolist(),
            )
        )
    global_rss = sum(c.fit for c in agent.cells.values()) + sum(np.delete(agent.null, list(agent.cells)))
    controls = [
        dict(i=i, z=float(agent.check_sum[i] / np.sqrt(n)), visits=n)
        for i, n in agent.visits.items()
        if i not in obs["points"]
    ]
    exhausted = any(q["z"] > 3 and q["visits"] >= 3 for q in controls)
    bad = [dict(station=int(k), rss=c.fit) for k, c in agent.cells.items() if c.bad]
    reason = (
        "omitted_before_visit"
        if missed and not any(m["inspected"] for m in missed)
        else "control_conflict_exhausted"
        if exhausted
        else "local_inconsistency"
        if bad
        else "action_limit"
        if obs["steps"] >= obs["budget"]
        else "unresolved_evidence"
    )
    return dict(
        mode=mode,
        seed=row["seed"],
        scenario=row["scenario"],
        n=len(truth),
        status=obs["status"],
        visits=obs["visits"],
        missed=missed,
        controls=controls,
        conflicts=bad,
        totalRss=float(global_rss),
        confidence=obs["confidence"],
        missedBound=obs["omitted"],
        reason=reason,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", action="store_true")
    opts = parser.parse_args()
    records = list(legacy())
    counts = {key: sum(1 for q in records if q["mode"] == key) for key in ("supply", "drain")}
    assert len(records) == 11816 and all(z == 5908 for z in counts.values())
    cases = []
    for q in records:
        if q["exact"]:
            continue
        result = investigate(q)
        cases.append(result)
        print(q["mode"], q["seed"], result["reason"], result["visits"], result["missed"], flush=True)
    checksums = {
        p.name: hashlib.file_digest(p.open("rb"), "sha256").hexdigest()
        for p in OLD.glob("*-trials.jsonl")
    }
    report = dict(archives=checksums, totals=counts, n=len(records), failures=cases)
    out = OUT if opts.reference else ROOT / ".run"
    out.mkdir(parents=True, exist_ok=True)
    (out / "baseline-failures.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
