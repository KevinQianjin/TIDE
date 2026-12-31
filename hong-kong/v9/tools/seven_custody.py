"""Controlled non-interference check on local test fixtures only.

Each trial has a new judge, independent signed commitment and a fresh
Windows worker. The first two deliberately receive identical measurements.
The inconsistent trial must fail the opening. No judge data are packaged.
"""

import argparse
import json
import sys
import time
from common import ROOT, WORK
from receipts import Signer, require, statement, digest
import chamber
import lowbox
import blind_room as game
from challenge_sensor import JudgeDevice
from six_instrument import read_six

sys.path.insert(0, str(ROOT / "tools"))
from selection_bench import make_world

FILES = [
    "tools/seven_custody.py",
    "app/blind_room.py",
    "app/blind_engine.py",
    "app/chamber.py",
    "app/lowbox.py",
    "app/seven_worker.py",
    "app/blind_judge.py",
    "app/six_instrument.py",
    "app/outlook_packet.py",
]


def settings(mode, group):
    wet = group == "A"
    world = make_world(mode, 64517932 if wet else 8621911, 7 if wet else 2)
    if mode == "supply":
        world.update(weather=88 if wet else 112)
    else:
        world.update(
            weather=175 if wet else 35, cells=[[1141632122, 223106241, 5500, 122]] if wet else []
        )
    return dict(
        exp="normal",
        mode=mode,
        salt=digest("v7-differential-" + mode + "-" + group),
        a=world,
        b=None,
        v=1,
        available=37 if wet else 100,
        noisePct=150 if wet else 200,
    )


def trial(mode, declared, source):
    # Only hash and monitoring flag appear in "seal". The full envelope
    # remains private to this driver until after a forecast receipt.
    game.RECORDS = WORK / "custody-test"
    invite = game.create(mode, "adaptive")
    q = game.current(invite["state"]["common"]["room"])
    signer = Signer()

    def submit(kind, body):
        head = q.chain
        signature = signer.sign(statement(q.run, kind, head, game.request_hash(body)))
        return q.judge_action(
            kind, head, signature, body, invite["invite"] if kind == "join" else None
        )

    try:
        private = dict(settings(mode, declared), room=q.run)
        src = settings(mode, source)
        dev = JudgeDevice(mode, src["a"], src["salt"], "adaptive", src["available"], src["noisePct"])
        submit("join", dict(public=signer.public, inviteHash=digest(invite["invite"])))
        submit("seal", dict(monitor=False, seal=game.request_hash(private)))
        q.operator("start", q.op)
        start = game.request_hash(q.engine.worker.report)
        require(not q.observations and not q.opening)
        while q.state == "running":
            req = q.snapshot(judge=True)["request"]
            require(set(req) == {"site", "ask"})
            packet = read_six(dev, req, len(q.observations))
            require(packet and all(type(x) is int for x in packet))
            submit("measure", packet)
            require(not q.opening and not q.score)
        require(q.state == "locked" and not lowbox.LIVE and not lowbox.OWNED)
        p = q.engine.locked["isolation"]
        require(
            all(
                p[k]
                for k in (
                    "outsideDenied",
                    "writeDenied",
                    "networkDenied",
                    "appContainer",
                    "profileRemoved",
                )
            )
        )
        require(p["capabilities"] == 0 and p["jobLimit"] == 1 and q.engine.worker.exit == 0)
        submit("ack", dict(prediction=game.request_hash(q.locked)))
        limit = time.monotonic() + 280
        while not q.forecast and time.monotonic() < limit:
            time.sleep(0.1)
        require(q.forecast and not q.opening and not (q.path / "GroundTruth.json").exists())
        view = dict(q.forecast["body"])
        require(view.pop("prediction") == game.request_hash(q.locked) and view["status"] == "ready")
        snapshot = dict(
            firstRequest=start,
            packets=game.request_hash(q.observations),
            decisions=game.request_hash(q.decisions),
            lock=game.request_hash(q.engine.locked),
            forecast=game.request_hash(view),
        )
        # The deliberately inconsistent envelope differs in station count.
        # It cannot earn an exact grade or a receipt for a matching stream.
        inconsistent = declared != source
        try:
            submit("reveal", dict(first=private, second=None))
        except ValueError as exc:
            require(inconsistent and str(exc) == "Wrong measurement count")
            require(not q.opening and not q.score and q.state == "received")
        else:
            require(not inconsistent and q.score["verified"] and q.state == "revealed")
        result = dict(
            source=source,
            declared=declared,
            seal=q.commit,
            requestCount=len(q.observations),
            trace=snapshot,
            readings=q.engine.locked["readings"],
            proof=p,
            verified=bool(q.score and q.score["verified"]),
            mismatchRejected=inconsistent,
        )
        print(
            mode,
            declared,
            source,
            result["requestCount"],
            "identical-stream control rejected" if inconsistent else "verified",
            flush=True,
        )
        return result
    finally:
        q.abort("closed")
        game.ROOMS.pop(q.run, None)
        signer.close()
        require(not lowbox.LIVE and not lowbox.OWNED)


def check(rows):
    require(len(rows) == 3)
    a, b, c = rows
    require(
        [(r["declared"], r["source"], r["verified"], r["mismatchRejected"]) for r in rows]
        == [("A", "A", True, False), ("B", "A", False, True), ("B", "B", True, False)]
    )
    require(len({r["seal"] for r in rows}) == 3)
    require(
        a["trace"] == b["trace"]
        and a["requestCount"] == b["requestCount"]
        and a["readings"] == b["readings"]
    )
    require(a["trace"]["firstRequest"] == c["trace"]["firstRequest"])
    for name in ("packets", "decisions", "lock", "forecast"):
        require(a["trace"][name] != c["trace"][name])
    require(all(r["proof"]["code"] == chamber.fingerprint(selection="seven") for r in rows))


def run(modes, write):
    lowbox.enable_cleanup()
    chamber.INSTANCE = "qa-differential"
    traces = {}
    excluded = {
        "app/blind_room.py",
        "app/blind_judge.py",
        "app/six_instrument.py",
        "app/challenge_sensor.py",
        "app/blind_verify.py",
        "app/judge_bridge.py",
        "app/aftercare.py",
        "app/six_review.py",
        "app/outlook_packet.py",
    }
    files = set(chamber.manifest(selection="seven"))
    require(
        not files & excluded
        and not any(f.startswith(("tools/", "reports/", "records/", "web/", "ui/")) for f in files)
    )
    for mode in modes:
        rows = [trial(mode, a, b) for a, b in (("A", "A"), ("B", "A"), ("B", "B"))]
        check(rows)
        traces[mode] = rows
    if write:
        require(len(modes) == 2)
        final = dict(
            evidence=traces,
            files=len(files),
            excluded=sorted(excluded),
            sources={f: digest((ROOT / f).read_bytes()) for f in FILES},
        )
        (ROOT / "reports/v7/custody.json").write_text(
            json.dumps(final, indent=2) + "\n", encoding="utf8"
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("supply", "drain"))
    parser.add_argument("--write", action="store_true")
    opt = parser.parse_args()
    run([opt.mode] if opt.mode else ["supply", "drain"], opt.write)
