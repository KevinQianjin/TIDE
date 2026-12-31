"""Verify synthetic receipts, then reject altered copies. No server or original record is changed."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from common import WORK
from blind_verify import verify_run
from receipts import canonical, require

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
    """Only use a completed synthetic v6 example with a forecast and a saved private receipt."""
    accepted = verify_run(path, False, receipt=receipt)
    require(
        accepted["verification"] and accepted["forecast"] == "ready",
        "Choose a completed v6 forecast",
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
            if any(json.loads(q)["request"]["site"] in (-6, -7) for q in values):

                def field(rows):
                    return next(q for q in rows if q["request"]["site"] in (-6, -7))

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
        # Extra v6 output consistency checks. A changed observation, bill or
        # decision must be rejected, including with the original receipt.
        pred = json.loads((path / "Prediction.json").read_bytes())
        require(pred["selection"]["generation"] == 6)
        # Exercise the segment identity and continuous point independently.
        # Use a second real route from this synthetic opening for the identity check.
        answers = json.loads((path / "GroundTruth.json").read_bytes())["first"]["a"]["sites"]
        require(
            len(answers) >= 2 and pred["sites"],
            "Use a multi-site opening with at least one confirmed site",
        )

        def another_route(d):
            site = d["sites"][0]
            other = next(t for t in answers if t[0] != site["i"])
            site.update(i=other[0], point=[other[2] * 1e-7, other[3] * 1e-7])

        def move_pin(d):
            d["sites"][0]["point"][0] += 0.00001

        expect("diagnosed-route", "Prediction.json", another_route)
        expect("diagnosed-pin", "Prediction.json", move_pin)
        expect("opened-pin", "GroundTruth.json", lambda d: bump(d["first"]["a"]["sites"][0], 2))
        expect("saved-position", private, lambda d: move_pin(d["event"]["body"]))
        expect("pulse-sample-clock", "Prediction.json", lambda d: bump(d["selection"], "timed"))
        expect("unresolved-links", "Prediction.json", lambda d: bump(d["selection"], "blindLinks"))
        expect("visit-signal", "Prediction.json", lambda d: bump(d["selection"], "confirmed"))

        def local_clock(rows):
            row = next(v for v in rows if v["request"]["site"] >= 0)
            row["request"]["ask"] = [] if row["request"]["ask"] else [4]

        if pred["visits"]:
            expect("local-clock", "Observations.jsonl", local_clock)
        expect("bill", "Decisions.jsonl", lambda rows: bump(rows[-1]["result"], "seconds"))
        expect(
            "forecast-advice",
            "Events.jsonl",
            lambda rows: bump(event(rows, "forecast")["body"]["advice"], "compared"),
        )
        expect("initial-availability", "GroundTruth.json", lambda d: bump(d["first"], "available"))

        def change_environment(d):
            scenario = d["first"]["a"]
            if d["first"]["mode"] == "supply":
                scenario["weather"] = 112 if scenario["weather"] != 112 else 88
            else:
                scenario["weather"] = 35 if scenario["weather"] != 35 else 90

        def change_strength(d):
            point = d["first"]["a"]["sites"][0]
            point[1] = 1 if point[1] != 1 else 2

        expect("initial-weather-or-load", "GroundTruth.json", change_environment)
        expect("initial-severity", "GroundTruth.json", change_strength)
        expect("initial-count", "GroundTruth.json", lambda d: d["first"]["a"]["sites"].pop())
        expect(
            "isolation-ended",
            "Prediction.json",
            lambda d: d["isolation"].update(profileRemoved=False),
        )
        expect(
            "policy-cost", "Forecast.json", lambda d: bump(d["decision"]["alternatives"][0], "cost")
        )
        expect(
            "expected-gain",
            "Forecast.json",
            lambda d: bump(d["decision"]["alternatives"][0], "marginal"),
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
