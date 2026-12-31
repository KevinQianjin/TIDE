"""Independent valid-coordinate tests. Use only the district API's placement rules.
This suite tests arbitrary pins and the actual observer process separately from the
larger reach-level Monte Carlo and from the hydraulic replay scenarios.
"""

from concurrent.futures import ThreadPoolExecutor
import json
import argparse
import numpy as np
from city_map import inside, east, degrees, match, RINGS, MODES, catalogue
from city_plant import District, Diagnosis
from common import ROOT


def coordinates(rng, pattern, n):
    anchors = east(np.array([p[:2] for p in json.loads((ROOT / "web" / "focus.json").read_bytes())]))
    rng.shuffle(anchors)
    region = RINGS[0][:-1]
    chosen = []
    for _ in range(n * 100):
        k = len(chosen)
        if pattern == "scattered":
            p = rng.uniform(region.min(axis=0), region.max(axis=0))
        elif pattern == "towns":
            p = anchors[k % len(anchors)] + rng.normal(0, 550, 2)
        elif pattern == "crowded":
            p = anchors[0] + rng.normal(0, 62, 2)
        else:
            # Deliberately include exact district boundary positions.
            p = region[rng.integers(len(region))]
        coord = degrees(p).round(7).tolist()
        if not inside(east(coord)) or any(np.linalg.norm(p - x) < 1 for x in chosen):
            continue
        chosen.append(p)
        if len(chosen) == n:
            return degrees(np.asarray(chosen)).round(7).tolist()
    raise RuntimeError("Failed to sample district pins")


def run(item):
    mode, pattern, count, seed = item
    rng = np.random.default_rng(seed)
    coords = coordinates(rng, pattern, count)
    sites = []
    distances = []
    for j, p in enumerate(coords):
        i, dist, _ = match(mode, east(p), [e["i"] for e in sites])
        severity = 1 if not j else (100 if j == 1 else int(rng.integers(1, 101)))
        sites.append(dict(i=i, level=severity, point=p))
        distances.append(dist)
    weather = dict(
        kind="manual",
        intensity=65,
        cells=[
            dict(point=p, intensity=215 - 5 * j, radius=2000)
            for j, p in enumerate(coords[: min(count, 32)])
        ],
    )
    c = District.create(dict(mode=mode, sites=sites, weather=weather, load=112))
    c.rng = np.random.default_rng(seed + 829101)
    inspect = Diagnosis(c)
    try:
        while inspect.report["pending"]:
            inspect.step()
        report = inspect.report
    finally:
        inspect.close()
    found = set(report["points"])
    expected = {v["i"] for v in sites}
    estimates = {v["i"]: east(v["point"]) for v in report["evidence"] if v.get("point") and v["positive"]}
    errors = [
        round(float(np.linalg.norm(estimates[i] - c.coords[i])), 4)
        for i in sorted(expected & estimates.keys())
    ]
    ids = catalogue(mode)["links"]
    exact = report["status"] == "located" and expected == found
    if exact:
        assert expected == set(estimates)
    row = dict(
        mode=mode,
        pattern=pattern,
        n=count,
        seed=seed,
        levelMin=1,
        levelMax=100,
        laterals=sum(d > 12 for d in distances),
        maxLateralM=round(max(distances), 2),
        status=report["status"],
        visits=report["visits"],
        sweeps=report["sweeps"],
        exact=exact,
        extra=[ids[i]["id"] for i in sorted(found - expected)],
        missed=[ids[i]["id"] for i in sorted(expected - found)],
        estimated=len(errors),
        errorMeters=errors,
    )
    print(mode, pattern, count, report["status"], report["visits"], exact, flush=True)
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", action="store_true")
    args = parser.parse_args()
    jobs = [
        (m, key, n, 73799011 + 1000 * j + n)
        for m in MODES
        for j, key in enumerate(("scattered", "towns", "crowded", "boundary"))
        for n in (4, 13, 18, 24, 48, 72, 95, 96)
    ]
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(run, jobs))
    summary = {}
    for m in MODES:
        cases = [q for q in rows if q["mode"] == m]
        errors = [v for q in cases for v in q["errorMeters"]]
        summary[m] = dict(
            cases=len(cases),
            exact=sum(q["exact"] for q in cases),
            numPins=sum(q["n"] for q in cases),
            estimated=len(errors),
            maxLateralM=max(q["maxLateralM"] for q in cases),
            p95ErrorM=round(float(np.percentile(errors, 95)), 3),
        )
    print(summary, flush=True)
    out = ROOT / ("reports/city" if args.reference else ".run") / "map-cases.json"
    out.write_text(json.dumps(dict(summary=summary, cases=rows), indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
