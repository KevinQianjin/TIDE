"""Answer opening and independent grading. AI predictions are immutable input."""

from receipts import canonical, digest, require, hexd
from city_map import east, arrays
import math


def same_world(a, b):
    return (
        sorted(a["sites"]) == sorted(b["sites"])
        and a["weather"] == b["weather"]
        and a["cells"] == b["cells"]
        and a.get("bulletin") == b.get("bulletin")
    )


def check_routes(mode, world):
    """Only signed network geometry is authoritative. No private data is sent before opening.

    Pins have seven decimal places. 2 cm covers coordinate quantisation and the
    HK1980 round trip. It is not the interactive tap radius. Inspect the original
    polyline, including bends, independent of the browser's spatial index.
    """
    from city_map import catalogue, segment_distance

    if not world["sites"]:
        return
    links = catalogue(mode)["links"]
    for i, _, x, y in world["sites"]:
        require(type(i) is int and 0 <= i < len(links), "Unknown host")
        link = links[i]
        require(link["k"] not in ("tie", "reservoir"), "Model-only connector")
        path = east(link["g"])
        d2, _ = segment_distance(east([x / 1e7, y / 1e7]), path[:-1], path[1:])
        require(d2.size and d2.min() <= 0.02**2, "Fault must lie on its selected route")


def check_truth(room, mode, profile, truth, seal, second, epoch_head, stopped, *, network_only=True):
    from challenge_sensor import config

    require(type(truth) is dict and set(truth) == {"first", "second"})
    first = truth["first"]
    require(
        type(first) is dict
        and set(first) - {"available", "noisePct"} == {"room", "mode", "salt", "exp", "a", "b", "v"}
    )
    require(first["room"] == room and first["mode"] == mode and first["v"] == 1)
    require(digest(canonical(first)) == seal, "Opening differs from the first commitment")
    hexd(first["salt"])
    exp = first["exp"]
    if "noisePct" in first:
        from challenge_sensor import noise_factor

        require(profile == "adaptive" and exp == "normal" and first.get("available", 100) != 0)
        noise_factor(first["noisePct"])
    if "available" in first:
        n = first["available"]
        require(type(n) is int and 0 <= n <= 100)
        require(n == 100 or (profile == "adaptive" and exp == "normal"))
        require(n > 0 or stopped)
    require(exp in ("normal", "off", "swap", "change", "stable"))
    require((exp in ("change", "stable")) == (profile == "monitor"))
    require(exp != "off" or stopped, "Sensor-off experiment has readings")
    config(mode, first["a"])
    require((first["b"] is not None) == (exp == "swap"))
    if exp == "swap":
        config(mode, first["b"])
        require(sorted(first["a"]["sites"]) != sorted(first["b"]["sites"]), "Worlds must differ")
    later = truth["second"]
    require((later is not None) == (second is not None))
    if second:
        require(set(later) == {"room", "salt", "parent", "after", "world"})
        hexd(later["salt"])
        require(later["room"] == room and later["parent"] == seal and later["after"] == epoch_head)
        require(
            later["salt"] != first["salt"] and digest(canonical(later)) == second,
            "Second opening mismatch",
        )
        require(exp in ("change", "stable"))
        config(mode, later["world"])
        require(
            (not same_world(later["world"], first["a"])) == (exp == "change"),
            "Second world unchanged or unexpected",
        )
    else:
        require(profile != "monitor" or stopped)
    if network_only:
        for world in (first["a"], first["b"], later and later["world"]):
            if world is not None:
                check_routes(mode, world)
    return exp


def replay_inputs(mode, profile, truth, observations):
    """Regenerate the private apparatus only after the signed receipt and opening."""
    from challenge_sensor import JudgeDevice
    from six_instrument import read_six as read_device

    first = truth["first"]
    second = truth["second"]
    hardware = "adaptive" if profile == "monitor" else profile
    apparatus = None
    physics = None
    total = 0
    largest = 0
    different = 0
    for j, row in enumerate(observations):
        actual = row["values"]
        if not actual:
            require(j == len(observations) - 1)
            break
        if j == 0:
            apparatus = JudgeDevice(
                mode,
                first["b"] or first["a"],
                first["salt"],
                hardware,
                first.get("available", 100),
                first.get("noisePct", 100),
            )
        elif j == 1 and second:
            apparatus = JudgeDevice(mode, second["world"], second["salt"], hardware)
        expected = read_device(apparatus, row["request"], j)
        require(len(expected) == len(actual), "Wrong measurement count")
        if expected != actual:
            for a, b in zip(expected, actual):
                if a != b:
                    largest = max(largest, abs(a - b))
                    different += 1
        from blind_engine import reading_count

        total += reading_count(mode, row["request"]["site"], actual)
        if apparatus.driver is not None:
            physics = apparatus.driver.audit
    return dict(
        values=total,
        matching=total - different,
        different=different,
        maxIntegerDelta=largest,
        reproduced=not different,
        hydraulicQualified=None if physics is None else bool(physics["ok"]),
    )


def score(mode, prediction, world):
    true = {r[0]: r for r in world["sites"]}
    got = {r["i"]: r for r in prediction["sites"]}
    require(len(true) == len(world["sites"]) and len(got) == len(prediction["sites"]))
    n = len(arrays(mode)["a"])
    require(all(type(i) is int and 0 <= i < n for i in got))
    ids = sorted(set(true) | set(got))
    hits = len(set(true) & set(got))
    rows = []
    for i in ids:
        gold = true.get(i)
        estimated = got.get(i)
        pt = [gold[2] * 1e-7, gold[3] * 1e-7] if gold else None
        out = dict(
            i=i,
            truth=gold[1] if gold else None,
            expectedPoint=pt,
            predicted=estimated["level"] if estimated else None,
            point=estimated["point"] if estimated else None,
            status="hit" if gold and estimated else "miss" if gold else "false",
            distance=None,
            severityError=None,
        )
        if gold and estimated:
            out["distance"] = round(math.dist(east(pt), east(estimated["point"])), 3)
            out["severityError"] = round(abs(gold[1] - estimated["level"]), 4)
        rows.append(out)
    matched = set(true) == set(got)
    exact = (
        matched
        and prediction["status"] == ("located" if true else "clear")
        and prediction["readings"] > 0
    )

    def avg(k):
        return round(sum(r[k] for r in rows if r["status"] == "hit") / hits, 4) if hits else None

    return dict(
        rows=rows,
        truth=len(true),
        found=len(got),
        hits=hits,
        missed=len(true) - hits,
        false=len(got) - hits,
        precision=round(hits / len(got), 6) if got else None,
        recall=round(hits / len(true), 6) if true else None,
        severityMAE=avg("severityError"),
        distanceMAE=avg("distance"),
        matched=matched,
        exact=exact,
        status=prediction["status"],
    )


def annotate_coverage(mode, out, observations, prediction):
    """Explain missed links after opening, using actual first-sweep IDs."""
    import numpy as np
    from station_feed import split

    pairs = arrays(mode + "_survey")["pairs"]
    raw = observations[0]["values"]
    observed = np.zeros(len(arrays(mode)["a"]), dtype=bool)
    if raw:
        ids, _, _ = split(mode, len(pairs), raw)
        require(len(ids) == prediction["available"])
        branches = pairs[ids].ravel()
        observed[branches[branches >= 0]] = True
    require(len(observed) - int(observed.sum()) == prediction["unknown"])
    for row in out["rows"]:
        row["observed"] = bool(observed[row["i"]])
    out["offlineMisses"] = sum(1 for r in out["rows"] if r["status"] == "miss" and not r["observed"])


def grade(
    room,
    mode,
    profile,
    truth,
    prediction,
    seal,
    second,
    epoch_head,
    observations,
    *,
    network_only=True,
    coverage_detail=False,
):
    stopped = bool(observations and not observations[-1]["values"])
    exp = check_truth(
        room, mode, profile, truth, seal, second, epoch_head, stopped, network_only=network_only
    )
    if exp == "off":
        require(
            len(observations) == 1 and not observations[0]["values"],
            "Off must apply to every reading",
        )
    primary = truth["second"]["world"] if truth["second"] else truth["first"]["a"]
    out = score(mode, prediction, primary)
    out["experiment"] = exp
    if "available" in truth["first"]:
        out["available"] = truth["first"]["available"]
        require(out["available"] != 0 or (len(observations) == 1 and stopped))
        if out["available"] < 100:
            require(prediction["status"] in ("partial", "uncertain"))
    if "noisePct" in truth["first"]:
        out["noisePct"] = truth["first"]["noisePct"]
    out["stopped"] = stopped
    out["sourceScore"] = score(mode, prediction, truth["first"]["b"]) if exp == "swap" else None
    out["originalScore"] = score(mode, prediction, truth["first"]["a"]) if second else None
    out["measurements"] = replay_inputs(mode, profile, truth, observations)
    out["verified"] = out["measurements"]["reproduced"]
    if not out["verified"]:
        out["exact"] = False
    elif coverage_detail and out.get("available", 100) < 100:
        annotate_coverage(mode, out, observations, prediction)
    return out
