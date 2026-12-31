"""Check reuse against a direct territory-wide route and surface run for every action."""

import argparse
import json
import sys
import time
import numpy as np
from common import ROOT
from city_map import arrays, match, east
from city_plant import District
from city_rain import Basin, surface, simulate
from city_plans import options, WAIT, perform

sys.path.insert(0, str(ROOT / "tools"))
from city_evidence import pins


def scenario(count, rate):
    d = arrays("drain")
    if count == 3:
        levels = np.zeros(len(d["a"]))
        levels[[97978, 58578, 91385]] = [93, 78, 85]
        rain = np.full(len(levels), float(rate))
        return levels, d["mid"], rain, rain
    sites = []
    for j, p in enumerate(pins()[:count]):
        host = match("drain", east(p), [s["i"] for s in sites])[0]
        sites.append(dict(i=host, point=p, level=100 if count == 96 else (5 + 29 * j) % 100 + 1))
    clouds = (
        [] if count != 18 else [dict(point=s["point"], intensity=202, radius=1600) for s in sites[::6]]
    )
    return District.create(
        dict(
            mode="drain", sites=sites, load=100, weather=dict(kind="manual", intensity=rate, cells=clouds)
        )
    ).result()


def ordered(matrix):
    return matrix[matrix[:, 0].argsort()]


def validate(count, rate):
    world = scenario(count, rate)
    mask = world[0]
    report = dict(points=np.flatnonzero(mask).tolist(), status="located")
    assert len(report["points"]) == count
    start = time.perf_counter()
    with Basin(world) as basin:
        base = basin.run(perform(WAIT, mask))
        ticks = []
        baseline = time.perf_counter() - start
        rows = []
        for spec in options("drain", report, mask, base):
            act = perform(spec, mask)
            t = time.perf_counter()
            alt = basin.run(act, progress=lambda *q: ticks.append(q))
            incremental = time.perf_counter() - t
            t = time.perf_counter()
            local = basin.existing[1]
            raw = simulate(basin.net, mask, act)
            assert np.array_equal(local[0], raw[0]), "Inlet spill"
            assert np.array_equal(local[1], raw[1]), "Pipe channels"
            ledger = float(np.max(np.abs(local[2] - raw[2]) / np.maximum(1, np.abs(raw[2]))))
            assert ledger < 1e-7
            full = surface(basin.net, act, *raw)
            direct = time.perf_counter() - t
            assert len(alt["frames"]) == len(full["frames"]) == 31
            assert np.array_equal(alt["arrays"], full["arrays"]), "Raw frame channels"
            for u, v in zip(alt["surface"], full["surface"], strict=True):
                assert np.array_equal(ordered(u), ordered(v)), "Cell index/depth"
            differences = {}
            for a, b in zip(alt["frames"], full["frames"], strict=True):
                for field in a:
                    if a[field] != b[field]:
                        differences[field] = max(differences.get(field, 0), abs(a[field] - b[field]))
            # Rounded aggregate volume sums can differ by one display unit.
            for name, diff in differences.items():
                assert (
                    name
                    in (
                        "volume",
                        "infiltration",
                        "incoming",
                        "outlet",
                        "stored",
                        "held",
                        "boundary",
                        "pumped",
                    )
                    and diff <= 0.001001
                ), differences
            rows.append(
                dict(
                    action=act["id"],
                    incremental=round(incremental, 4),
                    direct=round(direct, 4),
                    ledgerRelative=ledger,
                    equalSpills=True,
                    equalStates=True,
                    equalGround=True,
                    frameDifferences=differences,
                )
            )
            print(count, rate, rows[-1], flush=True)
            del alt, full, raw, local
        assert ticks and len(rows) == 3
        return dict(
            count=count,
            rain=rate,
            laterals=len(basin.net["extra"]),
            baseline=round(baseline, 4),
            rows=rows,
            frames=31,
            changedComponents=len(basin.routing.components),
            surfaceReuses=len(basin.replay.log),
            fallback=basin.replay.reason,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", action="store_true")
    opt = parser.parse_args()
    rows = [validate(n, rate) for n, rate in [(3, 90), (18, 65), (4, 0), (96, 220)]]
    folder = ROOT / ("reports/city" if opt.reference else ".run")
    (folder / "replay.json").write_text(json.dumps(rows, indent=2, allow_nan=False), encoding="utf8")
