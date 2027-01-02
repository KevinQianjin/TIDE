"""Map paired per-inlet spill in the public dispatch-delay experiment."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE), str(HERE.parent / "app")]

import dispatch_delay as timing
from harbour.flood.forecast import EVENT_M3
from harbour.flood.hydro import N, code

SNAPSHOT = HERE / "spill-map.json"
TOTAL_TOLERANCE = 1e-8


def volumes(scores):
    values = np.stack([s.by_inlet for s in scores])
    if (values.shape != (len(scores), N) or not np.isfinite(values).all()
            or np.any(values < 0) or not np.allclose(values.sum(axis=1),
                [s.spill_m3 for s in scores], rtol=0, atol=TOTAL_TOLERANCE)):
        raise ValueError("Inlet volumes must account for all spill in each run")
    return values


def means(values):
    return values.mean(axis=0).round(6).tolist()


def compare(control, repair):
    """Count matched storms before averaging. One storm may affect several inlets."""
    if control.shape != repair.shape:
        raise ValueError("Inconsistent comparison cohort")
    change = repair - control
    more = change >= EVENT_M3
    less = change <= -EVENT_M3
    less_total = change.sum(axis=1) < -TOTAL_TOLERANCE
    return dict(lessTotalWithIncrease=int((less_total & more.any(axis=1)).sum()),
                maxRiseM3=change.max(axis=0, initial=0.).round(6).tolist(),
                meanSpillM3=means(repair), more=more.sum(axis=0).tolist(),
                less=less.sum(axis=0).tolist())


def setting(raw, weather):
    runs = [timing.replay(*pair, weather) for pair in timing.pairs(raw)]
    summary = timing.summarize(raw, runs)
    control = volumes([r[3] for r in runs])
    delays = []
    for i, extra in enumerate(timing.DELAYS):
        repaired = volumes([r[4][i] for r in runs])
        delays.append(dict(extraSeconds=extra, **compare(control, repaired)))
    seconds, percent = weather
    return summary, dict(rainEndSeconds=seconds, intensityPercent=percent,
                         noRepair=means(control), delays=delays)


def experiment(raw):
    original = json.loads(timing.SNAPSHOT.read_bytes())
    rain = json.loads(timing.RAIN_SNAPSHOT.read_bytes())
    settings = [timing.ORIGINAL, *timing.VARIANTS]
    if (original["sourceSha256"] != sha256(raw).hexdigest()
            or original["sourceSha256"] != rain["sourceSha256"]):
        raise ValueError("Unexpected timing source")
    expected = {timing.ORIGINAL: original}
    for v in rain["variants"]:
        key = v["rainEndSeconds"], v["intensityPercent"]
        expected[key] = {**original, **{k: v[k] for k in ("rainEndSeconds", "noRepair", "delays")}}
    if set(expected) != set(settings) or len(rain["variants"]) != len(timing.VARIANTS):
        raise ValueError("Incomplete timing reference")

    maps = []
    with ProcessPoolExecutor(max_workers=3) as pool:
        runs = pool.map(setting, [raw] * len(settings), settings)
        for weather, (summary, data) in zip(settings, runs, strict=True):
            if summary != expected[weather]:
                raise ValueError(f"Results differ from the timing study for {weather}")
            maps.append(data)
    return dict(synthetic=True, sourceSha256=original["sourceSha256"], cases=original["cases"],
                thresholdM3=EVENT_M3, inlets=[code(i) for i in range(N)], settings=maps)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Print only the aggregate")
    args = parser.parse_args()
    result = experiment(timing.SOURCE.read_bytes())
    if args.json:
        print(json.dumps(result, allow_nan=False))
    elif result != json.loads(SNAPSHOT.read_bytes()):
        raise SystemExit("Spill map differs from the verified timing runs")
    else:
        print(f"PASS {result['cases']} paired storms, {len(result['settings'])} rain settings, "
              f"{len(timing.DELAYS)} delays, {N} inlets, all timing results and spill totals")


if __name__ == "__main__":
    main()
