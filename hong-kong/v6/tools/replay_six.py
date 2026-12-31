"""Recreate chosen numeric comparisons using public seeds, without altering records.

The scenario and judge apparatus only belong to Match. It starts the same
numeric observer as the held-out study and exposes only its measurements.
The signed Windows acceptance evidence is separate from these numeric runs.
"""

import argparse
import json
import sys
import gzip
import random
from pathlib import Path

from receipts import require, canonical, digest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import six_protocol as spec
import six_bench as study


def sample(suite, item):
    """One predeclared independent check per network and suite."""
    if suite == "capacity":
        return item["j"] == 0 and item["pct"] == 100 and item["noise"] == 200
    if suite == "layout":
        return item["j"] == 3 and item["pattern"] == "cluster"
    if suite in ("network", "placed"):
        return item["j"] == 3 and item["pct"] == 37
    return item["j"] == 7 and item["noise"] == 200


def replay(suite, protocol, jobs=None, *, per_network=0, every=False):
    test = protocol["tests"][suite]
    if jobs is None:
        jobs = study.jobs(suite, test["seed"], test["repeat"])
    if every:
        selected = jobs
    elif per_network:
        selected = []
        for mode in study.bench.NETWORKS:
            choices = [j for j in jobs if j["mode"] == mode]
            rng = random.Random(str(test["seed"]) + mode + "-review")
            selected.extend(rng.sample(choices, min(per_network, len(choices))))
    else:
        selected = [j for j in jobs if sample(suite, j)]
        require(len(selected) == 2 and {j["mode"] for j in selected} == set(study.bench.NETWORKS))
    expected = {digest(canonical(c)): c for c in selected}
    require(len(expected) == len(selected) > 0)
    n = 0
    with gzip.open(study.RECORD / (suite + ".jsonl.gz"), "rb") as stream:
        for line in stream:
            key = json.loads(line)["identity"]
            if key not in expected:
                continue
            rule = expected.pop(key)
            fresh = study.Match(rule, suite).paired(test["arms"])
            require((canonical(fresh) + "\n").encode("ascii") == line, "Different replay for " + key)
            n += 1
            if not expected:
                break
            if not n % 100:
                print(suite, n, "pairs reproduced", flush=True)
    require(n == len(selected) and not expected)
    print(
        suite,
        n,
        "conditions, all",
        n * len(test["arms"]),
        "policy runs matched byte for byte",
        flush=True,
    )
    return n


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--suite", choices=study.SUITES)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--per-network", type=int, default=0)
    group.add_argument("--all", action="store_true")
    a = p.parse_args()
    require(a.per_network >= 0)
    plan = spec.validate(json.loads((spec.OUT / "protocol.json").read_bytes()))
    for s in [a.suite] if a.suite else plan["tests"]:
        replay(s, plan, per_network=a.per_network, every=a.all)
