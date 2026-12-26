"""Fixed full-district reference. Both runs use the same forcing and no local showers.
Separate invocation --single runs all published reaches in one SWMM input deck.
Do not infer calibration from agreement of the two execution strategies.
"""

import argparse
import json
import time
import numpy as np
from common import ROOT
from city_map import arrays, catalogue
from city_audit import Background
from city_wave import compare


def main():
    opt = argparse.ArgumentParser()
    opt.add_argument("--reference", action="store_true")
    opt.add_argument("--single", action="store_true")
    args = opt.parse_args()
    d = arrays("drain")
    sites = {"SWD7061807": 93, "SWD4061772": 78, "SWD7045158": 85}
    level = np.array([sites.get(item["id"], 0) for item in catalogue("drain")["links"]], float)
    assert np.count_nonzero(level) == len(sites)
    rain = np.full(len(level), 90.0)
    world = (level, d["mid"], rain, rain)
    folder = ROOT / ("reports/city" if args.reference else ".run")
    folder.mkdir(parents=True, exist_ok=True)
    if args.single:
        start = time.perf_counter()

        def show(done, total):
            print(
                f"SWMM single-deck {done / 60:.0f}/{total / 60:.0f} model minutes in {time.perf_counter() - start:.1f}s",
                flush=True,
            )

        result = compare(world, components=np.unique(d["component"]), progress=show)
        result["elapsed"] = round(time.perf_counter() - start, 3)
        name = "district-single.json"
    else:
        run = Background(world)
        try:
            while run.thread.is_alive():
                run.thread.join(timeout=6)
                print(run.summary(), flush=True)
            if run.summary().get("status") != "done":
                raise RuntimeError("SWMM comparison did not finish")
            result = dict(**run.summary(), rows=run.rows)
        finally:
            run.close()
        name = "district-swm.json"
    assert result["segments"] == len(d["a"]) and result["groups"] == int(d["component"].max()) + 1
    result["scenario"] = dict(levels=sites, rainMmh=90, preRollSeconds=180, horizonMinutes=30)
    print({k: v for k, v in result.items() if k != "rows"})
    (folder / name).write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
