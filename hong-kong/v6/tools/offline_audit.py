"""Post hoc coverage diagnostics. Never imported by the decision process.

Cross-tabulate already scored links. Reconstruct one-hop coverage directly
from public adjacency, including links in another hydraulic group. A live
neighbour does not imply that a sensitive channel was sampled there.
"""

from pathlib import Path
import argparse
import json

import numpy as np
from common import ROOT
from adaptive_meter import graph
from receipts import require, digest

REPORT = ROOT / "reports" / "selection" / "neighbours.json"


def empty():
    return dict(faults=0, visited=0, hits=0)


class Coverage:
    def __init__(self):
        self.results = {}

    def add(self, row, live):
        if row["suite"] not in ("layout", "network") or not 0 < row["pct"] < 100:
            return
        mode = row["mode"]
        net = graph(mode)
        ptr, idx = net["edgePtr"], net["edgeIdx"]
        require(len(ptr) == len(live) + 1 and ptr[-1] == len(idx))
        # Give terminal empty rows a valid index, then mask all zero-degree rows.
        support = np.append(live[idx], False)
        near = np.logical_or.reduceat(support, ptr[:-1]) & (ptr[:-1] != ptr[1:])
        reach = int(np.count_nonzero(live | near))
        auto = row["arms"]["auto"]
        require(
            all(a["spatial"] == reach for k, a in row["arms"].items() if k != "paired"),
            "Initial one-hop coverage",
        )
        sample = "network" if row["suite"] == "network" else "layout-" + row["pattern"]
        record = self.results.setdefault(mode, {}).setdefault(
            sample,
            dict(
                cases=0,
                links=0,
                reached=0,
                live=0,
                all=empty(),
                bySignal={
                    k: {b: empty() for b in ("all", "1-4", "5-9", "10-100")}
                    for k in ("live", "silent-adjacent", "silent-far")
                },
            ),
        )
        record["cases"] += 1
        record["links"] += len(live)
        record["reached"] += reach
        record["live"] += int(live.sum())
        truth = set(row["truth"])
        detected = truth.intersection(auto["detected"])
        visited = truth.intersection(auto["planned"])
        missing = truth.intersection(row["missing"])
        require(len(detected) == auto["hits"] and len(missing & detected) == auto["recovered"])
        require((detected & missing) <= set(auto["fieldVisits"]), "No unpaid recovery")
        for i, level in zip(row["truth"], row["levels"], strict=True):
            key = "live" if live[i] else "silent-adjacent" if near[i] else "silent-far"
            signal = record["bySignal"][key]
            band = "1-4" if level <= 4 else "5-9" if level < 10 else "10-100"
            for cell in (record["all"], signal["all"], signal[band]):
                cell["faults"] += 1
                cell["visited"] += int(i in visited)
                cell["hits"] += int(i in detected)

    def check(self, write=False):
        require(set(self.results) == {"supply", "drain"})
        for groups in self.results.values():
            require(set(groups) == {"network", "layout-scattered", "layout-cluster"})
            for sample, r in groups.items():
                require(r["cases"] == (1728 if sample == "network" else 128))
                require(r["live"] <= r["reached"] <= r["links"])
                require(
                    all(
                        sum(group["all"][k] for group in r["bySignal"].values()) == r["all"][k]
                        for k in r["all"]
                    )
                )
        payload = dict(
            description="Exploratory breakdown of Auto, partial coverage only. A visit counts a distinct true fault visited at least once. Adjacent means at least one neighbour returned a first packet. Far means none did. Neither implies hydraulic observability.",
            method=digest(Path(__file__).read_bytes()),
            studies={
                name: digest((REPORT.parent / (name + ".json")).read_bytes())
                for name in ("network", "layout")
            },
            counts=self.results,
        )
        if write:
            require(REPORT.resolve().is_relative_to(ROOT) and not REPORT.is_symlink())
            REPORT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf8", newline="\n")
        require(payload == json.loads(REPORT.read_bytes()), "Neighbourhood totals")
        print("Initial one-hop coverage and fault groups verified", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Create the secondary diagnostic report")
    args = parser.parse_args()
    import sys

    sys.path.insert(0, str(ROOT / "tools"))
    from verify_selection import ledger, read

    audit = Coverage()
    for suite in ("network", "layout"):
        ledger(suite, read("protocol"), audit)
    audit.check(args.write)


if __name__ == "__main__":
    main()
