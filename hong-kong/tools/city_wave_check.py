"""Engineering sensitivity check, not a calibration against measured floods."""

from common import ROOT
from city_map import arrays, catalogue
from city_wave import compare
import json
import time
import numpy as np
import traceback
import argparse


def run(reference=False):
    d = arrays("drain")
    ids = [v["id"] for v in catalogue("drain")["links"]]
    rng = np.random.default_rng(4690132)
    c = d["component"][d["a"]]
    size = np.bincount(c)
    pick = [np.flatnonzero(c == k)[0] for k in range(3)]
    pick.extend([ids.index("SWD1031994"), ids.index("SWD1018678")])
    for lo, hi in [(1, 4), (5, 19), (20, 55), (56, 130), (131, 400)]:
        valid = np.flatnonzero((size[c] >= lo) & (size[c] <= hi))
        pick.extend(rng.choice(valid, 4, replace=False))
    cases = []
    for j, i in enumerate(pick):
        levels = np.zeros(len(c))
        levels[i] = float([40, 81, 97, 100][j % 4])
        rain = np.full(len(c), [45.0, 90.0, 140.0, 220.0][j % 4])
        row = dict(id=ids[i], component=int(c[i]), blockage=int(levels[i]), mmh=int(rain[i]))
        w = (levels, d["mid"], rain, rain)
        start = time.perf_counter()
        try:
            audit = compare(w)
            row.update(audit)
            row["elapsed"] = round(time.perf_counter() - start, 4)
            x, y = row["approximate"], row["wave"]
            row.update(diff=round(y - x, 3), divergent=bool(abs(x - y) > max(5.0, 0.2 * max(x, y))))
            if j in (3, 4, 7, 13, 16, 21):
                row["refinement"] = compare(w, 0.25)
            print(j, ids[i], audit["error"], x, y, flush=True)
        except Exception as ex:
            traceback.print_exc()
            row["unavailable"] = str(ex)
        cases.append(row)
    good = [x for x in cases if "wave" in x]
    report = dict(
        runs=len(cases),
        finished=len(good),
        passedContinuity=sum(x["ok"] for x in good),
        warnings=sum(x["warnings"] > 0 for x in good),
        divergent=sum(x["divergent"] for x in good),
        cases=cases,
    )
    target = ROOT / ("reports/city" if reference else ".run") / "wave-check.json"
    target.write_text(json.dumps(report, indent=2), encoding="utf8")
    print({k: v for k, v in report.items() if k != "cases"})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", action="store_true")
    run(parser.parse_args().reference)
