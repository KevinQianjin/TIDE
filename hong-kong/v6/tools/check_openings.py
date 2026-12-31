"""Verify synthetic receipts, then reject altered copies. No server or original record is changed."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from common import ROOT, WORK
from blind_verify import verify_run
from receipts import canonical, digest, require

NAMES = (
    "PublicNetwork.json",
    "Commitment.json",
    "Prediction.json",
    "Observations.jsonl",
    "Decisions.jsonl",
    "Events.jsonl",
    "Forecast.json",
    "GroundTruth.json",
    "Verification.json",
)


def checks(path, receipt):
    """Only use a completed synthetic v2 example with a forecast and a saved private receipt."""
    accepted = verify_run(path, False, receipt=receipt)
    require(
        accepted["verification"] and accepted["forecast"] == "ready",
        "Choose a completed v2 forecast",
    )
    private = "judge.json"
    rejected = []
    with TemporaryDirectory(prefix="copy-test-", dir=WORK) as temp:
        dest = Path(temp)
        for name in NAMES:
            (dest / name).write_bytes((path / name).read_bytes())
        (dest / private).write_bytes(receipt.read_bytes())
        require(verify_run(dest, False, receipt=dest / private) == accepted)

        def expect(label, name, mutate):
            f = dest / name
            old = f.read_bytes()
            try:
                rows = name.endswith(".jsonl")
                data = [json.loads(line) for line in old.splitlines()] if rows else json.loads(old)
                mutate(data)
                f.write_text(
                    "\n".join(map(canonical, data)) + "\n" if rows else canonical(data),
                    encoding="ascii",
                )
                try:
                    verify_run(dest, False, receipt=dest / private)
                except ValueError:
                    rejected.append(label)
                else:
                    raise AssertionError("Accepted a changed " + label)
            finally:
                f.write_bytes(old)

        def bump(row, k):
            row[k] += 1

        def wrong(d, key):
            d[key] = "0" * len(d[key]) if set(d[key]) != {"0"} else "1" * len(d[key])

        def event(rows, verb):
            return next(r for r in rows if r["header"]["verb"] == verb)

        def flip(rows):
            rows[-2], rows[-3] = rows[-3], rows[-2]

        expect("public-network", "PublicNetwork.json", lambda d: wrong(d, "network"))
        expect("commitment", "Commitment.json", lambda d: wrong(d, "first"))
        expect("locked-diagnosis", "Prediction.json", lambda d: bump(d, "visits"))
        if "limitations" in json.loads((path / "Prediction.json").read_bytes()):
            expect(
                "explanation",
                "Prediction.json",
                lambda d: d["limitations"].append(dict(kind="interrupted")),
            )
        if "selection" in json.loads((path / "Prediction.json").read_bytes()):
            expect("model-policy", "PublicNetwork.json", lambda d: wrong(d, "modelPolicy"))
            expect("expert-map", "Prediction.json", lambda d: wrong(d["selection"], "assignment"))
            expect(
                "model-steps",
                "Decisions.jsonl",
                lambda rows: bump(rows[0]["result"]["selection"], "spatial"),
            )
            expect("receipt-model", private, lambda d: bump(d["event"]["body"]["selection"], "extra"))
            values = (path / "Observations.jsonl").read_bytes().splitlines()
            if any(json.loads(q)["request"]["site"] == -6 for q in values):

                def field(rows):
                    return next(q for q in rows if q["request"]["site"] == -6)

                expect(
                    "hydraulic-channel",
                    "Observations.jsonl",
                    lambda rows: bump(field(rows)["request"]["ask"], 0),
                )
                expect(
                    "hydraulic-epoch",
                    "Observations.jsonl",
                    lambda rows: bump(field(rows)["values"], 3),
                )
        expect("measurement", "Observations.jsonl", lambda d: bump(d[0]["values"], -1))
        expect("request", "Observations.jsonl", lambda d: bump(d[0]["request"], "site"))
        expect("decision", "Decisions.jsonl", lambda d: bump(d[0], "deltaCost"))
        expect("event-order", "Events.jsonl", flip)
        expect("judge-ack", "Events.jsonl", lambda d: wrong(event(d, "ack")["header"], "judge"))
        expect("display-event", "Events.jsonl", lambda d: wrong(event(d, "lock"), "sig"))
        expect(
            "frame-hash",
            "Events.jsonl",
            lambda d: wrong(event(d, "forecast")["body"]["frames"]["wait"], 1),
        )
        expect("forecast", "Forecast.json", lambda d: bump(d["choices"][0]["metrics"], "volume"))
        expect("minute", "Forecast.json", lambda d: bump(d["choices"][0]["frames"][5], "t"))
        expect("opened-answer", "GroundTruth.json", lambda d: wrong(d["first"], "salt"))
        if "noisePct" in json.loads((path / "GroundTruth.json").read_bytes())["first"]:

            def change_level(d):
                d["noisePct"] = 150 if d["noisePct"] != 150 else 200

            expect("sealed-noise", "GroundTruth.json", lambda d: change_level(d["first"]))
            expect("noise-grade", "Verification.json", change_level)
        expect("grade", "Verification.json", lambda d: bump(d, "hits"))
        expect("receipt-identity", private, lambda d: wrong(d, "judge"))
        expect("receipt-seal", private, lambda d: wrong(d["first"], "head"))
        expect("receipt-lock", private, lambda d: bump(d["event"]["body"], "visits"))
        expect("receipt-forecast", private, lambda d: wrong(d["forecast"]["body"], "summary"))
        require(verify_run(dest, False, receipt=dest / private) == accepted)
    return dict(
        mode=json.loads((path / "PublicNetwork.json").read_bytes())["mode"],
        unchanged=True,
        forecast=accepted["forecast"],
        rejected=rejected,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--reference",
        action="store_true",
        help="Run both generated browser fixtures and store aggregate only",
    )
    ap.add_argument("--case", nargs=2, metavar=("EVIDENCE", "RECEIPT"), type=Path)
    opt = ap.parse_args()
    if opt.case and not opt.reference:
        print(checks(*opt.case))
        return
    if not opt.reference or opt.case:
        ap.error("Specify --case EVIDENCE RECEIPT or --reference")
    rows = []
    for tag in ("blind-supply-normal-en-full", "blind-drain-storm-zh-full"):
        stem = ROOT / ".work" / tag
        meta = json.loads(stem.with_suffix(".json").read_bytes())
        folder = WORK / "browser-runs" / meta["room"]
        require(
            folder.resolve().parent == (WORK / "browser-runs").resolve()
            and meta["verified"]
            and not meta["errors"]
        )
        rows.append(checks(folder, stem.with_name(tag + "-private.json")))
        print(tag, len(rows[-1]["rejected"]), "changes rejected", flush=True)
    sources = {
        f: digest((ROOT / f).read_bytes()) for f in ("app/blind_verify.py", "tools/check_openings.py")
    }
    report = dict(cases=rows, sources=sources)
    (ROOT / "reports/adaptive/integrity.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
