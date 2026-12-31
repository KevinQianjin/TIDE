"""Measured-only hydraulic forecast. No room, private world, randomness key or grade.

The frozen decision and submitted numeric packets are the complete model input.
Hashing the summary and each binary frame lets both clients verify the same
result before and after the judge signs the opening.
"""

import struct
from receipts import canonical, digest, require


def measurements(mode, hardware, observations, decisions, sites):
    """No scenario, seal, salt, pin numbering, weather choice or grade is an input."""
    from station_feed import Standard
    from city_observer import forecast_packet

    require(observations and observations[0]["values"], "No observations")
    report = dict(decisions[-1]["result"])
    require(report["pending"] is None)
    # An interrupted first sweep has pair-level alerts only, with no scored host.
    report["evidence"] = [r for r in report["evidence"] if "i" in r and "positive" in r]
    confirmed = {q["i"] for q in sites}
    require(
        confirmed
        == {
            r["i"]
            for r in report["evidence"]
            if r["positive"] and r["visits"] and r.get("point") and r["i"] in report["points"]
        }
    )
    report.update(
        points=[p["i"] for p in sites],
        evidence=[dict(r, positive=r["i"] in confirmed) for r in report["evidence"]],
        profile=hardware,
        history=[d["result"]["last"] for d in decisions if d["valid"] and d["result"].get("last")],
    )
    if hardware == "sparse":
        from field_search import Search

        sensor = Search(mode)
        for packet in observations:
            if packet["values"]:
                sensor.accept(packet["values"])
        r = sensor.report()
        for name in (
            "env",
            "audits",
            "checked",
            "unvisited",
            "visitBudget",
            "adjoint",
            "protocol",
            "blend",
        ):
            if name in r:
                report[name] = r[name]
        return report
    # The monitor kept the first sweep unless its public change detector fired.
    use_second = bool((report.get("stability") or {}).get("detected"))
    survey = observations[int(use_second)]
    require(survey["request"]["site"] == (-5 if use_second else -1))
    sensor = Standard(mode)
    sensor.accept(survey["values"])
    report["env"] = sensor.env.round(2).tolist()
    if (report.get("selection") or {}).get("generation") in (6, 7):
        from six_probe import program

        # A clock is a public intervention chosen before observing its result.
        # Rebuild it from the transcript, never from private settings.
        report["dispersion"] = sensor.factor
        report["history"] = [
            dict(
                event["result"]["last"],
                clock=program(obs["request"]) if obs["request"]["site"] >= 0 else 0,
            )
            for obs, event in zip(observations, decisions, strict=True)
            if event["valid"] and event["result"].get("last")
        ]
    return forecast_packet(report, sensor.mid) if mode == "drain" else report


def encode(result, t):
    """Little-endian district frame. f32 channel blocks, then (cell, depth mm) u32 pairs."""
    if type(t) is not int or not 0 <= t <= 30:
        raise ValueError("Invalid minute")
    sample = result["arrays"][t]
    grid = result["surface"][t] if result["surface"] else None
    return b"".join(
        (
            struct.pack(
                "<4sIII", b"TID2", sample.shape[1], sample.shape[0], 0 if grid is None else len(grid)
            ),
            sample.astype("<f4", copy=False).tobytes(),
            grid.astype("<u4", copy=False).tobytes() if grid is not None else b"",
        )
    )


def measures(mode, summary):
    """Integer fields cross the signed JS/Python boundary without floating-point ambiguity."""
    row = summary["choices"][0]["metrics"]
    drain = mode == "drain"
    details = {}
    d = summary.get("decision")
    if d is not None:
        key = summary.get("recommended")
        choice = next((v for v in d["alternatives"] if v["id"] == key), None)
        if choice:
            details["advice"] = dict(
                method=key,
                minutes=choice["delay"],
                units=choice["cost"],
                work=choice["work"],
                compared=len(d["alternatives"]),
                monitor=d["monitor"],
                savedMilli=round(choice["marginal"] * 1000),
                deltaMilli=round(choice["impact"] * 1000),
                conditional=d["conditional"],
            )
    return dict(
        **details,
        kind="flood" if drain else "leak",
        volumeMilli=round(float(row["volume"]) * 1000),
        wet=int(row["wet"]) if drain else None,
        peakMilli=round(float(row["localPeak" if drain else "minimum"]) * 1000),
        primaryMilli=round(float(row["local" if drain else "loss"]) * 1000),
        provisional=bool(summary["provisional"]),
    )


def solve(mode, hardware, observations, decisions, sites, progress=None):
    from city_plans import Outlook

    state = measurements(mode, hardware, observations, decisions, sites)
    plan = Outlook(mode, state).solve(progress)
    frame_hashes = {
        key: [digest(encode(result, t)) for t in range(31)] for key, result in plan.results.items()
    }
    body = dict(
        status="ready",
        summary=digest(canonical(plan.summary())),
        frames=frame_hashes,
        **measures(mode, plan.summary()),
    )
    return plan, body
