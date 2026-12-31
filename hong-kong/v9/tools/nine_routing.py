"""Step convergence audit, with original SWMM geometry and pass tolerance."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import os
import json
from contextlib import contextmanager
from unittest.mock import patch
import numpy as np
from nine_wave import components, ROOT, sha, check, version, city_wave, arrays, branches, simulate


def audit(step):
    check(step in (.05, .025), "Unexpected step")
    previous = json.loads((ROOT/"reports/v9/wave.json").read_bytes())
    check(previous["engine"]==version()==52004 and previous["tests"]==70,"Baseline")
    base=ROOT/"evidence/v9/swmm/timed"
    archive=base/("step-%dms"%round(step*1000))
    archive.mkdir(exist_ok=True, parents=True)
    d=arrays("drain")
    pools=dict(components(d))
    cases={"healthy": (), "light":(9,), "medium":(50,), "major":(90,), "double":(90,75)}
    key=None
    rows=[]
    for prior in previous["retained"]:
        rain,name,c=prior["rain"],prior["scenario"],prior["component"]
        if key!=(rain,name):
            level=np.zeros(len(d["a"]))
            tests=cases[name]
            for ids in pools.values():
                level[ids[:len(tests)]]=tests
            env=np.full(len(level),rain)
            world=level,d["mid"],env,env
            net=branches(d,*world)
            spill,_,_,balance=simulate(net,level,{})
            check(abs(balance-prior["quickBalance"])<1.e-9, "Quick simulator changed")
            key=rain,name
        label=f"rain{int(rain)}-{name}-component{c}"
        disk=archive/label
        original=base/"routing"/label/"wave.inp"
        check(sha(original)==prior["input"], "Changed baseline")
        record=disk/"result.json"
        if record.is_file():
            row=json.loads(record.read_bytes())
        else:
            @contextmanager
            def retain():
                disk.mkdir(exist_ok=False)
                yield str(disk)
            with patch.object(city_wave, "scratch", retain):
                res=city_wave.compare(world, step=step, components=[c], prepared=(net,spill))
            row=dict(rain=rain,scenario=name,component=c,source=sha(Path(__file__)),input=sha(disk/"wave.inp"),
                     report=sha(disk/"wave.rpt"),**res)
            with record.open("x",encoding="utf8") as f:
                f.write(json.dumps(row,indent=2)+"\n")
        check(row["input"]==sha(disk/"wave.inp") and row["report"]==sha(disk/"wave.rpt")
              and row["source"]==sha(Path(__file__)), "Changed step audit")
        expected=original.read_text("ascii").replace("ROUTING_STEP 0.5000",f"ROUTING_STEP {step:.4f}")
        check(expected==(disk/"wave.inp").read_text("ascii") and row["step"]==step, "More than a timestep changed")
        check(row["inflow"]==prior["inflow"] and row["approximate"]==prior["approximate"], "Boundary changed")
        rows.append(row)
        if len(rows)%7==0:
            print(step,len(rows),name,flush=True)
    check(len(rows)==70,"Incomplete")
    return rows


def summarise(rows):
    return dict(count=len(rows),step=rows[0]["step"],passed=sum(r["ok"] for r in rows),
                maxAbsPct=max(abs(r["error"]) for r in rows),warnings=sum(r["warnings"] for r in rows),
                spillClassDisagreement=sum((r["wave"]>.001)!=(r["approximate"]>.001) for r in rows),
                totalAbsDifferenceM3=round(sum(abs(r["wave"]-r["approximate"]) for r in rows),4))


if __name__=="__main__":
    os.chdir(ROOT)
    base=json.loads((ROOT/"reports/v9/wave.json").read_bytes())["retained"]
    first=audit(.05)
    second=audit(.025)
    doc=dict(steps=[summarise(r) for r in (base,first,second)],tolerancePct=.1,
             maxSpillChangeM3=round(max(abs(a["wave"]-b["wave"]) for a,b in zip(first,second,strict=True)),4),
             sameDeckExceptStep=True,warningDescription="SWMM minimum drop for six nearly flat conduits",
             status="Numerical sensitivity study. No parameter, scoring or observer changes.")
    print(doc)
    (ROOT/"reports/v9/routing.json").write_text(json.dumps(doc,indent=2)+"\n",encoding="utf8")
