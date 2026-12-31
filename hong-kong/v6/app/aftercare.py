"""Measured forecast and post-reveal intervention sandbox. It cannot change the signed diagnosis or grade.

A forecast consumes only the signed decision trail and the measured environment.
The opened world enters a separate replay for the chosen intervention and re-check.
No arbitrary simulation input, sensor settings or forecast can be submitted here.
"""

from __future__ import annotations

import gzip
import threading
import traceback
from receipts import canonical, digest, hexd, require, statement, verify
from blind_export import folder_for, safe, RECORDS
from blind_verify import verify_run

PREFIX = "/blind/after/"
FIELDS = {
    "open": set(),
    "progress": set(),
    "alive": set(),
    "predict": set(),
    "frame": {"plan", "t"},
    "limits": set(),
    "wave": set(),
    "execute": {"plan"},
    "review": {"step"},
    "follow": set(),
    "close": set(),
}
ADMISSION = threading.BoundedSemaphore(2)


class LockedDiagnosis:
    """An immutable completed diagnosis. Reopening never runs a different search."""

    def __init__(self, report):
        self.report = report

    def step(self):
        raise ValueError("This prediction is locked")

    def close(self):
        pass


def audit(room):
    folder = folder_for(room)
    for name in RECORDS:
        safe(folder, name)
    bundle = {}
    check = verify_run(folder, replay=False, verified_inputs=bundle)
    require(check["room"] == room and check["verification"])
    return bundle


def reopen(room, live):
    """Each viewer leases a copy of the same read-only preview. No plant yet."""
    from copy import copy
    from metropolis import Case, SOLVES

    packet = None
    if live is not None:
        with live.guard:
            require(
                live.state in ("received", "revealed")
                and live.forecast
                and live.forecast["body"]["status"] == "ready"
            )
            require(live.state == "received" or live.score["verified"])
            mode, hardware = live.mode, live.hardware
            plan = live.preview
            packet = live.forecast["body"]
            require(plan is not None or live.state == "revealed")
    else:
        plan = None
    if plan is None:
        from outlook_packet import solve

        bundle = audit(room)
        packet = bundle["forecast"]
        meta = bundle["meta"]
        mode, hardware = meta["mode"], meta["hardware"]
        with SOLVES:
            plan, body = solve(
                mode,
                hardware,
                bundle["observations"],
                bundle["decisions"],
                bundle["prediction"]["sites"],
            )
        if packet is not None:
            require(
                dict(body, prediction=digest(canonical(bundle["prediction"]))) == packet,
                "Replayed forecast differs from the signed pre-reveal forecast",
            )
    result = Case(
        dict(mode=mode, profile=hardware), locked=(None, LockedDiagnosis(plan.report), None, room)
    )
    result.plan = copy(plan)
    result.plan.results = dict(plan.results)
    result.packet = packet
    return result


def authorize_work(case):
    """Only a verified opening permits replay against the hidden world."""
    if case.plant is not None:
        return
    import blind_room as game
    from challenge_sensor import plant_from

    with game.GATE:
        r = game.ROOMS.get(case.origin)
        if r:
            require(r.state == "revealed" and r.score and r.score["verified"], "Reveal first")
    with case.lock:
        if case.plant is not None:
            return
        bundle = audit(case.origin)
        require(case.packet == bundle["forecast"], "Forecast changed")
        opened = bundle["truth"]
        first, later = opened["first"], opened["second"]
        source = later["world"] if later else first["b"] or first["a"]
        case.noise_pct = first.get("noisePct", 100)
        case.availability = first.get("available", 100)
        case.layout_seed = (later or first)["salt"]
        case.plant = plant_from(case.mode, source)


def command(verb, data, judge):
    import blind_room as game
    from metropolis import register, CASES, GUARD

    require(verb in FIELDS)
    room = hexd(data["room"], 32)
    if verb == "open":
        require(set(data) == ({"room", "signature"} if judge else {"room"}))
        with game.GATE:
            active = game.ROOMS.get(room)
            if judge or active is not None:
                require(
                    active is not None and active.state in ("received", "revealed") and active.forecast,
                    "No signed forecast",
                )
            if judge:
                verify(
                    active.judge,
                    statement(
                        room, "outlook", active.forecast["head"], digest(canonical({"room": room}))
                    ),
                    data["signature"],
                )
        with ADMISSION:
            return register(lambda: reopen(room, active))
    require(set(data) == FIELDS[verb] | {"token", "room", "round"} and type(data["round"]) is int)
    token = data["token"]
    require(type(token) is str and len(token) == 27)
    with GUARD:
        item = CASES.get(token)
        require(item is not None and item.origin == room, "Session expired")
        if verb == "close":
            CASES.pop(token, None)
    if verb == "close":
        item.close()
        return dict(closed=True)
    if verb == "execute":
        authorize_work(item)
    if verb == "predict" and data["round"] == 1 and item.packet is not None:
        blob = canonical(item.handle(verb, data))
        require(digest(blob) == item.packet["summary"])
        return dict(snapshot=blob)
    if item.plant is None:
        require(verb not in ("review", "follow") and data.get("plan") != "verified")
    return item.handle(verb, data)


def serve(h, judge=False):
    from blind_web import read_json

    try:
        body = read_json(h, 1024)
        result = command(h.path[len(PREFIX) :], body, judge)
        if isinstance(result, bytes):
            return h.emit(
                gzip.compress(result, compresslevel=1, mtime=0), "application/octet-stream", gzip=True
            )
        return h.reply(result)
    except ValueError, TypeError, KeyError, IndexError, OverflowError, RecursionError, FileNotFoundError:
        return h.reply(dict(error="No verified, measured run or stale session"), 409)
    except ConnectionError, TimeoutError:
        return
    except Exception:
        traceback.print_exc()
        return h.reply(dict(error="Could not complete forecast"), 500)
