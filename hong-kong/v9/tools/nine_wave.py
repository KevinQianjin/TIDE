"""Independent, small SWMM cross-check. Never imports a challenge or observer.

These decks are retained engineering evidence, not calibration or blind data.
The KIN storage and SWMM outputs are different solvers on the same public
geometry. The comparison does not change TIDE's commissioning instrument.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import gzip
import json
import os
from contextlib import contextmanager
from unittest.mock import patch

import numpy as np
from nine_topology import ROOT, sha, check
from city_map import arrays
from city_rain import branches, simulate
from drain import version
import city_wave


def components(d):
    with gzip.open(ROOT/"data/city/drain.json.gz", "rb") as f:
        doc = json.load(f)
    a,b = d["a"],d["b"]
    groups = d["component"][a]
    counts = np.bincount(groups)
    flag = np.array([r["f"] for r in doc["links"]])
    valid = ((flag & (3|12|128) == 0) & (a != b) & (d["length"] >= 5) & (d["iu"] >= d["iv"])
             & (d["shape"] == 0) & (d["barrels"] == 1))
    qualified = ((counts >= 4) & (counts <= 35) & (np.bincount(groups, weights=~valid) == 0)
                 & (np.bincount(d["component"],weights=d["sink"]) == 1))
    for c in np.flatnonzero(qualified):
        ids = np.flatnonzero(groups == c)
        nodes = np.unique(np.r_[a[ids],b[ids]])
        if all(doc["nodes"][j][5] is not None for j in nodes):
            # Choose by public capacity before generating any hydraulic result.
            order = ids[np.argsort(d["cap"][ids],kind="stable")]
            yield int(c), order


def main():
    # Use one drive spelling throughout, including through directory junctions.
    os.chdir(ROOT)
    d = arrays("drain")
    pools = dict(components(d))
    check(len(pools)==7, "Unexpected public component count")
    engine = int(version())
    check(engine==52004, "Wrong SWMM engine")
    base = ROOT/"evidence/v9/swmm/timed/routing"
    from city_rain import END, WARM
    check(WARM==180 and END==1980, "Unexpected simulation horizon")
    base.mkdir(exist_ok=True,parents=True)
    aggregate = []
    cids = list(pools)
    # All complete qualified components are retained, including zero-spill ones.
    for rain in [90.,180.]:
        for name, tests in [("healthy",()),("light",(9,)),("medium",(50,)),("major",(90,)),("double",(90,75))]:
            level = np.zeros(len(d["a"]))
            for ids in pools.values():
                level[ids[:len(tests)]] = tests
            env = np.full(len(level),rain)
            world = level,d["mid"],env,env
            net = branches(d,*world)
            check(len(net["extra"])==0, "Off-network geometry")
            spill,_,_,balance = simulate(net,level,{})
            for c in cids:
                label = f"rain{int(rain)}-{name}-component{c}"
                disk = base/label
                committed = disk/"result.json"
                if committed.is_file():
                    prior = json.loads(committed.read_bytes())
                    check(prior["source"]==sha(Path(__file__)) and prior["input"]==sha(disk/"wave.inp")
                          and prior["report"]==sha(disk/"wave.rpt"), "Changed retained deck or report")
                    aggregate.append(prior)
                    continue

                @contextmanager
                def keep_deck():
                    disk.mkdir(exist_ok=False)
                    yield str(disk)

                # Replace only the lifetime/location of SWMM's work directory.
                with patch.object(city_wave, "scratch", keep_deck):
                    res = city_wave.compare(world, components=[c], prepared=(net,spill))
                row = dict(rain=rain, scenario=name, component=c, count=len(pools[c]), quickBalance=balance,
                           source=sha(Path(__file__)), input=sha(disk/"wave.inp"),
                           report=sha(disk/"wave.rpt"), **res)
                committed.write_text(json.dumps(row,indent=2)+"\n",encoding="utf8")
                aggregate.append(row)
            print(int(rain),name,"components",len(cids),"quick balance",f"{balance:.3g}",flush=True)
    check(len(aggregate)==70, "Incomplete design")
    summary=[]
    for rain in [90,180]:
        for name in ("healthy","light","medium","major","double"):
            rows=[r for r in aggregate if r["rain"]==rain and r["scenario"]==name]
            totals={k:round(sum(r[k] for r in rows),4) for k in ("approximate","wave","inflow")}
            summary.append(dict(rain=rain,scenario=name,**totals,
                disagreements=sum((r["wave"]>1e-3)!=(r["approximate"]>1e-3) for r in rows)))
    doc = dict(engine=engine, summary=summary, components=len(cids), tests=len(aggregate),
               source="Synthetic 33-minute routing audit. 3-minute warm-up plus 30 minutes, in cubic metres. "
                      "The SWMM deck includes one unused minute beyond the last solver sample.",
               maxAbsRoutingErrorPct=max(abs(r["error"]) for r in aggregate),
               warnings=sum(r["warnings"] for r in aggregate),
               withinOriginalRoutingTolerance=sum(r["ok"] for r in aggregate), retained=aggregate)
    (ROOT/"reports/v9/wave.json").write_text(json.dumps(doc,indent=2)+"\n", encoding="utf8")
    print({k:v for k,v in doc.items() if k!="retained"})


if __name__=="__main__":
    main()
