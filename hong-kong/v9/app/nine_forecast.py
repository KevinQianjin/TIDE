"""Use a locked drainage-only estimate for the central forecast.

The observation gate runs after the observer has exited. The original evidence
and signed proof never change. Advice cannot add a site to the forecast.
"""
from collections import Counter
import outlook_packet
from receipts import require

original = outlook_packet.measurements


def project(state, sites, paid, live):
    """Copy only the central values of previously certified mobile links."""
    review = (state.get("selection") or {}).get("hydraulicSearch")
    if not review or "v9" not in review["analysis"]:
        return state
    v = review["analysis"]["v9"]
    require(review["route"] == "M" and state["pending"] is None)
    require(v["version"] == 9 and v["additionalReadings"] == 0)
    require(v["scope"] == "locked-forecast-and-analysis")
    locked = {q["i"]: q for q in sites}
    require(all(type(i) is int and 0 <= i < len(live) for i in locked))
    positive = {q["i"]: q for q in state["evidence"] if q["positive"]}
    require(len(locked) == len(sites) and set(locked) == set(positive) == set(state["points"]))
    require(len(positive) == sum(bool(q["positive"]) for q in state["evidence"]))
    silent = {i for i in locked if not live[i]}
    require([r["link"] for r in v["severity"]] == sorted(silent))
    replace = {}
    for item in v["severity"]:
        i, estimate = item["link"], item["estimate"]
        q, proof = positive[i], locked[i]
        require(type(i) is int and type(estimate) is int and 1 <= estimate <= 100)
        require(q["mobile"] is True and q["verdict"] == "confirmed" and q["z"] >= 4.75)
        require(paid.get(i, 0) == q["visits"] == proof["visits"] > 0)
        require(q["point"] == proof["point"] and q["p"] == proof["p"] >= .999)
        require(item["measured"] == proof["level"] == q["mu"])
        require(q["lo"] == proof["lo"] <= estimate <= proof["hi"] == q["hi"])
        require(1 <= item["interval"][0] <= estimate <= item["interval"][1] <= 100)
        replace[i] = estimate
    if not replace:
        return state
    rows = [dict(q, mu=replace[q["i"]]) if q["i"] in replace else q for q in state["evidence"]]
    return dict(state, evidence=rows)


def measurements(mode, hardware, observations, decisions, sites):
    state = original(mode, hardware, observations, decisions, sites)
    if mode != "drain" or hardware != "adaptive":
        return state
    search = (state.get("selection") or {}).get("hydraulicSearch")
    if not search or "v9" not in search["analysis"] or not sites:
        return state
    from city_map import arrays
    from station_feed import split
    import numpy as np

    # The public monitor can replace the first survey. Use the same retained
    # responding set as the unmodified measurement reconstruction.
    second = bool((state.get("stability") or {}).get("detected"))
    survey = observations[int(second)]
    require(survey["request"]["site"] == (-5 if second else -1))
    raw = survey["values"]
    pairs = arrays("drain_survey")["pairs"]
    ids, _, _ = split("drain", len(pairs), raw)
    active = pairs[ids].ravel()
    live = np.zeros(len(arrays("drain")["a"]), dtype=bool)
    live[active[active >= 0]] = True
    paid = Counter(obs["request"]["site"] for obs, d in zip(observations, decisions, strict=True)
                   if d["valid"] and obs["values"] and obs["request"]["site"] >= 0)
    return project(state, sites, paid, live)


def install():
    require(outlook_packet.measurements in (original, measurements))
    outlook_packet.measurements = measurements
