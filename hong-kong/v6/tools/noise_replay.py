"""Replay all paired V4 noise cases with the installed public explanation code.

The archived source is read as inert text and compared to its original
fingerprint. Only installed code executes. No old report is rewritten.
"""

import argparse
import json
import sys
from common import ROOT
from receipts import digest, canonical, require

sys.path.insert(0, str(ROOT / "tools"))
import noise_check as noise

ORIGINAL = ROOT / "reports/adaptive/noise.json"
LEGACY = ROOT / "reports/adaptive/v4/blind_limits.py.txt"
CHECK = ROOT / "reports/selection/noise-parity.json"


def sources():
    # The original instrument and policy are unchanged. The current
    # explanation adds mobile-search reasons when the new policy is used.
    historical = noise.sources()
    historical["app/blind_limits.py"] = digest(LEGACY.read_bytes())
    return historical


def statement(rows):
    archive = json.loads(ORIGINAL.read_bytes())
    require(sources() == archive["sources"], "Original paired experiment source")
    require(archive["seed"] == noise.SEED and len(rows) == 144, "Paired noise design")
    require(canonical(rows) == canonical(archive["rows"]), "Different V4 noise trials")
    require(noise.summarize(rows) == archive["metrics"], "Different V4 noise metrics")
    extra = ("app/blind_engine.py", "app/blind_judge.py", "tools/noise_replay.py")
    return dict(
        original=digest(ORIGINAL.read_bytes()),
        archive=digest(LEGACY.read_bytes()),
        code={**noise.sources(), **{f: digest((ROOT / f).read_bytes()) for f in extra}},
        records=digest(canonical(rows)),
        cases=len(rows),
        mode="Recomputed with current explanation code and original paired policy",
    )


def verify():
    recorded = json.loads(CHECK.read_bytes())
    rows = json.loads(ORIGINAL.read_bytes())["rows"]
    require(
        recorded == statement(rows),
        "Installed paired implementation or compatibility evidence differs",
    )


def main():
    opt = argparse.ArgumentParser(description=__doc__)
    opt.add_argument(
        "--write", action="store_true", help="Record the compatibility check after all rows agree"
    )
    write = opt.parse_args().write
    rows = []
    old = json.loads(ORIGINAL.read_bytes())
    for mode in noise.MODES:
        for j in range(noise.N):
            for factor in noise.LEVELS:
                actual = noise.one(mode, j, factor)
                previous = old["rows"][len(rows)]
                if actual != previous:
                    delta = [
                        k for k in set(actual) | set(previous) if actual.get(k) != previous.get(k)
                    ]
                    raise ValueError(
                        f"{mode} trial {j}, noise {factor} changed fields {sorted(delta)}"
                    )
                rows.append(actual)
        print(mode, len(rows), "paired checks cumulative", flush=True)
    report = statement(rows)
    if write:
        require(CHECK.resolve().is_relative_to(ROOT) and not CHECK.is_symlink())
        CHECK.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    verify()
    print(
        "Matched all 144 V4 paired cases, including step, channel and visit counts, and stop reasons."
    )


if __name__ == "__main__":
    main()
