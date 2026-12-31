"""Reproduce physical cross-boundary probes and independent off-network pin stress tests.
Writes under .run unless the developer explicitly asks for a reference refresh.
"""

import argparse
import json
import numpy as np
from city_map import arrays, catalogue, match, inside, east, MODES, MAX_SITES
from city_plant import District, Diagnosis
from city_rain import Basin
from city_water import Grid
from city_plans import Outlook
from common import ROOT


def index(mode, code):
    return next(i for i, link in enumerate(catalogue(mode)["links"]) if link["id"] == code)


def continuity(a="STP4000810", b="STP4000813"):
    i, j = index("drain", a), index("drain", b)
    d = arrays("drain")
    joint = d["b"][i]
    assert joint == d["a"][j]
    result = dict(upstream=a, downstream=b, junction=catalogue("drain")["nodes"][joint][2], rateMmh=190)
    result["districts"] = [
        catalogue("drain")["summary"]["districts"][catalogue("drain")["links"][x]["region"]]["code"]
        for x in (i, j)
    ]
    for label, severity in [("intact", 0), ("blocked", 100)]:
        rate = np.zeros(len(d["a"]))
        level = np.zeros_like(rate)
        rate[i] = result["rateMmh"]
        level[i] = severity
        with Basin((level, d["mid"], rate, rate)) as bas:
            probe = bas.run({}, render=False)
            result[label] = dict(
                downstreamLps=round(float(probe["arrays"][-1, 1, j]) * 1000, 6),
                spillM3=probe["frames"][-1]["volume"],
                balanceFraction=probe["metrics"]["error"],
            )
    assert result["intact"]["downstreamLps"] > 0 and result["blocked"]["downstreamLps"] == 0
    return result


def pressure():
    a, b = "W55602", "W40865"
    i, j = index("supply", a), index("supply", b)
    d = arrays("supply")
    result = dict(
        districts=[
            catalogue("supply")["summary"]["districts"][catalogue("supply")["links"][x]["region"]]["code"]
            for x in (i, j)
        ],
        source=a,
        target=b,
        distanceM=round(float(np.linalg.norm(d["mid"][i] - d["mid"][j])), 2),
        demand=100,
    )
    for label, severity in [("intact", 0), ("leak", 100)]:
        level = np.zeros(len(d["a"]))
        level[i] = severity
        with Grid((level, d["mid"], [100], None)) as net:
            frame, values, _, _ = net.solve(30, level)
            result[label] = dict(
                remotePressureM=round(float(values[j]), 6),
                lossLps=frame["loss"],
                balanceFraction=frame["error"],
            )
    delta = result["intact"]["remotePressureM"] - result["leak"]["remotePressureM"]
    assert delta > 0.001 and result["distanceM"] > 5000
    return dict(**result, dropM=round(delta, 6))


def pins():
    rng = np.random.default_rng(158690044)
    points = [v[:2] for v in json.loads((ROOT / "web" / "focus.json").read_bytes())]
    while len(points) < MAX_SITES:
        site = rng.uniform([113.817, 22.136], [114.504, 22.569]).round(7).tolist()
        if inside(east(site)):
            points.append(site)
    return points


def probe(mode, count, rate, load, severity=100):
    selected, distances = [], []
    for point in pins()[:count]:
        i, dist, _ = match(mode, east(point), [k["i"] for k in selected])
        selected.append(
            dict(i=i, point=point, level=(1 + len(selected) * 23 % 100 if count == 18 else severity))
        )
        distances.append(dist)
    plant = District.create(
        dict(mode=mode, sites=selected, weather=dict(kind="manual", intensity=rate), load=load)
    )
    seed = 360115 + count + rate + load
    plant.rng = np.random.default_rng(seed)
    job = Diagnosis(plant)
    try:
        while job.report["pending"]:
            job.step()
        report = job.report
    finally:
        job.close()
    expected = sorted(r["i"] for r in selected)
    exact = report["points"] == expected and report["status"] == ("located" if count else "clear")
    result = Outlook(mode, report).solve()
    frames = {}
    for item in result.choices:
        key = item["id"]
        a = result.results[key]["arrays"]
        assert len(item["frames"]) == len(a) == 31 and a.shape[-1] == plant.n
        assert np.isfinite(a).all() and item["metrics"]["error"] < 0.001
        frames[key] = item["metrics"]
    if result.recommended:
        check, remaining = result.replay(result.recommended, plant.result())
        frames["replayed"] = result.results["verified"]["metrics"]
        assert frames["replayed"]["error"] < 0.001
        residual = int(np.count_nonzero(remaining))
        # Repeat the independent observation after actuation, matching the interactive workflow.
        follow = District(
            mode,
            remaining,
            plant.env,
            plant.coords,
            plant.local if plant.drain else None,
            seed=seed + 61412,
        )
        proof = Diagnosis(follow)
        try:
            while proof.report["pending"]:
                proof.step()
            again = proof.report
            assert again["points"] == np.flatnonzero(remaining).tolist()
            assert again["status"] == ("located" if residual else "clear")
        finally:
            proof.close()
    else:
        residual = None
        again = None
    return dict(
        recheck=dict(status=again["status"], visits=again["visits"], points=len(again["points"]))
        if again
        else None,
        siteLevels=[q["level"] for q in selected],
        mode=mode,
        count=count,
        severity=severity if count and count != 18 else None,
        seed=seed,
        inputMmh=rate if mode == "drain" else None,
        loadPct=load if mode == "supply" else None,
        lateralsOver12m=sum(d > 12 for d in distances),
        maxDistanceM=round(max(distances, default=0), 2),
        exact=exact,
        status=report["status"],
        visits=report["visits"],
        sweeps=report["sweeps"],
        recommended=result.recommended,
        residualAfterFirstAction=residual,
        results=frames,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", action="store_true")
    args = parser.parse_args()
    output = dict(
        localizedRain=continuity(),
        former=continuity("SWD1018678", "SWD1018680"),
        remotePressure=pressure(),
        scenarios=[],
    )
    print(output, flush=True)
    for mode in MODES:
        for r in [(0, 0, 88), (4, 90, 100), (18, 90, 100), (MAX_SITES, 220, 112)]:
            q = probe(mode, *r)
            output["scenarios"].append(q)
            print(mode, r, q["status"], q["visits"], q["exact"], flush=True)
    output["maximumBalanceFraction"] = max(
        m["error"] for q in output["scenarios"] for m in q["results"].values()
    )
    folder = ROOT / ("reports/city" if args.reference else ".run")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "engineering.json").write_text(
        json.dumps(output, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
    print("Largest relative imbalance", output["maximumBalanceFraction"], flush=True)


if __name__ == "__main__":
    main()
