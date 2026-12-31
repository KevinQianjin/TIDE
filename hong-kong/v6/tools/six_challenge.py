"""Black-box challenge acceptance. Every diagnosis uses the live OS boundary."""

import argparse
import json
import time
import secrets
import sys
from common import ROOT, WORK
from receipts import Signer, statement, require
from city_map import catalogue, degrees, east, lateral
import blind_room as game
from challenge_sensor import JudgeDevice
from six_instrument import read_six as read_device
from model_field import FIELD, MAX_FIELD
from six_field import VERSION, ACTIVE
from selection import MOBILE_LIMIT
from station_feed import Standard
from lowbox import LIVE

sys.path.insert(0, str(ROOT / "tools"))
SOURCES = (
    "app/blind_export.py",
    "app/blind_verify.py",
    "app/blind_room.py",
    "app/blind_engine.py",
    "app/blind_report.py",
    "app/blind_limits.py",
    "app/blind_judge.py",
    "app/chamber.py",
    "app/lowbox.py",
    "app/receipts.py",
    "app/challenge_sensor.py",
    "app/model_instrument.py",
    "app/six_instrument.py",
    "app/six_repeat.py",
    "app/aftercare.py",
    "app/outlook_packet.py",
    "app/six_review.py",
    "app/six_plan.py",
    "app/city_plans.py",
    "app/metropolis.py",
    "app/judge_bridge.py",
    "tools/six_challenge.py",
)


def provenance():
    import chamber
    from receipts import digest

    return dict(
        sources={f: digest((ROOT / f).read_bytes()) for f in SOURCES},
        worker=chamber.fingerprint(selection="six"),
    )


CASES = (
    "normal",
    "off",
    "swap",
    "stable",
    "change",
    "pauseOff",
    "clear",
    "physical",
    "online0",
    "online1",
    "online37",
    "online99",
    "weather",
    "noise150",
    "noise200",
    "mixed",
)


def invalid(call, q):
    before = q.chain, len(q.events)
    try:
        call()
    except ValueError, TypeError, KeyError, RuntimeError:
        require((q.chain, len(q.events)) == before)
    else:
        raise AssertionError("Illegal transition accepted")


def automatic(mode, variant, save=False, replay=False):
    start = time.monotonic()
    import chamber

    chamber.INSTANCE = "qa-active-" + mode
    game.RECORDS = WORK / "challenge-qa-v6"
    hw = "sparse" if variant == "physical" else "adaptive"
    exp = variant if variant in ("swap", "off", "change", "stable") else "normal"
    mon = exp in ("stable", "change")
    links = catalogue(mode)["links"]
    assert variant in CASES
    data = game.create(mode, hw)
    q = game.current(data["state"]["common"]["room"])
    other = Signer()
    s = Signer()

    def send(kind, body, who=s, invite=False, head=None):
        h = head or q.chain
        sig = who.sign(statement(q.run, kind, h, game.request_hash(body)))
        return q.judge_action(kind, h, sig, body, data["invite"] if invite else None)

    def world(points):
        sites = []
        for i, p in points:
            # Maintain exactly the same host IDs, severities and test cases.
            # Some previous label centres are off the polyline on curved links.
            _, _, foot = lateral(mode, i, east([links[i]["x"], links[i]["y"]]))
            x, y = degrees(foot)
            sites.append([i, p, round(x * 1e7), round(y * 1e7)])
        return dict(sites=sites, weather=90 if mode == "drain" else 100, cells=[])

    a = world([] if variant == "clear" else [(19, 1), (222, 36), (49841, 92)])
    if variant == "weather":
        if mode == "drain":
            from weather import INDEX, freeze_bulletin

            a.update(weather=0, bulletin=freeze_bulletin(INDEX["archive3"]))
        else:
            a.update(weather=112)
    b = world([(681, 87), (17348, 55)])
    first = dict(
        mode=mode,
        room=q.run,
        v=1,
        exp=exp,
        salt=secrets.token_hex(32),
        a=a,
        b=b if exp == "swap" else None,
    )
    pct = int(variant[6:]) if variant.startswith("online") else 100
    noise = int(variant[5:]) if variant.startswith("noise") else 150 if variant == "mixed" else 100
    if variant == "mixed":
        pct = 37
    if variant.startswith("online") or variant == "normal" or noise != 100:
        first.update(available=pct)
        if pct:
            first.update(noisePct=noise)
    second = None
    try:
        invalid(lambda: q.operator("start", q.op), q)
        join = dict(public=s.public, inviteHash=game.digest(data["invite"]))
        invalid(lambda: send("join", join), q)
        send("join", join, invite=True)
        invalid(lambda: send("join", join, invite=True), q)
        invalid(lambda: send("reveal", {}), q)
        seal = dict(monitor=mon, seal=game.request_hash(first))
        invalid(lambda: send("seal", dict(seal, world=a)), q)
        for field in (
            "noisePct",
            "available",
            "seed",
            "rain",
            "weather",
            "level",
            "expected",
            "sites",
            "settings",
            "cells",
        ):
            invalid(lambda: send("seal", dict(seal, **{field: noise})), q)
        invalid(lambda: send("seal", seal, other), q)
        send("seal", seal)
        invalid(lambda: send("seal", seal), q)
        snap = q.snapshot()
        require(snap["valueCount"] == 0 and not snap["truth"] and not snap["prediction"])
        invalid(lambda: send("measure", [1, 2, 3]), q)
        invalid(lambda: q.operator("pace-3", q.op), q)
        invalid(lambda: q.operator("pace-2", "unauthorized"), q)
        q.operator("start", q.op)
        old = q.snapshot(judge=True)
        for k in (1, 2, 5, 10, 0):
            q.operator("pace-" + str(k), q.op)
            now = q.snapshot(judge=True)
            require(
                now["pace"] == k
                and all(
                    now[field] == old[field] for field in ("head", "request", "count", "valueCount")
                )
            )
        raw_device = JudgeDevice(mode, first["b"] or a, first["salt"], hw, pct, noise)
        stop_at = {"off": 0, "pauseOff": 1}.get(variant, -1)
        while q.state in ("running", "checkpoint"):
            if q.state == "checkpoint":
                require(len(q.observations) == 1)
                second = dict(
                    room=q.run,
                    salt=secrets.token_hex(32),
                    parent=q.commit,
                    after=q.chain,
                    world=b if variant == "change" else a,
                )
                invalid(lambda: send("epoch", dict(seal=q.commit)), q)
                send("epoch", dict(seal=game.request_hash(second)))
                raw_device = JudgeDevice(mode, second["world"], second["salt"], hw)
            j = len(q.observations)
            snap = q.snapshot(judge=True)
            req = snap["request"]
            require(q.snapshot(judge=True)["request"] == req and q.snapshot()["request"] is None)
            if not j:
                invalid(lambda: send("measure", [True]), q)
                invalid(lambda: send("measure", {"sites": []}), q)
                invalid(lambda: send("measure", [2]), q)
                invalid(lambda: send("measure", [], other), q)
                q.operator("pause", q.op)
                invalid(lambda: send("measure", []), q)
                q.operator("resume", q.op)
                invalid(lambda: send("reveal", {}), q)
            if hw == "adaptive":
                require(q.engine.worker.instrument == "six")
                require((q.engine.worker.repeat is not None) == mon)
                require(set(req) == {"site", "ask"})
                if req["site"] >= 0:
                    require(req["ask"] in ([], [4]))
                for private in (
                    "weather",
                    "cells",
                    "noisePct",
                    "exp",
                    "salt",
                    "settings",
                    "trueCount",
                    "totalFaults",
                    "treatment",
                ):
                    require(private not in q.engine.report)
            raw = [] if j == stop_at else read_device(raw_device, req, j)
            h = q.chain
            send("measure", raw)
            invalid(lambda: send("measure", [], head=h), q)
            require(q.score is None and q.opening is None)
        require(q.state == "locked" and not LIVE and q.engine.worker.exit == 0)
        pred = q.snapshot()["prediction"]
        why = [e["kind"] for e in q.locked["limitations"]]
        require(bool(why) == (q.locked["status"] in ("partial", "uncertain")))
        if variant in ("off", "online0"):
            require(why == ["no-data"])
        if variant == "pauseOff":
            require(why == ["interrupted"])
        if 0 < pct < 100:
            require("coverage" in why)
        invalid(lambda: send("measure", []), q)
        invalid(lambda: send("reveal", {}), q)
        invalid(lambda: send("ack", dict(prediction="a" * 64)), q)
        invalid(lambda: q.operator("reveal", q.op), q)
        from aftercare import command

        invalid(lambda: command("open", dict(room=q.run), False), q)
        truth = dict(first=first, second=second)
        with q.guard:
            send("ack", dict(prediction=game.digest(pred)))
            invalid(lambda: send("reveal", truth), q)
        end = time.monotonic() + 260
        while q.forecast is None and time.monotonic() < end:
            time.sleep(0.1)
        require(q.forecast and q.state == "received" and q.opening is None and q.score is None)
        require(not (q.path / "GroundTruth.json").exists())
        receipt = q.forecast["body"]
        require(receipt["prediction"] == game.digest(pred))
        require(
            receipt["status"] == ("ready" if q.locked["readings"] else "no-data"),
            "Pre-reveal forecast not available",
        )
        if q.locked["readings"]:
            ui = command("open", dict(room=q.run), False)
            req = dict(room=q.run, round=1, token=ui["token"])
            require("env" not in ui["report"] and "ask" not in ui["report"])
            pre = command("predict", req, False)["snapshot"]
            require(game.digest(pre) == receipt["summary"])
            require(
                game.digest(command("frame", dict(req, plan="wait", t=30), False))
                == receipt["frames"]["wait"][30]
            )
            for op, task in (
                ("execute", dict(plan=q.preview.recommended)),
                ("review", dict(step=0)),
                ("frame", dict(plan="verified", t=0)),
                ("follow", {}),
            ):
                invalid(lambda: command(op, dict(req, **task), False), q)
            require(q.opening is None and q.score is None)
        else:
            invalid(lambda: command("open", dict(room=q.run), False), q)
        invalid(lambda: send("reveal", truth, other), q)
        invalid(lambda: send("reveal", dict(first=dict(first, salt="1" * 64), second=second)), q)
        if "noisePct" in first:
            altered = dict(truth, first=dict(first, noisePct=100 if noise != 100 else 200))
            invalid(lambda: send("reveal", altered), q)
            require("noisePct" not in game.canonical(q.snapshot()))
        send("reveal", truth)
        require(q.score.get("noisePct", 100) == noise)
        if q.locked["readings"]:
            require(command("predict", req, False)["snapshot"] == pre)
            command("close", req, False)
        invalid(lambda: send("reveal", truth), q)
        require(q.snapshot()["prediction"] == pred and q.score["verified"])
        if variant == "swap":
            require(not q.score["exact"] and q.score["sourceScore"]["exact"])
        elif variant in ("normal", "stable", "change", "clear", "weather"):
            require(q.score["exact"])
        elif variant in ("pauseOff", "off"):
            require(q.score["status"] == "uncertain" and not q.score["exact"])
            if variant == "off":
                require(not q.locked["sites"] and q.locked["readings"] == 0)
        elif variant.startswith("online") or variant == "mixed":
            require(
                q.score["offlineMisses"]
                == sum(r["status"] == "miss" and not r["observed"] for r in q.score["rows"])
            )
            # A silent station cannot confirm a fault. Only a separate,
            # billed direct visit may provide that missing evidence.
            recovered = {
                r["i"] for r in q.score["rows"] if not r["observed"] and r["status"] == "hit"
            }
            mobile = {v["site"] for v in q.decisions if v["valid"] and v["reason"] == "mobile"}
            require(recovered <= mobile and len(recovered) == q.locked["selection"].get("added", 0))
            for i in recovered:
                record = next(z for z in q.decisions[-1]["result"]["evidence"] if z["i"] == i)
                require(
                    record["mobile"]
                    and record["positive"]
                    and record["verdict"] == "confirmed"
                    and record["p"] >= 0.999
                    and record["visits"] > 0
                    and record["z"] >= 4.75
                )
            require(q.score["status"] in ("partial", "uncertain") and not q.score["exact"])
            require(q.locked["available"] == (pct * q.locked["meters"] + 50) // 100)
            require(q.score["available"] == pct and q.locked["confidence"] is None)
            if not pct:
                require(q.locked["readings"] == 0 and q.locked["visits"] == 0)
            else:
                observed = set(q.decisions[0]["observedStations"])
                require(len(observed) == q.locked["available"])
                meter = Standard(mode)
                for item in q.observations[1:]:
                    req = item["request"]
                    if req["site"] in (FIELD, ACTIVE):
                        require(req["site"] == ACTIVE)
                        require(
                            0 < len(req["ask"]) <= MAX_FIELD
                            and all(int(meter.station[i]) in observed for i in req["ask"])
                        )
                    elif req["site"] < 0:
                        require(all((s if type(s) is int else s[0]) in observed for s in req["ask"]))
        elif variant == "physical":
            require(q.score["status"] in ("partial", "uncertain") and not q.score["exact"])
        if mon:
            require(q.locked["stability"]["detected"] == (variant == "change"))
        require(
            q.engine.worker.proof["appContainer"]
            and q.engine.worker.proof["profileRemoved"]
            and not LIVE
        )
        require(q.roomdata["pinPolicy"] == "network-v1")
        require(q.roomdata["modelPolicy"] == VERSION)
        route = q.locked.get("selection")
        require(route and route == q.decisions[-1]["result"]["selection"])
        if mon:
            require(q.decisions[0]["result"]["pending"]["site"] == -5)
            require(q.engine.worker.report["steps"] + 1 == q.locked["actions"])
            require(q.engine.worker.report["seconds"] + 10 == q.locked["seconds"])
            require("stability" not in q.engine.worker.report)
        if route:
            if hw == "adaptive":
                require(
                    route["generation"] == 6 and route["extraTime"] == 0 and route["extraCost"] == 0
                )
                require(q.locked["actions"] <= 204 and route["confirmed"] == len(q.locked["sites"]))
            require(
                0 <= route["extra"] <= MOBILE_LIMIT
                and sum(route["experts"].values()) == route["groups"]
            )
            require(all(c["result"]["selection"]["links"] == len(links) for c in q.decisions))
            if 0 < pct < 100:
                require(route["graphUsed"] and route["telemetry"] and route["noise"] > 0)
        require(q.locked["isolation"]["capabilities"] == 0 and q.locked["isolation"]["jobLimit"] == 1)
        require(
            all(
                q.locked["isolation"][k]
                for k in ("outsideDenied", "networkDenied", "writeDenied", "profileRemoved")
            )
        )
        record = dict(
            pacingTested=[1, 2, 5, 10, 0],
            advice=receipt.get("advice"),
            selection=route,
            instrument=q.engine.worker.instrument,
            repeated=mon,
            policy=VERSION,
            pinPolicy=q.roomdata["pinPolicy"],
            noise=noise,
            coverage=pct,
            limitations=why,
            offlineMisses=q.score.get("offlineMisses"),
            matched=q.score["matched"],
            forecast=receipt["status"],
            preReveal=q.forecast["header"]["n"] < q.events[-2]["header"]["n"],
            mode=mode,
            variant=variant,
            status=q.locked["status"],
            exact=q.score["exact"],
            visits=q.locked["visits"],
            readings=q.locked["readings"],
            observations=len(q.observations),
            stations=q.locked.get("available"),
            network=q.locked.get("meters"),
            proof=q.locked["isolation"],
            severityMAE=q.score["severityMAE"],
            hits=q.score["hits"],
            n=q.score["truth"],
            miss=q.score["missed"],
            false=q.score["false"],
            stability=q.locked["stability"],
            matchSource=q.score["sourceScore"]["exact"] if variant == "swap" else None,
            audit=q.score["measurements"],
            seconds=round(time.monotonic() - start, 2),
        )
        from blind_export import artifact

        pdf = artifact(q.run, "pdf").read_bytes()
        require(pdf.startswith(b"%PDF") and pdf.rstrip().endswith(b"%%EOF"))
        record["pdfBytes"] = len(pdf)
        if save:
            record["testRun"] = q.run
        if replay:
            from blind_verify import verify_run

            record["replay"] = verify_run(q.path, True)["reproduced"]
        print(
            mode,
            variant,
            record["status"],
            record["hits"],
            "/",
            record["n"],
            record["seconds"],
            flush=True,
        )
        return record
    finally:
        q.abort("closed")
        game.ROOMS.pop(q.run, None)
        other.close()
        s.close()
        require(not LIVE)


if __name__ == "__main__":
    opt = argparse.ArgumentParser()
    opt.add_argument("--mode", choices=["supply", "drain"])
    opt.add_argument("--case", choices=CASES)
    opt.add_argument("--replay", action="store_true")
    opt.add_argument("--reference", action="store_true")
    args = opt.parse_args()
    before = provenance()
    trials = [
        automatic(m, c, not args.reference, args.replay)
        for m in ([args.mode] if args.mode else ["supply", "drain"])
        for c in ([args.case] if args.case else CASES)
    ]
    if args.reference:
        require(len(trials) == 2 * len(CASES) and len(trials) >= 24 and args.replay)
    require(provenance() == before and not LIVE)
    p = ROOT / "reports/autonomy" if args.reference else WORK
    p.mkdir(exist_ok=True, parents=True)
    (p / "challenge.json").write_text(
        json.dumps(dict(cases=trials, **before), indent=2) + "\n", encoding="utf8"
    )
