"""Pair the same 25 scenarios at 0.25 s and maximum 4 m longitudinal cells."""

from common import ROOT
from city_map import arrays, catalogue
from city_wave import compare
import json
import time
import sys
import numpy as np


def run():
    d = arrays("drain")
    ids = [v["id"] for v in catalogue("drain")["links"]]
    p = ROOT / "reports" / "city"
    rows = json.loads((p / "wave-check.json").read_bytes())["cases"]
    results = []
    for j, row in enumerate(rows):
        if j % int(sys.argv[2]) != int(sys.argv[1]):
            continue
        levels = np.zeros(len(ids))
        levels[ids.index(row["id"])] = row["blockage"]
        rain = np.full(len(ids), row["mmh"], float)
        w = (levels, d["mid"], rain, rain)
        result = {k: row[k] for k in ("id", "blockage", "mmh", "component")}
        start = time.perf_counter()
        try:
            a = compare(w, 0.25, 4.0)
            x, y = a["approximate"], a["wave"]
            result.update(a)
            result["divergent"] = bool(abs(x - y) > max(5.0, 0.2 * max(x, y)))
            result["elapsed"] = round(time.perf_counter() - start, 2)
        except Exception as e:
            result["errorMessage"] = str(e)
        results.append(result)
        print(j, result.get("error"), result.get("wave"), result.get("elapsed"), flush=True)
        out = ROOT / ".run" / ("refine-" + sys.argv[1] + ".json")
        out.write_text(json.dumps(results), encoding="utf8")


def merge(groups):
    p = ROOT / "reports" / "city"
    rows = json.loads((p / "wave-check.json").read_bytes())["cases"]
    output = []
    for i in range(groups):
        output += json.loads((ROOT / ".run" / ("refine-" + str(i) + ".json")).read_bytes())
    assert len(output) == len(rows)
    pairs = sorted(output, key=lambda rec: [r["id"] for r in rows].index(rec["id"]))
    assert [r["id"] for r in pairs] == [r["id"] for r in rows]
    ok = [e for e in pairs if "wave" in e]
    info = dict(
        runs=len(rows),
        finished=len(ok),
        passedContinuity=sum(x["ok"] for x in ok),
        warnings=sum(x["warnings"] > 0 for x in ok),
        divergent=sum(x["divergent"] for x in ok),
    )
    print(info)
    ((p if "--reference" in sys.argv else ROOT / ".run") / "refined.json").write_text(
        json.dumps(dict(**info, cases=pairs), indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    if sys.argv[1] == "merge":
        merge(int(sys.argv[2]))
    else:
        run()
