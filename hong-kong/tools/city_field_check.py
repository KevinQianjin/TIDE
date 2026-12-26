"""Post-development rainfall validation. No access to model scenarios or CSDI network services.
All pairs share exactly the same clipped, quantised noise realisations.
"""

import argparse
import json
import numpy as np
from common import ROOT
from city_map import arrays
from city_field import estimate
from protocol import RAIN_SIGMA

SEED = 723810521
FAMILIES = ("dry", "light", "uniform", "cells25", "cellsSmall", "cellsWide", "front", "steep")
TRIALS = 16


def example(xy, family, rng):
    n = len(xy)
    peaks = np.empty(0, int)
    if family == "dry":
        return np.zeros(n), peaks
    if family in ("light", "uniform"):
        return np.full(n, rng.uniform(1.25, 7.0) if family == "light" else rng.uniform(10, 220)), peaks
    if family.startswith("cells"):
        truth = np.zeros(n)
        peaks = rng.choice(n, 12, replace=False)
        for k in peaks:
            r = (
                25.0
                if family == "cells25"
                else rng.uniform(26.0, 250.0)
                if family == "cellsSmall"
                else rng.uniform(250.0, 8000.0)
            )
            dx, dy = (xy - xy[k]).T
            w = np.maximum(0, 1 - (dx**2 + dy**2) / (r * r)) ** 2
            truth = np.maximum(truth, rng.uniform(55.0, 220.0) * w)
        return truth, peaks
    angle = rng.uniform(0.0, 2.0 * np.pi)
    u, v = np.cos(angle), np.sin(angle)
    a, b = rng.uniform(0.0, 2.0 * np.pi, 2)
    x, y = xy.T
    wavelength = rng.uniform(1200, 6000) if family == "front" else rng.uniform(120.0, 320.0)
    field = np.sin((u * x + v * y) / wavelength + a) * np.cos((v * x - u * y) / wavelength + b)
    return np.clip((field - rng.uniform(-0.2, 0.2)) * rng.uniform(50, 205), 0.0, 220.0), peaks


def summary(rows):
    keys = ["mae", "rawMae", "peakMae", "rawPeakMae", "overDry", "rawOverDry"]
    out = {}
    for key in keys:
        items = [r[key] for r in rows if r[key] is not None]
        out[key] = round(sum(items) / len(items), 6) if items else None
    return dict(cases=len(rows), **out)


def run():
    xy = arrays("drain_survey")["mid"]
    tables = {}
    entries = []
    for k, family in enumerate(FAMILIES):
        cases = []
        for j in range(TRIALS):
            rng = np.random.default_rng([SEED, k, j])
            field, peaks = example(xy, family, rng)
            samples = (field[None, :] + rng.normal(0, RAIN_SIGMA, (3, len(xy)))).clip(0.0, 220.0)
            y = np.rint(samples * 10).astype(int).astype(float) / 10.0
            raw = y.mean(0)
            raw[raw < 3.3] = 0.0
            raw = raw.round(2)
            pred = estimate(xy, raw)
            assert np.isfinite(pred).all() and np.all((pred >= 0) & (pred <= 220))
            delta = np.abs(field - pred)
            initial = np.abs(field - raw)
            row = dict(
                family=family,
                trial=j,
                mae=round(float(delta.mean()), 8),
                rawMae=round(float(initial.mean()), 8),
                peakMae=round(float(delta[peaks].mean()), 8) if peaks.size else None,
                rawPeakMae=round(float(initial[peaks].mean()), 8) if peaks.size else None,
                overDry=int(((pred > 1.2) & (field == 0)).sum()),
                rawOverDry=int(((raw > 1.2) & (field == 0)).sum()),
            )
            cases.append(row)
        entries.extend(cases)
        tables[family] = summary(cases)
        print(family, tables[family], flush=True)
    tables["all"] = summary(entries)
    print("overall", tables["all"])
    return dict(
        seed=SEED,
        sensors=len(xy),
        samples=3,
        noise=RAIN_SIGMA,
        stationsExceedingRunoffThreshold="predicted rate >1.2 mm/h at a zero-rain host",
        perFamily=TRIALS,
        tables=tables,
        cases=entries,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--reference", action="store_true")
    opt = p.parse_args()
    rows = run()
    folder = ROOT / ("reports/city" if opt.reference else ".run")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "rain-fields.json").write_text(
        json.dumps(rows, indent=2, allow_nan=False) + "\n", encoding="utf8"
    )
