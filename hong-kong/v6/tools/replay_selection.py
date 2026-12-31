"""Rerun an independent, deterministic slice of the published synthetic study.

The experiment driver gets a regenerated world and settings, never a saved
answer, action list or score. The observer sees only its integer measurements.
This numerical replay checks repeatability, not the Windows process boundary.
"""

import argparse
import gzip
import json
import sys

from common import ROOT
from chamber import fingerprint
from receipts import canonical, digest, require

sys.path.insert(0, str(ROOT / "tools"))
import selection_bench as bench
from verify_selection import OUT, REPEATS, read


def example(job):
    """Choose the quick replay by design fields, before looking at any score."""
    if job["suite"] == "network":
        return (job["j"], job["pct"]) in {(3, 37), (6, 100)}
    if job["suite"] == "stress":
        return job["j"] == 2 and job["noise"] in (100, 200)
    if job["suite"] == "layout":
        return job["j"] == 3
    return job["j"] == 0 and job["noise"] in (150, 200)


def trace_error(row, fresh):
    """Diagnose a drift without relaxing any recorded field or tolerance."""
    for section in ("identity", "survey", "truth", "missing", "responders", "levels", "response"):
        if row.get(section) != fresh.get(section):
            return section
    for arm, saved in row["arms"].items():
        now = fresh["arms"].get(arm, {})
        for field in sorted(set(now) | set(saved)):
            if canonical(now.get(field)) != canonical(saved.get(field)):
                return arm + "." + field
    return "serialized record"


def run(suite, lines=None):
    protocol = read("protocol")
    summary = read(suite)
    require(
        summary["seed"] == protocol["seeds"][suite]
        and summary["repeats"] == protocol["repeats"][suite] == REPEATS[suite]
        and summary["suite"] == suite
        and summary["arms"] == protocol["arms"][suite] == list(bench.strategies(suite))
        and not summary["quick"]
        and summary["code"] == protocol["code"] == fingerprint(selection=True)
        and summary["sources"] == protocol["sources"] == bench.sources(),
        "Installed model, generators or protocol differ from the measured build",
    )
    jobs = bench.trials(summary["seed"], REPEATS[suite], False, suite)
    regenerate = {digest(canonical(job)): job for job in jobs}
    require(len(regenerate) == len(jobs) == summary["cases"], "Study size")
    if lines:
        require(
            len(set(lines)) == len(lines) and all(1 <= n <= len(jobs) for n in lines),
            f"Use unique line numbers between 1 and {len(jobs)}",
        )
    data = gzip.decompress((OUT / (suite + ".jsonl.gz")).read_bytes())
    require(digest(data) == summary["sha256"], "Published trace digest")
    matched = 0
    for num, b in enumerate(data.splitlines(), 1):
        row = json.loads(b)
        item = regenerate.pop(row["identity"], None)
        require(item is not None, f"Unknown or duplicate trial at line {num}")
        chosen = num in lines if lines else example(item)
        if not chosen:
            continue
        fresh = bench.Replay(item).run()
        if canonical(fresh) != canonical(row):
            raise ValueError(f"Replay differs at {suite} line {num}, {trace_error(row, fresh)}")
        print(
            f"{suite} line {num} {item['mode']} {item['pct']}% {item['noise'] / 100:g}x matched",
            flush=True,
        )
        matched += 1
    require(not regenerate and matched == (len(lines) if lines else 4), "Replay sample incomplete")
    print(
        f"Reproduced {matched} cases and {matched * len(summary['arms'])} runs. A matching replay can contain misses."
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--suite", choices=bench.SUITES, default="network")
    ap.add_argument("--line", type=int, action="append", help="1-based JSONL line, repeatable")
    args = ap.parse_args()
    run(args.suite, args.line)


if __name__ == "__main__":
    main()
