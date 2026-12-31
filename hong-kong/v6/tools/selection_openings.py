"""Acceptance checks on new, local synthetic browser exports, saving totals only.

Requires the two matching mixed-availability zh full fixtures. Never scan
sessions and never execute a verifier taken from an arbitrary submission.
"""

import argparse
import json
import sys
from zipfile import ZipFile

from common import ROOT, WORK
from receipts import require, digest, hexd
from blind_verify import verify_run
from blind_export import dependencies, VERIFY, HELP
from lowbox import LIVE, enable_cleanup
import chamber

sys.path.insert(0, str(ROOT / "tools"))
from check_openings import checks, NAMES  # noqa: E402

FILES = (
    "tools/selection_openings.py",
    "tools/check_openings.py",
    "tools/citychallenge.cjs",
    "app/blind_verify.py",
    "app/blind_export.py",
    "app/blind_report.py",
    "app/blind_judge.py",
    "app/blind_engine.py",
    "app/model_instrument.py",
    "web/tide.js",
    "web/blind.css",
    "web/tide.html",
)


def audit(mode):
    stem = ROOT / ".work" / ("v5-blind-" + mode + "-mixed-zh-full")
    meta = json.loads(stem.with_suffix(".json").read_bytes())
    base = WORK / "browser-runs"
    folder = base / hexd(meta["room"], 32)
    require(
        folder.resolve().parent == base.resolve()
        and folder.resolve().is_relative_to(ROOT)
        and not folder.is_symlink()
        and not meta["errors"]
        and meta["verified"]
        and meta["mode"] == mode
        and meta["exp"] == "mixed"
        and meta["profileRemoved"]
    )
    receipt = stem.with_name(stem.name + "-private.json")
    # This replay uses the locally installed verifier and pinned public inputs.
    result = verify_run(folder, True, receipt=receipt)
    require(result["reproduced"] and result["verification"] and not LIVE)
    test = checks(folder, receipt)
    require(test["mode"] == mode and len(test["rejected"]) == 27)
    expected = set(dependencies(mode, False))
    with ZipFile(stem.with_suffix(".zip")) as z:
        keys = expected | set(NAMES) | {"Challenge.pdf", "Verify.bat", "READ-ME.txt"}
        require(set(z.namelist()) == keys and len(z.namelist()) == len(keys))
        for f in keys - {"Verify.bat", "READ-ME.txt"}:
            p = (ROOT if f in expected else folder) / f
            require(
                p.resolve().is_relative_to(ROOT)
                and not p.is_symlink()
                and z.read(f) == p.read_bytes()
            )
        require(z.read("Verify.bat").decode("utf8") == VERIFY.replace("\n", "\r\n"))
        require(z.read("READ-ME.txt").decode("utf8") == HELP)
        require(z.read("Challenge.pdf").startswith(b"%PDF-"))
    test.update(
        replay=True,
        archive=True,
        privateReceipt=True,
        removed=True,
        measurements=meta["readings"],
        telemetry=meta["selection"]["telemetry"],
    )
    return test


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", action="store_true")
    opt = ap.parse_args()
    enable_cleanup()
    chamber.INSTANCE = "qa-v5-openings"
    rows = []
    for mode in ("supply", "drain"):
        record = audit(mode)
        rows.append(record)
        print(
            mode,
            "lock and download verified,",
            len(record["rejected"]),
            "mutations rejected",
            flush=True,
        )
    if opt.reference:
        report = dict(
            cases=rows,
            observer=chamber.fingerprint(selection=True),
            sources={p: digest((ROOT / p).read_bytes()) for p in FILES},
        )
        (ROOT / "reports/selection/openings.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n"
        )


if __name__ == "__main__":
    main()
