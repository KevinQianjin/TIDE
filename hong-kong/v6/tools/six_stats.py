"""Case-stratified paired analysis. No model imports used to choose labels.
Numeric simulator screens are not real outages or independent signed sessions.
"""

import argparse
from collections import Counter, defaultdict
from math import sqrt
import json
import sys
import numpy as np
from receipts import require, digest, canonical
from common import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import six_protocol as protocol
import six_bench as studies
import six_validate as ledger


def ratio(a, b):
    return None if not b else round(float(a) / float(b), 8)


def interval(h, n):
    if not n:
        return None
    z = 1.959963984540054
    p = h / n
    mid = (p + z * z / (2 * n)) / (1 + z * z / n)
    rad = z * sqrt((p * (1 - p) + z * z / (4 * n)) / n) / (1 + z * z / n)
    return [round(max(0.0, mid - rad), 8), round(min(1.0, mid + rad), 8)]


def paired(g, earlier, later, metric):
    before = [r["arms"][earlier] for r in g]
    after = [r["arms"][later] for r in g]

    def delta(k):
        return [int(x[k]) - int(y[k]) for y, x in zip(before, after, strict=True)]

    diff = delta(metric)
    return dict(
        wins=sum(d > 0 for d in diff),
        losses=sum(d < 0 for d in diff),
        tie=diff.count(0),
        net=sum(diff),
    )


def by_severity(group, arm):
    """Count actual faults by their own severity, keeping missing links distinct.

    The set-based metric elsewhere retains the weakest-fault classification.
    These point totals are not independent Bernoulli trials.
    """
    bands = ("1-4", "5-9", "10-14", "15-34", "35-100")
    tally = {key: Counter() for key in bands}
    for case in group:
        item = case["arms"][arm]
        hits, missing = set(item["detected"]), set(case["missing"])
        for p, a in zip(case["truth"], case["levels"], strict=True):
            require(1 <= a <= 100)
            level = sum(a >= cut for cut in (5, 10, 15, 35))
            d = tally[bands[level]]
            d["truth"] += 1
            d["hits"] += int(p in hits)
            d["missing"] += int(p in missing)
            d["recovered"] += int(p in hits and p in missing)
    out = {}
    for key, d in tally.items():
        out[key] = dict(
            truth=d["truth"],
            hits=d["hits"],
            missing=d["missing"],
            recovered=d["recovered"],
            recall=ratio(d["hits"], d["truth"]),
            hiddenRecall=ratio(d["recovered"], d["missing"]),
            liveRecall=ratio(d["hits"] - d["recovered"], d["truth"] - d["missing"]),
        )
    return out


def summarize(g, arm):
    s = studies.measure(g, arm)
    data = [r["arms"][arm] for r in g]
    n = len(data)

    def mean(key):
        return ratio(sum(d[key] for d in data), n)

    def avg(key):
        return ratio(sum(d[key] * d["hits"] for d in data if d["hits"]), s["hits"])

    neg = [d for r, d in zip(g, data, strict=True) if not r["truth"]]
    wrong = sum(bool(d["false"]) for d in neg)
    complete = [d for d in data if d["status"] in ("located", "clear")]
    beliefs = [
        (r, d["decision"]["selection"].get("belief"), d["recovered"])
        for r, d in zip(g, data, strict=True)
    ]
    checks = [
        (len(r["truth"]) - len(r["missing"]) + k, interval) for r, interval, k in beliefs if interval
    ]
    detail = by_severity(g, arm)
    for key in ("truth", "missing", "hits", "recovered"):
        require(s[key] == sum(item[key] for item in detail.values()))
    s.update(
        byPoint=detail,
        strictRate=ratio(s["exact"], n),
        strict95=interval(s["exact"], n),
        precision=ratio(s["hits"], s["hits"] + s["false"]),
        recall=ratio(s["hits"], s["truth"]),
        hiddenRecall=ratio(s["recovered"], s["missing"]),
        missed=s["truth"] - s["hits"],
        recallLive=ratio(s["hits"] - s["recovered"], s["truth"] - s["missing"]),
        hiddenAt={k: ratio(v, s["missing"]) for k, v in s["at"].items()},
        distinct=ratio(sum(len(set(i for i in d["plan"] if i >= 0)) for d in data), n),
        timed=mean("timed"),
        remote=ratio(sum(len(d["remote"]) for d in data), n),
        channels=mean("channels"),
        readings=mean("readings"),
        severityMAE=avg("mae"),
        mapMetres=avg("metres"),
        p95Visits=int(np.quantile([d["visits"] for d in data], 0.95, method="higher")),
        p95Steps=int(np.quantile([d["steps"] for d in data], 0.95, method="higher")),
        negative=dict(
            n=len(neg), alerts=wrong, rate=ratio(wrong, len(neg)), wilson=interval(wrong, len(neg))
        ),
        strictWrong=len(complete) - s["exact"],
        inconclusiveMatch=s["matched"] - s["exact"],
        alarms=sum(bool(d["false"]) for d in data),
        conditionalCount=dict(
            n=len(checks),
            inBand=sum(v["low"] <= k <= v["high"] for k, v in checks),
            centre=sum(v["centre"] == k for k, v in checks),
            width=ratio(sum(v["high"] - v["low"] for k, v in checks), len(checks)),
        ),
        policy=dict(Counter(d["policy"] for d in data)),
    )
    return s


def paired_bootstrap(records, mode, before, after):
    """Sample worlds together, keeping exact counts within coverage x size strata."""
    strata = defaultdict(list)
    fields = [
        "recall",
        "hiddenRecall",
        "false",
        "visits",
        "mobile",
        "steps",
        "cost",
        "seconds",
        "matched",
    ] + ["hidden@" + str(k) for k in studies.BUDGETS]
    denominator = np.array([0, 1] + [2] * 7 + [1] * len(studies.BUDGETS), dtype=int)
    rng = np.random.default_rng(
        [protocol.ANALYSIS["bootstrapSeed"], studies.bench.NETWORKS.index(mode)]
    )
    n = protocol.ANALYSIS["bootstrap"]
    for r in records:
        assert 0 < r["pct"] < 100 and r["mode"] == mode

        def values(name):
            x = r["arms"][name]
            return np.array(
                [
                    x[k]
                    for k in (
                        "hits",
                        "recovered",
                        "false",
                        "visits",
                        "mobile",
                        "steps",
                        "cost",
                        "seconds",
                        "matched",
                    )
                ]
                + [sum(t <= k for t, _ in x["foundAt"]) for k in studies.BUDGETS],
                float,
            )

        strata[(r["pct"], len(r["truth"]))].append(
            [len(r["truth"]), len(r["missing"]), 1, *(values(after) - values(before))]
        )
    blocks = np.zeros((n, 3 + len(fields)), float)
    point = np.zeros(3 + len(fields), float)
    for label in sorted(strata):
        x = np.array(strata[label], float)
        point += x.sum(0)
        for start in range(0, n, 256):
            idx = rng.integers(len(x), size=(min(n - start, 256), len(x)))
            blocks[start : start + len(idx)] += x[idx].sum(1)
    require(np.all(blocks[:, :3] > 0))
    draws = blocks[:, 3:] / blocks[:, denominator]
    bound = np.quantile(draws, [0.025, 0.975], axis=0)
    return {
        k: dict(
            effect=ratio(point[j + 3], point[denominator[j]]), paired95=bound[:, j].round(8).tolist()
        )
        for j, k in enumerate(fields)
    }


def split_min(r):
    s = min(r["levels"], default=0)
    return "0" if not s else "1-4" if s <= 4 else "5-9" if s <= 9 else "10-14" if s <= 14 else "15+"


def slices(suite, records):
    bins = defaultdict(list)
    for r in records:
        z = r["noise"]
        k = min(len(r["truth"]), 4)
        pct = r["pct"]
        if suite in ("stress", "regression", "correlated"):
            bins[f"noise-{z}"].append(r)
            bins[f"noise-{z}-count-{k}"].append(r)
            bins[f"noise-{z}-weakest-{split_min(r)}"].append(r)
        elif suite == "capacity":
            bins[f"pct-{pct}-noise-{z}"].append(r)
        elif suite == "layout":
            bins[r["pattern"]].append(r)
        else:
            bins[f"pct-{pct}"].append(r)
            if not 0 < pct < 100:
                continue
            bins["partial"].append(r)
            bins[f"pct-{pct}-{r['pattern']}"].append(r)
            bins[f"partial-noise-{z}"].append(r)
            bins[f"partial-count-{k}"].append(r)
            bins[f"partial-weakest-{split_min(r)}"].append(r)
            bins[f"partial-{r['pattern']}"].append(r)
    return bins


def analyze(records, suite):
    arms = studies.ARMS[suite]
    document = dict(suite=suite, n=len(records), runs=len(records) * len(arms), networks={})
    for m in studies.bench.NETWORKS:
        group = [r for r in records if r["mode"] == m]
        if not group:
            continue
        bins = slices(suite, group)
        detail = {}
        for k, subset in bins.items():
            stats = {a: summarize(subset, a) for a in arms}
            metric = "exact" if subset[0]["pct"] == 100 else "recovered"
            pairs = {a: paired(subset, a, "v6", metric) for a in arms[:-1]}
            detail[k] = dict(arms=stats, metric=metric, change=pairs)
        if "partial" in bins:
            detail["partial"]["bootstrap"] = {
                a: paired_bootstrap(bins["partial"], m, a, "v6") for a in arms[:-1]
            }
        document["networks"][m] = detail
    return document


def grade(data):
    bymode = {}
    for m in studies.bench.NETWORKS:
        gates = {}
        for s in ("stress", "regression"):
            for z, threshold in protocol.GOALS["stress"][m].items():
                c = data[s]["networks"][m]["noise-" + z]["arms"]["v6"]
                gates[f"{s}-{z}"] = dict(
                    achieved=c["strictRate"],
                    minimum=threshold,
                    passed=c["exact"] >= c["n"] * threshold,
                )
        for s in ("network", "placed"):
            partial = data[s]["networks"][m]["partial"]["arms"]
            v, ref = partial["v6"], partial["v5"]
            for metric in ("recall", "hiddenRecall"):
                gates[f"{s}-{metric}"] = dict(
                    achieved=v[metric], minimum=ref[metric], passed=v[metric] >= ref[metric]
                )
            none = data[s]["networks"][m]["pct-0"]["arms"]["v6"]
            require(
                none["false"]
                == none["hits"]
                == none["exact"]
                == none["visits"]
                == none["readings"]
                == 0
            )
            require(v["exact"] == 0)
        bymode[m] = gates
    return bymode


def build(spec):
    results = {}
    for s in protocol.SIZES:
        results[s] = analyze(ledger.validate(s, spec), s)
    return dict(
        format=6,
        protocol=digest((protocol.OUT / "protocol.json").read_bytes()),
        trials=results,
        goals=grade(results),
        observations=sum(r["n"] for r in results.values()),
        runs=sum(r["runs"] for r in results.values()),
    )


def run(write=False):
    spec = protocol.validate(json.loads((protocol.OUT / "protocol.json").read_bytes()))
    result = build(spec)
    target = protocol.OUT / "metrics.json"
    if write:
        target.write_text(canonical(result) + "\n", encoding="utf8", newline="\n")
    else:
        require(result == json.loads(target.read_bytes()), "Metric ledger differs")
    for m, g in result["goals"].items():
        for name, row in g.items():
            print(
                m,
                name,
                row["achieved"],
                "target",
                row["minimum"],
                "ok" if row["passed"] else "NOT MET",
                flush=True,
            )
    require(
        all(g["passed"] for group in result["goals"].values() for g in group.values()),
        "Numeric gate missed. See metrics for details.",
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    opts = parser.parse_args()
    run(opts.write)
