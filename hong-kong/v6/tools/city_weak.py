"""Locked extra blind set, stratified by minimum severity, separate from the main benchmark."""

import sys
import json
import hashlib
import argparse
import numpy as np
from common import ROOT
from city_map import MODES

sys.path.insert(0, str(ROOT / "tools"))
from city_bench import trial, summary

OUT = ROOT / ".run" / "weak"
BANDS = ((1, 4), (5, 9), (10, 14), (15, 34))
COUNT = 512
SEED = 306112262965


def shard(index):
    lo, hi = BANDS[index]
    OUT.mkdir(parents=True, exist_ok=True)
    for m, mode in enumerate(MODES):
        rng = np.random.default_rng([SEED, m, index])
        target = OUT / f"{mode}-{index}.jsonl"
        rows = []
        for i in range(COUNT):
            seed = int(rng.integers(2**55, 2**56))
            row = trial(mode, "weak", seed, i == 0, weak_range=(lo, hi))
            assert lo <= row["weakest"] <= hi
            row.update(band=index, mode=mode)
            rows.append(row)
        target.write_text(
            "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows), encoding="utf8"
        )
        r = summary(rows)
        print(mode, lo, hi, r["exact"], COUNT, r["visits"], flush=True)


def merge(reference):
    target = ROOT / "reports" / "city" if reference else OUT
    all_rows = []
    tables = {}
    for mode in MODES:
        rows = []
        grouped = {}
        for index, (lo, hi) in enumerate(BANDS):
            subset = [
                json.loads(line) for line in (OUT / f"{mode}-{index}.jsonl").read_bytes().splitlines()
            ]
            assert len(subset) == COUNT and all(
                t["band"] == index and t["mode"] == mode and lo <= t["weakest"] <= hi for t in subset
            )
            rows.extend(subset)
            grouped[f"{lo}-{hi}"] = summary(subset)
        grouped["all"] = summary(rows)
        print(mode, grouped["all"])
        tables[mode] = grouped
        all_rows.extend(rows)
    assert len({t["seed"] for t in all_rows}) == len(all_rows)
    trials = target / "weak-trials.jsonl"
    trials.write_text(
        "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in all_rows), encoding="utf8"
    )
    result = dict(
        seed=SEED,
        strata=BANDS,
        perGroup=COUNT,
        sha256=hashlib.sha256(trials.read_bytes()).hexdigest(),
        tables=tables,
    )
    (target / "weak-blind.json").write_text(json.dumps(result, indent=2), encoding="utf8")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--shard", type=int, choices=range(len(BANDS)))
    p.add_argument("--reference", action="store_true")
    args = p.parse_args()
    if args.shard is None:
        merge(args.reference)
    else:
        shard(args.shard)
