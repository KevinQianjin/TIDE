"""Standalone evidence verifier. It neither imports the live room nor contacts it.

The two terminals retain the signed lock. Compare its hash before trusting a
download. An internally consistent export does not identify a real person.
"""

import argparse
from collections import Counter
from pathlib import Path
import json
from receipts import canonical, digest, require, hexd, verify, statement
from city_map import CITY, arrays
from blind_judge import grade
from blind_engine import Broker, check_packet, LIMIT, reading_count
from chamber import fingerprint
from lowbox import LIVE


def h(data):
    return digest(canonical(data))


def load(folder, name):
    return json.loads((folder / (name + ".json")).read_bytes())


def lines(folder, name):
    return [json.loads(line) for line in (folder / (name + ".jsonl")).read_bytes().splitlines()]


def external_lock(data, prediction, lock, meta):
    # A separately saved receipt is the judge's independent pre-reveal anchor.
    require(data["prediction"] == canonical(prediction), "Judge retained a different prediction")
    require(
        data["hash"] == h(prediction)
        and data["server"] == meta["server"]
        and data["judge"] == prediction["judge"],
        "Judge or display identity does not match",
    )
    if meta["version"] == 2:
        require(data["event"] == lock, "Judge retained a different signed diagnosis")
    else:
        for key in ("header", "head", "sig"):
            require(data["event"][key] == lock[key], "Judge retained a different lock")
    return True


def verify_run(folder, replay=True, expected=None, receipt=None, *, verified_inputs=None):
    folder = Path(folder).resolve()
    meta = load(folder, "PublicNetwork")
    record = lines(folder, "Events")
    # Pin one immutable copy for the entire verification, including both seals.
    saved = json.loads(Path(receipt).read_bytes()) if receipt is not None else None
    if receipt is not None:
        require(isinstance(saved, dict), "Invalid external receipt")
        if meta["version"] == 2:
            first_seal = next((e for e in record if e["header"]["verb"] == "seal"), None)
            second_seal = next((e for e in record if e["header"]["verb"] == "epoch"), None)
            require(
                saved.get("first") == first_seal and saved.get("second") == second_seal,
                "Judge retained a different seal",
            )
    observations = lines(folder, "Observations")
    decisions = lines(folder, "Decisions")
    commitment = load(folder, "Commitment")
    prediction = load(folder, "Prediction")
    truth = load(folder, "GroundTruth")
    result = load(folder, "Verification")
    run = hexd(meta["room"], 32)
    server = hexd(meta["server"])
    mode = meta["mode"]
    require(mode in ("supply", "drain") and meta["version"] in (1, 2))
    # Reproduce older signed challenges with the geometry rules they committed to.
    # The create event must contain this exact signed public manifest.
    network_only = "pinPolicy" in meta
    require(not network_only or meta["pinPolicy"] == "network-v1", "Unknown pin policy")
    forecast = None
    require(
        meta["network"] == digest((CITY / (mode + ".json.gz")).read_bytes())
        and meta["links"] == len(arrays(mode)["a"])
    )
    selection = "modelPolicy" in meta
    if selection:
        from model_field import VERSION
        from six_field import VERSION as V6

        if meta["modelPolicy"] == V6:
            selection = "six"
            VERSION = V6
        elif meta["modelPolicy"] == "masked-joint-7":
            selection = "seven"
            VERSION = "masked-joint-7"

        require(
            meta["modelPolicy"] == VERSION
            and meta["version"] == 2
            and meta["observer"] == fingerprint(selection=selection),
            "Unknown model policy",
        )
    legacy = not selection and meta["observer"] != fingerprint()
    if legacy:
        require(meta["observer"] == fingerprint(True), "Inference manifest does not match")
    reasons = "reasonPolicy" in meta
    if reasons:
        require(not legacy and meta["reasonPolicy"] == "observations-v1", "Unknown reasons")
    coverage_detail = "coveragePolicy" in meta
    if coverage_detail:
        require(
            not legacy and meta["coveragePolicy"] == "observed-links-v1", "Unknown coverage policy"
        )
    if "noiseChoices" in meta:
        require(not legacy and meta["noiseChoices"] == [100, 150, 200], "Unsupported instrument")
    if "noisePct" in truth["first"]:
        require("noiseChoices" in meta, "No sealed noise protocol")
    profile = meta["hardware"]
    require(profile in ("adaptive", "sparse"))
    require(0 < len(observations) == len(decisions) <= LIMIT)
    require(set(commitment) == {"first", "second"} and len(record) <= 220)
    if expected:
        require(hexd(expected) == h(prediction), "Different external lock")
    expect = "create"
    observer = None
    last = "0" * 64
    stamp = 0
    j = 0
    judge = None
    epoch = None
    visits = Counter()
    stopped = False
    phase = "waiting"
    first = second = None
    prior = None
    try:
        for idx, ev in enumerate(record):
            hdr = ev["header"]
            verb = hdr["verb"]
            body = ev["body"]
            require(
                hdr["room"] == run
                and hdr["time"] >= stamp
                and hdr["prev"] == last
                and hdr["n"] == idx,
                "Timeline",
            )
            require(
                hdr["state"]
                in (
                    "waiting",
                    "paired",
                    "sealed",
                    "running",
                    "checkpoint",
                    "settling",
                    "locked",
                    "received",
                    "revealed",
                )
            )
            stamp = hdr["time"]
            require(hdr["verb"] == expect and ev["head"] == h(hdr), "Event sequence or hash")
            verify(server, statement(run, "event", last, h(hdr)), ev["sig"])
            if verb == "measure":
                require(body is None and j < len(observations))
                body = observations[j]["values"]
            require(hdr["body"] == h(body), "Body changed")
            if verb == "join":
                judge = hexd(body["public"])
            if verb in ("join", "seal", "epoch", "ack", "measure", "reveal"):
                verify(judge, statement(run, verb, last, h(body)), hdr["judge"])
            else:
                require(hdr["judge"] is None)
            if verb != "measure":
                require(hdr["decision"] == h(None))
            if verb == "create":
                require(idx == 0 and body == meta)
                expect = "join"
            elif verb == "join":
                phase, expect = "paired", "seal"
            elif verb == "seal":
                first = hexd(body["seal"])
                require(first == commitment["first"])
                if body["monitor"]:
                    require(profile == "adaptive")
                    profile = "monitor"
                phase, expect = "sealed", "start"
            elif verb == "start":
                proof = body["proof"]
                require(
                    proof["code"] == meta["observer"]
                    and proof["appContainer"]
                    and proof["capabilities"] == 0
                )
                require(proof["writeDenied"] and proof["outsideDenied"] and proof["networkDenied"])
                if replay:
                    observer = Broker(mode, profile, legacy=legacy, selection=selection)
                    require(
                        observer.report == body["initial"] and observer.worker.proof == proof,
                        "Initial state",
                    )
                prior = body["initial"]
                phase, expect = "running", "measure"
            elif verb == "measure":
                sample = observations[j]
                require(
                    set(sample) == {"request", "values", "index"} and type(sample["index"]) is int
                )
                q = sample["request"]
                require(
                    set(q) == {"site", "ask"} and type(q["site"]) is int and type(q["ask"]) is list
                )
                require(
                    sample["index"] == j and h(q) == record[idx - 1]["header"]["request"],
                    "Unrequested reading",
                )
                require(not stopped and prior["pending"]["site"] == q["site"])
                check_packet(mode, profile, q, body, selection=selection)
                if q["site"] in (-6, -7):
                    require(
                        j == 1 and observations[0]["request"]["site"] == -1, "Unexpected field sweep"
                    )
                if not body:
                    stopped = True
                elif q["site"] >= 0:
                    visits[q["site"]] += 1
                    require(visits[q["site"]] <= 3, "Visit budget")
                decision = decisions[j]
                require(
                    h(decision) == hdr["decision"] and decision["requestHash"] == h(q),
                    "Decision changed",
                )
                require(
                    decision["criteria"] == prior["pending"]
                    and decision["inputs"] == reading_count(mode, q["site"], body)
                )
                require(decision["valid"] == bool(body) and decision["site"] == q["site"])
                if replay:
                    require(observer.request == q, "Replayed instrument request differs")
                    require(h(observer.submit(body)) == h(decision), "Replayed decision differs")
                prior = decision["result"]
                j += 1
                require(prior["visits"] == sum(visits.values()))
                if prior["pending"] is None:
                    phase, expect = "settling", "lock"
                    require(j == len(observations))
                elif prior["pending"]["site"] == -5:
                    phase, expect = "checkpoint", "epoch"
                else:
                    phase, expect = "running", "measure"
                if phase == "running":
                    require(decision["nextHash"] == hdr["request"])
            elif verb == "epoch":
                require(profile == "monitor" and j == 1 and second is None)
                epoch = last
                second = hexd(body["seal"])
                require(hdr["request"] == decisions[0]["nextHash"])
                phase, expect = "running", "measure"
            elif verb == "lock":
                if receipt is not None:
                    external_lock(saved, prediction, ev, meta)
                require(
                    body == prediction and prediction["chain"] == last and prediction["room"] == run
                )
                require(
                    prediction["mode"] == mode
                    and prediction["profile"] == profile
                    and prediction["judge"] == judge
                )
                require(
                    prediction["first"] == first
                    and prediction["second"] == second == commitment["second"]
                )
                require(
                    prediction["isolation"]["profileRemoved"]
                    and prediction["actions"] == j - int(stopped)
                )
                require(
                    prediction["readings"]
                    == sum(
                        reading_count(mode, q["request"]["site"], q["values"]) for q in observations
                    )
                )
                require(prediction["visits"] == sum(visits.values()))
                if selection and (profile != "monitor" or selection in ("six", "seven")):
                    require(
                        "selection" in prior and prediction.get("selection") == prior["selection"],
                        "Model choice not bound to lock",
                    )
                else:
                    require("selection" not in prediction, "Unversioned model choice")
                if reasons:
                    from blind_limits import explain

                    require(
                        prediction.get("limitations") == explain(mode, profile, prior, observations),
                        "Reasons do not match the signed trace",
                    )
                else:
                    require("limitations" not in prediction, "Unversioned explanation")
                if replay:
                    require(observer.locked and observer.worker.closed and observer.worker.exit == 0)
                    for key, value in observer.locked.items():
                        require(body[key] == value, "Locked " + key)
                phase, expect = "locked", "ack"
            elif verb == "ack":
                require(body == {"prediction": h(prediction)})
                phase, expect = "received", "forecast" if meta["version"] == 2 else "reveal"
            elif verb == "forecast":
                require(meta["version"] == 2 and body["prediction"] == h(prediction))
                if receipt is not None:
                    require(saved.get("forecast") == ev, "The retained pre-reveal forecast differs")
                status = body["status"]
                if status == "ready":
                    require(prediction["readings"] > 0)
                    source = folder / "Forecast.json"
                    require(
                        source.is_file()
                        and not source.is_symlink()
                        and source.resolve().parent == folder
                    )
                    summary = load(folder, "Forecast")
                    require(h(summary) == hexd(body["summary"]), "Forecast was changed")
                    require(
                        summary["sized"] == meta["links"] and summary["choices"][0]["id"] == "wait"
                    )
                    require(set(body["frames"]) == {c["id"] for c in summary["choices"]})
                    for c in summary["choices"]:
                        frames = body["frames"][c["id"]]
                        require(
                            len(c["frames"]) == len(frames) == 31 and all(hexd(k) for k in frames)
                        )
                    from outlook_packet import measures

                    require(
                        body
                        == dict(
                            measures(mode, summary),
                            prediction=h(prediction),
                            status="ready",
                            summary=h(summary),
                            frames=body["frames"],
                        )
                    )
                else:
                    require(
                        set(body) == {"status", "prediction"}
                        and status == ("no-data" if not prediction["readings"] else "unavailable")
                    )
                forecast = body
                expect = "reveal"
            elif verb == "reveal":
                require(body == truth)
                phase, expect = "revealed", "grade"
            elif verb == "grade":
                require(body == result)
                require(
                    grade(
                        run,
                        mode,
                        profile,
                        truth,
                        prediction,
                        first,
                        second,
                        epoch,
                        observations,
                        network_only=network_only,
                        coverage_detail=coverage_detail,
                    )
                    == result,
                    "Independent score differs",
                )
                require(result["verified"], "Readings do not match the opened source")
                expect = "finished"
            else:
                raise ValueError("Unexpected event")
            require(phase == hdr["state"])
            if phase != "running":
                require(hdr["request"] == h(None))
            last = ev["head"]
        require(expect == "finished" and j == len(observations), "Incomplete chain")
        if verified_inputs is not None:
            verified_inputs.update(
                meta=meta,
                forecast=forecast,
                truth=truth,
                observations=observations,
                decisions=decisions,
                prediction=prediction,
            )
        return dict(
            room=run,
            events=len(record),
            observations=j,
            prediction=h(prediction),
            head=last,
            forecast=forecast["status"] if forecast else "legacy",
            forecastSHA256=forecast.get("summary") if forecast else None,
            reproduced=replay,
            profile=profile,
            verification=True,
            exact=result["exact"],
        )
    finally:
        if observer:
            observer.close()


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("path", nargs="?", default=".")
    a.add_argument("--prediction", help="SHA-256 of the lock saved independently by the judge")
    a.add_argument("--receipt", type=Path, help="Separate pre-reveal JSON saved on the judge device")
    args = a.parse_args()
    from lowbox import enable_cleanup

    enable_cleanup()
    print("TIDE | Replaying observed packets in a temporary read-only Windows AppContainer...")
    checked = verify_run(args.path, True, args.prediction, args.receipt)
    if args.receipt:
        print("PASS | Exact signed lock retained by the independent judge.")
    require(not LIVE)
    print(json.dumps(checked, indent=2))
    print(
        "PASS | Commitments, signatures, event order, AI decisions, source observations and grade agree."
    )
    print(
        "Compare the prediction hash with the copy held by the judge. Exact is the diagnosis outcome."
    )
