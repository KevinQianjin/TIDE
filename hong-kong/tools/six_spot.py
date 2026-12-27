"""Supplemental blind picks. No network, account or third-party CLI required.

A reviewer saw only six re-labelled input-equality tokens, two anonymous
classes, and the sampling bounds. Indices were supplied after the main
protocol was sealed. These extra replays never affect training or scores.
"""

import argparse
import gzip
import json
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
from common import ROOT
from receipts import canonical, digest, require

sys.path.insert(0, str(Path(__file__).resolve().parent))
import six_protocol  # noqa: E402
import six_bench as study  # noqa: E402

CHOICES = {
    "pairs": [[2, 6], [3, 5]],
    "X": [317, 2723, 4049, 5097, 6373, 8789, 9779, 11963],
    "Y": [1091, 1919, 4399, 5627, 6667, 7951, 10363, 11201],
}
# Fourth column is a local row key never included in the blind prompt.
MASKS = [
    [1, "X", "F", 2],
    [2, "Y", "X", 1],
    [3, "X", "T", 0],
    [4, "Y", "B", 2],
    [5, "X", "T", 1],
    [6, "Y", "X", 0],
]
CLASSES = {"X": "supply", "Y": "drain"}
SEAL = ROOT / ".work" / "neon-independent.json"


def compare_tokens():
    records = json.loads((study.RECORD / "custody.json").read_bytes())["evidence"]
    aliases = {idx: (category, token) for idx, category, token, _ in MASKS}
    rows = {idx: records[CLASSES[category]][j]["trace"] for idx, category, _, j in MASKS}
    require(len(rows) == 6 and set(rows) == set(range(1, 7)))
    pairs = []
    for a, b in combinations(sorted(rows), 2):
        same = aliases[a][0] == aliases[b][0] and rows[a]["packets"] == rows[b]["packets"]
        require(same == (aliases[a] == aliases[b]))
        if same:
            require(
                all(
                    rows[a][k] == rows[b][k]
                    for k in ("firstRequest", "decisions", "lock", "forecast")
                )
            )
            pairs.append([a, b])
    require(pairs == CHOICES["pairs"])
    print("Two anonymous equivalence predictions matched all covered output fields.", flush=True)


def subjects(spec):
    test = spec["tests"]["stress"]
    seed = test["seed"]
    n = test["repeat"] * len(study.bench.COUNTS)
    keys = [(m, j, z) for m in study.bench.NETWORKS for j in range(n) for z in study.bench.NOISE]
    require(len(keys) == 24576)
    # Mirror the original shuffled dispatch order, then restrict to a network.
    np.random.default_rng([seed, 27965]).shuffle(keys)
    for label, mode in CLASSES.items():
        order = [(j, z) for m, j, z in keys if m == mode]
        picks = CHOICES[label]
        require(len(order) == 12288 and len(picks) == 8)
        for bin_index, pos in enumerate(picks):
            require(
                type(pos) is int and pos // 1536 == bin_index and pos % 1536 not in (0, 768, 1535)
            )
            j, noise = order[pos]
            yield dict(
                mode=mode,
                j=j,
                pct=100,
                noise=noise,
                pattern="scattered",
                world=study.bench.make_world(mode, seed, j),
                salt=digest(f"sensor-series-stress-{seed}-{mode}-{j}-100"),
                suite="stress",
            )


def project(spec):
    selected = list(subjects(spec))
    results = {}
    for item in selected:
        row = study.Match(item, "stress").paired(spec["tests"]["stress"]["arms"])
        key = digest(canonical(item))
        require(key == row["identity"])
        results[key] = digest((canonical(row) + "\n").encode("ascii"))
    require(len(results) == 16)
    return results


def run(early=False, compare=False):
    spec = six_protocol.validate(json.loads((study.RECORD / "protocol.json").read_bytes()))
    compare_tokens()
    if early or compare:
        # Only the isolated local audit uses this scratch evidence.
        receipt = ROOT / ".work" / "independent-blind" / "neon-response.txt"
        require(json.loads(receipt.read_text("utf-8-sig")) == CHOICES)
    if compare:
        results = json.loads(SEAL.read_bytes())
        require(set(results) == {digest(canonical(q)) for q in subjects(spec)})
    else:
        results = project(spec)
    if early:
        SEAL.parent.mkdir(exist_ok=True)
        with SEAL.open("x", encoding="ascii") as f:
            f.write(canonical(results))
        print(
            "Independent replays fixed before final ledger comparison. 16 picks, 48 runs.", flush=True
        )
        return
    with gzip.open(study.RECORD / "stress.jsonl.gz", "rb") as stream:
        for line in stream:
            key = json.loads(line)["identity"]
            if key in results:
                require(results.pop(key) == digest(line), "Secondary blind selection mismatch")
    require(not results)
    print("16 extra selections and all 48 policy runs matched the stress ledger.", flush=True)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    part = args.add_mutually_exclusive_group()
    part.add_argument("--early", action="store_true")
    part.add_argument("--compare", action="store_true")
    flags = args.parse_args()
    run(flags.early, flags.compare)
