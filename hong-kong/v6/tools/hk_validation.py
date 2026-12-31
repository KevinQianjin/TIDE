"""Portable full-search checks of map matching and four-neighbour rain interpolation."""

import json
import argparse
from pathlib import Path
import numpy as np
import weather
from city_map import (
    PARAMS,
    MODES,
    pin,
    match,
    geometry,
    segment_distance,
    inside,
    east,
    degrees,
    catalogue,
    arrays,
)

ROOT = Path(__file__).resolve().parents[1]


def main(reference):
    rng = np.random.default_rng(2795026631)
    places = json.loads((ROOT / "web/focus.json").read_bytes())
    sources = json.loads((ROOT / "web/reservoirs.json").read_bytes())
    assert len(places) == 18 and len(sources) == 179
    info = []
    for p, d in zip(places, PARAMS["districts"], strict=True):
        assert p[-1] == d["code"] and p[2:4] == d["name"]
        point = pin(p[:2])
        ring = np.asarray(d["ring"])
        x, y = point
        xa, ya = ring[:-1].T
        xb, yb = ring[1:].T
        side = (ya > y) != (yb > y)
        assert (
            np.count_nonzero(xa[side] + (xb - xa)[side] * (y - ya[side]) / (yb - ya)[side] > x) % 2 == 1
        ), d["name"]
        info.append(dict(name=p[2:4], code=p[-1], point=p[:2]))
    print("18 administrative searches fall within their own polygons", flush=True)
    extra = []
    while len(extra) < 66:
        a = east(rng.uniform([113.8, 22.16], [114.49, 22.56]))
        if inside(a):
            extra.append(a)
    checks = {}
    for mode in MODES:
        u, v, ix, _ = geometry(mode)
        ids = []
        net = catalogue(mode)
        pairs = []
        for j, pt in enumerate([pin(t[:2]) for t in places] + extra):
            # Project against every primitive segment. Repeat after excluding the winner.
            distances, f = segment_distance(pt, u, v)
            best = None
            for count in range(2):
                blocked = () if count == 0 else (best,)
                i, gap, meter = match(mode, pt, blocked)
                k = distances.argmin()
                best = int(ix[k])
                assert best == i and abs(gap - np.sqrt(distances[k])) < 1e-5
                assert np.max(np.abs(meter - (u[k] + (v[k] - u[k]) * f[k]))) < 1e-5
                if count == 0 and j < 18:
                    ids.append(i)
                    info[j][mode] = dict(
                        id=net["links"][i]["id"],
                        metres=round(gap, 2),
                        count=net["summary"]["districts"][j]["links"],
                    )
                pairs.append(gap)
                distances[ix == best] = np.inf
        assert len(set(ids)) == 18
        checks[mode] = dict(fullScans=len(pairs), duplicates=0)
        print(mode, len(pairs), "exact segment checks", flush=True)
    water = arrays("supply")
    assert len(set(t["i"] for t in sources)) == len(sources)
    assert set(water["feed"]) == {p["node"] for p in sources}
    for p in sources:
        pin(p["point"])
        link = catalogue("supply")["links"][p["i"]]
        assert link["k"] == "reservoir" and p["node"] in (link["a"], link["b"])
    coords = rng.uniform([113.82, 22.16], [114.48, 22.56], size=(2048, 2))
    error = float(np.linalg.norm(east(coords) - east(degrees(east(coords))), axis=1).max())
    assert error < 0.02
    rain = {}
    for k, data in weather.INDEX.items():
        approx = weather.colocated(coords, data)
        x, y, val = np.asarray(data["samples"]).T
        exact = []
        for lon, lat in coords:
            d = ((x - lon) * 102915) ** 2 + ((y - lat) * 110735) ** 2
            idx = np.argsort(d)[:4]
            exact.append(np.average(val[idx], weights=1 / np.maximum(d[idx], 1.0)))
        v = np.clip(np.array(exact) * (1 if data.get("observed") else 2), 0, 220)
        diff = float(np.max(np.abs(v - approx)))
        assert diff < 1e-8, (k, diff)
        rain[k] = dict(samples=len(x), checks=len(coords), maxDiff=diff)
    print("rain interpolation", sum(e["checks"] for e in rain.values()), "compared")
    out = ROOT / ("reports/city" if reference else ".run")
    (out / "coverage.json").write_text(
        json.dumps(
            dict(
                areas=info,
                checks=checks,
                rain=rain,
                serviceReservoirs=len(sources),
                roundtripMetres=error,
            ),
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", action="store_true")
    main(ap.parse_args().reference)
