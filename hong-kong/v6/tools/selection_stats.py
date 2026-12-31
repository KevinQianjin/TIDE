"""Uncertainty on paired acquisition results, at the level of hidden worlds.

No learning, calibration, or strategy selection happens in this module.
"""

import gzip
import json
from math import sqrt
from pathlib import Path
import sys
import numpy as np
from common import ROOT
from receipts import require, digest

sys.path.insert(0, str(ROOT / "tools"))
from selection_bench import NETWORKS, ARMS, NOISE, COUNTS, GRID  # noqa: E402

EVIDENCE = ROOT / "reports/selection"
B = 4000
SEED = 8435251
NOISE_LABELS = ("1x", "1.5x", "2x")


def rows(suite):
    data = gzip.decompress((EVIDENCE / (suite + ".jsonl.gz")).read_bytes())
    return [json.loads(r) for r in data.splitlines()]


def wilson(hits, n):
    if not n:
        return None
    z = 1.959963984540054
    p = hits / n
    v = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / v
    spread = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / v
    return [round(max(0.0, mid - spread), 6), round(min(1.0, mid + spread), 6)]


def grade(sample, arm):
    results = [q["arms"][arm] for q in sample]
    n = len(sample)
    exact = sum(v["exact"] for v in results)
    count = sum(len(r["truth"]) for r in sample)
    mis = sum(len(r["missing"]) for r in sample)
    hits = sum(v["hits"] for v in results)
    restored = sum(v["recovered"] for v in results)
    return dict(
        n=n,
        exact=exact,
        matched=sum(v["matched"] for v in results),
        wilson=wilson(exact, n),
        truth=count,
        hits=hits,
        missed=count - hits,
        wrong=sum(v["false"] for v in results),
        offline=mis,
        recovered=restored,
        online=count - mis,
        onlineHits=hits - restored,
        visits=round(sum(v["visits"] for v in results) / n, 5),
        actions=round(sum(v["steps"] for v in results) / n, 5),
        cost=round(sum(v["cost"] for v in results) / n, 5),
    )


def by_count(sample, arm):
    result = {"all": grade(sample, arm)}
    for key in ("0", "1", "2", "3", "4+", "weak"):
        if key == "weak":
            group = [v for v in sample if min(v["levels"], default=101) < 5]
        else:
            group = [
                v
                for v in sample
                if (len(v["truth"]) >= 4 if key == "4+" else len(v["truth"]) == int(key))
            ]
        if group:
            result[key] = grade(group, arm)
    return result


def paired(rows):
    """Fixed design. Resample independent worlds within count × online strata.

    Each hidden world contributes all its strategies together. Denominators
    at each stratum are fixed. Do not treat individual faults, or repeated
    settings from the other two studies, as independent trials.
    """
    cells = [
        sorted([q for q in rows if q["pct"] == pct and len(q["truth"]) == k], key=lambda q: q["j"])
        for pct in GRID[1:-1]
        for k in COUNTS
    ]
    m = len(cells[0])
    require(m > 0 and all(len(v) == m for v in cells))
    n = m * len(cells)
    faults = sum(len(row["truth"]) for c in cells for row in c)
    sums = np.asarray(
        [
            [
                [
                    [v["hits"], v["matched"], v["visits"], v["cost"], v["false"]]
                    for v in [r["arms"][a] for a in ARMS]
                ]
                for r in cell
            ]
            for cell in cells
        ],
        dtype=float,
    )
    scale = np.array([faults, n, n, n, n])
    point = sums.sum(axis=(0, 1)) / scale
    rng = np.random.default_rng(SEED)
    sample = np.zeros((B, len(ARMS), 5))
    for j, arr in enumerate(sums):
        selection = rng.integers(m, size=(B, m))
        sample += arr[selection].sum(axis=1)
    sample /= scale

    def result(x, observed):
        return {
            key: dict(
                value=round(float(observed[i]), 6),
                interval=np.quantile(x[:, i], [0.025, 0.975]).round(6).tolist(),
            )
            for i, key in enumerate(["recall", "matched", "visits", "cost", "falsePerCase"])
        }

    return dict(
        cases=n,
        truth=faults,
        arms={a: result(sample[:, j], point[j]) for j, a in enumerate(ARMS)},
        difference={
            a: result(sample[:, -1] - sample[:, j], point[-1] - point[j])
            for j, a in enumerate(ARMS[:-1])
        },
    )


def summary(network, stress, layout):
    output = {}
    for mode in NETWORKS:
        net = [r for r in network if r["mode"] == mode]
        high = [r for r in stress if r["mode"] == mode]
        where = [r for r in layout if r["mode"] == mode]
        arms = {}
        for arm in ("paired", "auto"):
            tests = {}
            for noise, key in zip(NOISE, NOISE_LABELS, strict=True):
                tests[key] = by_count([r for r in high if r["noise"] == noise], arm)
            arms[arm] = tests
        gap = [r for r in net if 0 < r["pct"] < 100]
        noiseError = [abs(r["arms"]["auto"]["noise"] - r["noise"] / 100) for r in net if r["pct"]]
        output[mode] = dict(
            partial=by_count(gap, "auto"),
            paired=paired(net),
            stress=arms,
            estimateMAE=round(float(np.mean(noiseError)), 6),
            layout={
                p: {a: grade([v for v in where if v["pattern"] == p], a) for a in ARMS}
                for p in ("cluster", "scattered")
            },
        )
    return dict(
        summary=output,
        seed=SEED,
        draws=B,
        interval=0.95,
        conditioning=["mode", "pct", "count"],
        comparison="auto minus comparator on partial coverage",
        code=digest(Path(__file__).read_bytes()),
    )


if __name__ == "__main__":
    report = summary(rows("network"), rows("stress"), rows("layout"))
    (EVIDENCE / "statistics.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n"
    )
    for m, s in report["summary"].items():
        print(m, s["partial"]["all"], s["paired"]["difference"]["hybrid"])
