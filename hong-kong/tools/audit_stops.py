"""Explain full-coverage strict failures without changing the frozen study.

Replay each automatic failure with the installed observer. Keep the answers
inside the experimental device until the requests and verdict are fixed.
This secondary analysis never changes the reported score or stopping rules.
"""

from collections import Counter
import argparse
import json
from pathlib import Path
import sys
from common import ROOT
from blind_limits import explain
from chamber import fingerprint
from receipts import digest, canonical, require

sys.path.insert(0, str(ROOT / "tools"))
import selection_bench as bench
import selection_stats as stats

BASE = ROOT / "reports/selection"
OUT = BASE / "stops.json"


def inspect(item, trial):
    device = bench.Replay(item)
    observer = bench.Autonomous(item["mode"])
    report = observer.report()
    events = []
    nth = Counter()
    values = 0
    while observer.pending:
        require(len(events) < bench.LIMIT, "Budget exceeded")
        request = bench.ask(report)
        i = request["site"]
        packet = device.take(request, nth[i])
        nth[i] += 1
        require(packet, "Full station response expected")
        report = observer.accept(packet)
        events.append(dict(request=request, values=packet))
        values += bench.reading_count(item["mode"], i, packet)
    reasons = explain(item["mode"], "adaptive", report, events)
    # Only now compare this diagnosis with the recorded decision and label.
    pred = bench.prediction(report, len(events), values, {})
    a = trial["arms"]["auto"]
    require(
        [e["request"]["site"] for e in events] == a["planned"]
        and values == a["readings"]
        and report["status"] == a["status"]
        and report["visits"] == a["visits"]
        and report["selection"]["assignment"] == a["assigned"]
        and report["confidence"] == a["confidence"]
        and report["cost"] == a["cost"]
        and sorted(p["i"] for p in pred["sites"]) == a["detected"],
        "Replay trace drift",
    )
    require(all(trial["survey"].get(k) == v for k, v in device.first.items()), "Survey changed")
    outcome = bench.score(item["mode"], pred, item["world"])
    require(all(outcome[k] == a[k] for k in ("exact", "matched", "hits", "false")))
    return dict(
        identity=trial["identity"],
        reasons=reasons,
        status=a["status"],
        matched=a["matched"],
        mode=trial["mode"],
        noise=trial["noise"],
    )


def summary(rows, details):
    expected = [r for r in rows if not r["arms"]["auto"]["exact"]]
    require(len(expected) == len(details))
    for trial, item in zip(expected, details, strict=True):
        a = trial["arms"]["auto"]
        require(
            (item["identity"], item["mode"], item["noise"], item["status"], item["matched"])
            == (trial["identity"], trial["mode"], trial["noise"], a["status"], a["matched"])
        )
        require(bool(item["reasons"]) == (a["status"] in ("uncertain", "partial")))
        for reason in item["reasons"]:
            if reason["kind"] == "repeat":
                require(
                    reason["site"] >= 0
                    and a["planned"].count(reason["site"]) == reason["visits"] == 3
                    and reason["site"] not in a["detected"]
                    and reason["score"] >= reason["limit"]
                    and reason["count"] >= 1,
                    "Unresolved negative check",
                )
    totals = {}
    for mode in bench.NETWORKS:
        totals[mode] = {}
        for factor in bench.NOISE:
            group = [r for r in details if r["mode"] == mode and r["noise"] == factor]
            totals[mode][str(factor)] = dict(
                failed=len(group),
                matched=sum(x["matched"] for x in group),
                reasonCounts=dict(Counter(y["kind"] for x in group for y in x["reasons"])),
                repeatedMatches=sum(
                    x["matched"] and any(y["kind"] == "repeat" for y in x["reasons"]) for x in group
                ),
            )
    return dict(
        details=details,
        counts=totals,
        observer=fingerprint(selection=True),
        source=bench.sources(),
        report=digest((BASE / "stress.json").read_bytes()),
        analysis=digest(Path(__file__).read_bytes()),
        explanation=digest((ROOT / "app/blind_limits.py").read_bytes()),
    )


def check(rows):
    report = json.loads(OUT.read_bytes())
    require(report == summary(rows, report["details"]), "Stop explanation summary drift")
    print(
        "Recorded stopping reasons verified for",
        len(report["details"]),
        "strict failures",
        flush=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Store the new secondary analysis")
    args = parser.parse_args()
    protocol = json.loads((BASE / "protocol.json").read_bytes())
    require(
        protocol["code"] == fingerprint(selection=True) and protocol["sources"] == bench.sources()
    )
    suite = "stress"
    jobs = bench.trials(protocol["seeds"][suite], protocol["repeats"][suite], False, suite)
    cases = {digest(canonical(t)): t for t in jobs}
    rows = stats.rows(suite)
    require(len(rows) == len(cases) == 3072 and set(cases) == {r["identity"] for r in rows})
    details = []
    for row in rows:
        if row["arms"]["auto"]["exact"]:
            continue
        result = inspect(cases[row["identity"]], row)
        details.append(result)
        if len(details) % 25 == 0:
            print("Replayed", len(details), flush=True)
    report = summary(rows, details)
    if args.write:
        require(OUT.resolve().is_relative_to(ROOT) and not OUT.is_symlink())
        OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    require(report == json.loads(OUT.read_bytes()), "Recomputed reasons differ")
    print(report["counts"], flush=True)


if __name__ == "__main__":
    main()
