"""Paired blind forecasts from stored HKO bulletins and a 32-cell stress case.

The reference is another synthetic run with uncensored inputs to the same
hydraulic engine. No observed flooding or genuine instrument record is scored.
"""

from common import ROOT
from city_map import arrays, match, east
from city_plant import District, Diagnosis
from city_observer import Analyst
from city_plans import inferred
from city_rain import branches, simulate, surface, WARM, PERIOD
import argparse
import json
import numpy as np
import weather


def rollout(world):
    level, xy, env, local = world
    d = arrays("drain")
    net = branches(d, level, xy, env, local)
    spill, states, ledger, error = simulate(net, level, {})
    run = surface(net, {}, spill, states, ledger, error)
    # All original junctions plus all laterals, keyed by their authorising host.
    # A missed or extra service therefore creates a distinct unmatched column.
    flags = spill[WARM // PERIOD :] > 0
    n = len(d["node"])
    assert flags.shape == (180, n + len(net["extra"])) and len(run["surface"]) == 31
    assert np.isfinite(states).all() and run["metrics"]["error"] < 0.001
    return dict(
        data=dict(
            linkMeanMmh=round(float(np.mean(env)), 4),
            linkMaxMmh=round(float(np.max(env)), 4),
            spillM3=round(float(spill[WARM // PERIOD :].sum()), 5),
            wetEndM2=len(run["surface"][30]) * 25,
            imbalance=run["metrics"]["error"],
            laterals=len(net["extra"]),
        ),
        base=flags[:, :n].copy(),
        branch={int(i): flags[:, n + k].copy() for k, i in enumerate(net["extra"])},
        water=[v[:, 0].copy() for v in run["surface"][1:]],
    )


def score(tp, pred, ref):
    assert 0 <= tp <= min(pred, ref)
    denom = pred + ref
    return dict(
        tp=tp,
        fp=pred - tp,
        fn=ref - tp,
        f1=round(2 * tp / denom, 7) if denom else None,
        iou=round(tp / (denom - tp), 7) if denom else None,
    )


def events(p, r):
    tp = int(np.count_nonzero(p["base"] & r["base"]))

    def count(x):
        return int(x["base"].sum()) + sum(int(v.sum()) for v in x["branch"].values())

    for i in p["branch"].keys() & r["branch"].keys():
        tp += int(np.count_nonzero(p["branch"][i] & r["branch"][i]))
    return score(tp, count(p), count(r))


def water(p, r):
    a, b = p["water"], r["water"]
    tp = sum(len(np.intersect1d(x, y, assume_unique=True)) for x, y in zip(a, b))
    return score(tp, sum(map(len, a)), sum(map(len, b)))


def scenarios(points):
    for kind, item in weather.INDEX.items():
        yield dict(kind=kind, issued=item["issued"])
    cells = []
    for j in range(32):
        cells.append(
            dict(point=points[j % 18], radius=[25, 600, 1900, 8000][j % 4], intensity=220 - j % 5 * 35)
        )
    yield dict(kind="manual", intensity=25, cells=cells)


def run(unpooled=False):
    points = [r[:2] for r in json.loads((ROOT / "web/focus.json").read_bytes())]
    levels = [1, 3, 6, 11, 19, 24, 32, 41, 48, 53, 62, 75, 80, 87, 92, 96, 98, 100]
    assert len(points) == len(levels) == 18
    sites = []
    for point, level in zip(points, levels):
        i, _, _ = match("drain", east(point), [v["i"] for v in sites])
        sites.append(dict(i=i, point=point, level=level))
    rows = []
    for j, conditions in enumerate(scenarios(points)):
        seed = 59027000 + j
        case = District.create(dict(mode="drain", sites=sites, weather=conditions))
        case.rng = np.random.default_rng(seed)
        if unpooled:
            # Numerical control with the final spatial step omitted.
            analyst = Analyst("drain")
            while analyst.pending:
                report = analyst.accept(case.read(analyst.pending["site"]))
        else:
            diagnosis = Diagnosis(case)
            try:
                while diagnosis.report["pending"]:
                    diagnosis.step()
                report = diagnosis.report
            finally:
                diagnosis.close()
        # No reference data is used to construct the forecast.
        model = inferred("drain", report)
        before = rollout(model)
        after = rollout(case.result())
        row = dict(
            conditions=conditions,
            seed=seed,
            visits=report["visits"],
            sweeps=report["sweeps"],
            exact=report["status"] == "located" and report["points"] == sorted(s["i"] for s in sites),
            status=report["status"],
            predicted=before["data"],
            synthetic=after["data"],
            differenceMmh=round(float(np.abs(case.env - model[2]).mean()), 5),
            overflow=events(before, after),
            wetCells=water(before, after),
        )
        rows.append(row)
        print(
            conditions["kind"],
            row["exact"],
            row["visits"],
            row["predicted"]["spillM3"],
            row["synthetic"]["spillM3"],
            row["overflow"]["f1"],
            row["wetCells"]["iou"],
            flush=True,
        )
    sums = {}
    for key in ("overflow", "wetCells"):
        tp, fp, fn = (sum(r[key][k] for r in rows) for k in ("tp", "fp", "fn"))
        sums[key] = score(tp, tp + fp, tp + fn)
    return dict(
        links=len(arrays("drain")["a"]),
        sites=sites,
        targets=dict(
            overflow="strict positive volume per node and 10 seconds after warm-up, 180 buckets, laterals by host",
            wetCells="5 m cells at depth >=1 cm, each minute +1 to +30",
        ),
        reference="synthetic underlying parameters, same fast solver, no intervention, no field validation",
        pooled=sums,
        cases=rows,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", action="store_true")
    parser.add_argument(
        "--unpooled", action="store_true", help="Reproduce the original sensor-only baseline"
    )
    opts = parser.parse_args()
    result = run(opts.unpooled)
    print(result["pooled"])
    folder = ROOT / ("reports/city" if opts.reference else ".run")
    folder.mkdir(parents=True, exist_ok=True)
    name = "events-unpooled.json" if opts.unpooled else "events.json"
    (folder / name).write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf8")
