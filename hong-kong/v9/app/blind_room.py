"""Single-display room. A signed judge action advances exactly one request.
The server owns no private apparatus or hidden states before the opening.
"""

import atexit
import base64
import contextlib
import secrets
import threading
import time
from common import ROOT
from receipts import Signer, statement, verify, canonical, digest, require, hexd
from chamber import fingerprint
from city_map import arrays, CITY
from blind_engine import Broker

ZERO = "0" * 64
RECORDS = ROOT / "records"
JUDGE_VERBS = ("join", "seal", "epoch", "measure", "ack", "reveal")
TERMINAL = ("revealed", "closed", "failed")
GATE = threading.RLock()
ROOMS = {}
IDLE = 20 * 60
PORTAL = None


def ms():
    return int(time.time() * 1000)


def write(path, data):
    part = path.with_suffix(path.suffix + ".part")
    part.write_bytes((canonical(data) + "\n").encode("ascii"))
    part.replace(path)


def location(run):
    p = RECORDS / hexd(run, 32)
    if (
        RECORDS.is_symlink()
        or (RECORDS.exists() and RECORDS.is_junction())
        or not p.resolve().is_relative_to(ROOT)
        or p.is_symlink()
        or p.is_junction()
    ):
        raise ValueError("Invalid room")
    return p


def request_hash(v):
    return digest(canonical(v))


def station_replies(first, stations):
    """Mirror accepted survey responses to the judge without retransmitting the trace."""
    if first["site"] != -1 or (first["valid"] and "observedStations" not in first):
        return None
    bits = bytearray((stations + 7) // 8)
    if first["valid"]:
        for site in first["observedStations"]:
            bits[site // 8] |= 1 << (site % 8)
    return base64.b64encode(bits).decode("ascii")


def in_progress():
    return next((q for q in ROOMS.values() if q.state not in TERMINAL), None)


def current(room):
    with GATE:
        q = ROOMS.get(hexd(room, 32))
        if q is None:
            raise ValueError("Room expired")
        return q


def monitor():
    with GATE:
        for q in list(ROOMS.values()):
            if time.monotonic() - q.live > IDLE and q.state not in TERMINAL:
                with q.guard:
                    q.abort("expired")
            if q.state in TERMINAL and time.monotonic() - q.live > 2 * IDLE:
                ROOMS.pop(q.run, None)


def shutdown():
    for q in list(ROOMS.values()):
        with contextlib.suppress(Exception), q.guard:
            q.abort("closed")


atexit.register(shutdown)


class Room:
    def __init__(self, mode, hardware):
        require(mode in ("supply", "drain") and hardware in ("adaptive", "sparse"))
        self.mode = mode
        self.hardware = hardware
        self.profile = hardware
        self.run = secrets.token_hex(16)
        self.op = secrets.token_hex(24)
        self.invite = secrets.token_hex(24)
        self.signer = Signer()
        self.judge = None
        self.chain = ZERO
        self.events = []
        self.observations = []
        self.decisions = []
        self.station_replies = None
        self.engine = None
        self.locked = None
        self.commit = None
        self.second = None
        self.epoch_head = None
        self.score = None
        self.opening = None
        self.ack = self.forecast = self.preview = self.computing = None
        self.guard = threading.RLock()
        self.live = time.monotonic()
        self.start = None
        self.path = location(self.run)
        self.path.mkdir(parents=True, exist_ok=False)
        self.state = "waiting"
        self.paused = False
        self.pace = 1
        self.roomdata = dict(
            version=2,
            pinPolicy="network-v1",
            noiseChoices=[100, 150, 200],
            coveragePolicy="observed-links-v1",
            reasonPolicy="observations-v1",
            room=self.run,
            server=self.signer.public,
            mode=mode,
            hardware=hardware,
            observer=fingerprint(selection="seven"),
            modelPolicy="masked-joint-7",
            links=len(arrays(mode)["a"]),
            network=digest((CITY / (mode + ".json.gz")).read_bytes()),
            created=ms(),
        )
        write(self.path / "PublicNetwork.json", self.roomdata)
        self.record("create", self.roomdata)

    def record(self, verb, body, signature=None, decision=None):
        stamp = max(ms(), self.events[-1]["header"]["time"] if self.events else 0)
        request = self.engine.request if self.engine and self.state == "running" else None
        header = dict(
            room=self.run,
            n=len(self.events),
            verb=verb,
            prev=self.chain,
            time=stamp,
            body=request_hash(body),
            judge=signature,
            decision=request_hash(decision),
            state=self.state,
            request=request_hash(request),
        )
        h = request_hash(header)
        sig = self.signer.sign(statement(self.run, "event", self.chain, h))
        event = dict(header=header, head=h, sig=sig, body=None if verb == "measure" else body)
        with (self.path / "Events.jsonl").open("ab") as f:
            f.write((canonical(event) + "\n").encode("ascii"))
        self.chain = h
        self.events.append(event)
        self.live = time.monotonic()
        return event

    def operator(self, verb, secret):
        require(isinstance(secret, str) and secrets.compare_digest(secret, self.op), "Display only")
        with self.guard:
            if verb == "start":
                require(self.state == "sealed", "Not ready to start")
                try:
                    self.engine = Broker(self.mode, self.profile, selection="seven")
                    self.state = "running"
                    self.start = ms()
                    self.record(
                        "start",
                        dict(proof=dict(self.engine.worker.proof), initial=self.engine.report),
                    )
                except BaseException:
                    self.abort("failed")
                    raise
            elif verb in ("pace-0", "pace-1", "pace-2", "pace-5", "pace-10"):
                require(self.state in ("sealed", "running"), "No active inspection")
                # Transport pacing is never sent to the observer or the meter.
                # Keep the same request, read order and signed transcript.
                self.pace = int(verb.split("-")[1])
            elif verb in ("pause", "resume"):
                require(self.state == "running" and self.paused != (verb == "pause"))
                self.paused = verb == "pause"
                # Pause is a local transport hold. It cannot change the pending
                # signed request or the measurement index on resumption.
            elif verb == "close":
                self.abort("closed")
            else:
                raise ValueError("Unknown display action")
            return self.snapshot()

    def abort(self, why):
        if self.state in TERMINAL:
            return
        if self.engine:
            self.engine.close()
        self.state = "failed" if why == "failed" else "closed"
        try:
            self.record("abort", dict(reason=why))
        finally:
            self.signer.close()
        self.invite = None

    def judge_action(self, verb, head, signature, body, invite=None):
        with self.guard:
            require(
                verb in JUDGE_VERBS and head == self.chain and self.state not in TERMINAL,
                "Out of sequence",
            )
            require(len(self.events) < 220)
            key = self.judge
            if verb == "join":
                require(
                    self.state == "waiting"
                    and type(body) is dict
                    and set(body) == {"public", "inviteHash"}
                )
                require(self.invite and secrets.compare_digest(hexd(invite, 48), self.invite))
                require(body["inviteHash"] == digest(self.invite))
                key = hexd(body["public"])
            require(key is not None, "Judge not paired")
            verify(key, statement(self.run, verb, head, request_hash(body)), signature)
            if verb == "join":
                self.judge = key
                self.invite = None
                self.state = "paired"
                self.record(verb, body, signature)
            elif verb == "seal":
                require(
                    self.state == "paired" and type(body) is dict and set(body) == {"seal", "monitor"}
                )
                require(
                    type(body["monitor"]) is bool
                    and (not body["monitor"] or self.hardware == "adaptive")
                )
                self.commit = hexd(body["seal"])
                self.profile = "monitor" if body["monitor"] else self.hardware
                self.state = "sealed"
                self.record(verb, body, signature)
                write(self.path / "Commitment.json", dict(first=self.commit, second=None))
            elif verb == "epoch":
                require(
                    self.state == "checkpoint" and self.profile == "monitor" and self.second is None
                )
                require(type(body) is dict and set(body) == {"seal"})
                require(hexd(body["seal"]) != self.commit)
                self.second = body["seal"]
                self.epoch_head = head
                self.state = "running"
                self.record(verb, body, signature)
                write(self.path / "Commitment.json", dict(first=self.commit, second=self.second))
            elif verb == "measure":
                require(self.state == "running" and not self.paused and self.engine is not None)
                self.measure(body, signature)
            elif verb == "ack":
                require(self.state == "locked" and type(body) is dict and set(body) == {"prediction"})
                require(body["prediction"] == request_hash(self.locked))
                self.state = "received"
                self.ack = self.record(verb, body, signature)
                # No judge secret has arrived. The planner gets only sealed decisions and numeric observations.
                self.computing = {"stage": "queue"}
                threading.Thread(target=self.predict, name="TIDE sealed outlook", daemon=True).start()
            elif verb == "reveal":
                require(
                    self.state == "received"
                    and self.forecast is not None
                    and self.chain == self.forecast["head"]
                    and not self.opening
                    and self.engine.worker.closed
                    and self.engine.worker.exit == 0
                    and self.engine.worker.proof["profileRemoved"]
                )
                from blind_judge import grade

                result = grade(
                    self.run,
                    self.mode,
                    self.profile,
                    body,
                    self.locked,
                    self.commit,
                    self.second,
                    self.epoch_head,
                    self.observations,
                    network_only=True,
                    coverage_detail=True,
                )
                self.opening = body
                self.score = result
                self.state = "revealed"
                self.record(verb, body, signature)
                write(self.path / "GroundTruth.json", body)
                self.record("grade", result)
                write(self.path / "Verification.json", result)
                self.signer.close()
                from blind_export import prepare

                prepare(self.run)
            return self.snapshot(judge=True)

    def predict(self):
        from outlook_packet import solve
        from metropolis import SOLVES

        plan = None

        def progress(plan=None, ordinal=0, total=0, stage="queue", minute=None):
            self.computing = dict(plan=plan, ordinal=ordinal, total=total, stage=stage, minute=minute)

        try:
            if self.locked["readings"]:
                with SOLVES:
                    plan, receipt = solve(
                        self.mode,
                        self.hardware,
                        self.observations,
                        self.decisions,
                        self.locked["sites"],
                        progress,
                    )
            else:
                receipt = {"status": "no-data"}
        except Exception:
            import traceback

            traceback.print_exc()
            plan = None
            receipt = {"status": "unavailable"}
        with self.guard:
            if self.state != "received" or self.forecast or self.opening:
                return
            try:
                if plan is not None:
                    write(self.path / "Forecast.json", plan.summary())
                self.forecast = self.record(
                    "forecast", dict(receipt, prediction=request_hash(self.locked))
                )
                self.preview = plan
                self.computing = None
            except Exception:
                self.abort("failed")
                raise

    def measure(self, values, sig):
        engine = self.engine
        req = engine.request
        # Validation errors cannot advance a request. Crashes close the room
        # without showing an answer or generating a replacement prediction.
        from blind_engine import check_packet

        check_packet(self.mode, self.profile, req, values, selection="seven")
        try:
            decision = engine.submit(values)
            observation = dict(index=len(self.observations), request=req, values=values)
            if engine.locked:
                self.state = "settling"
            elif engine.request["site"] == -5:
                self.state = "checkpoint"
            self.record("measure", values, sig, decision)
            self.observations.append(observation)
            self.decisions.append(decision)
            if len(self.decisions) == 1 and self.profile == "adaptive":
                self.station_replies = station_replies(decision, (self.roomdata["links"] + 1) // 2)
            for name, item in [("Observations", observation), ("Decisions", decision)]:
                with (self.path / (name + ".jsonl")).open("ab") as f:
                    f.write((canonical(item) + "\n").encode("ascii"))
            if engine.locked:
                from blind_limits import explain

                self.state = "locked"
                self.locked = dict(
                    engine.locked,
                    limitations=explain(self.mode, self.profile, engine.report, self.observations),
                    room=self.run,
                    chain=self.chain,
                    first=self.commit,
                    second=self.second,
                    mode=self.mode,
                    profile=self.profile,
                    judge=self.judge,
                )
                self.record("lock", self.locked)
                write(self.path / "Prediction.json", self.locked)
        except BaseException:
            self.abort("failed")
            raise

    def snapshot(self, judge=False, since=0):
        with self.guard:
            event = self.events[-1]
            view = dict(
                common=self.roomdata,
                state=self.state,
                head=self.chain,
                tip=event,
                judge=self.judge,
                profile=self.profile,
                seal=self.commit,
                second=self.second,
                start=self.start,
                paused=self.paused,
                pace=self.pace,
                count=len(self.observations),
                valueCount=self.engine.readings if self.engine else 0,
                request=self.engine.request
                if self.engine and self.state == "running" and judge
                else None,
                prediction=canonical(self.locked) if self.locked else None,
                verification=self.score,
                truth=self.opening,
                forecast=self.forecast,
                ack=self.ack,
                computing=self.computing,
                runtime=dict(self.engine.worker.proof) if self.engine else None,
            )
            if self.locked:
                view["lock"] = next(e for e in reversed(self.events) if e["header"]["verb"] == "lock")
            if judge and self.station_replies is not None:
                view["stationReplies"] = self.station_replies
            if not judge:
                view["initial"] = next(
                    (e["body"]["initial"] for e in self.events if e["header"]["verb"] == "start"),
                    None,
                )
                view["report"] = self.engine.report if self.engine else None
                view["cursor"] = len(self.decisions)
                view["trail"] = [
                    dict(q, at=e["header"]["time"], head=e["head"])
                    for q, e in zip(
                        self.decisions, [r for r in self.events if r["header"]["verb"] == "measure"]
                    )
                ][max(0, since) :]
            return view


def create(mode, hardware):
    with GATE:
        monitor()
        require(not in_progress(), "An existing challenge must be closed first")
        for older in ROOMS.values():
            if older.state in TERMINAL:
                older.preview = None  # Subsequent archive replays verify and regenerate it from its measured inputs.
        q = Room(mode, hardware)
        ROOMS[q.run] = q
        return dict(state=q.snapshot(), operator=q.op, invite=q.invite)
