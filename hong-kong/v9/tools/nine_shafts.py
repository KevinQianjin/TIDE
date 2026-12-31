"""Independent SWMM sensitivity. This is NOT the original routing score.

Keep every conduit, junction invert and depth, time step, outlet, restriction
and boundary in the original 84 tests. Represent 1.35 m² (the existing quick
model's nominal plan area) explicitly as SWMM storage, retaining DYNWAVE.
All cases are mandatory. We never select a solver per case.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import os
import json
import numpy as np
from contextlib import contextmanager
from unittest.mock import patch
from nine_flows import FOLDER, ROOT, CASES, STEP, check, arrays, components, branches, simulate, city_wave, sha
from nine_stages import PUBLIC,export,read


def shafts(deck):
    start,more=deck.split("[JUNCTIONS]\n")
    nodes,end=more.split("[OUTFALLS]\n")
    check("MIN_SURFAREA 1.35\n" in start and "FLOW_ROUTING DYNWAVE\n" in start,"Original area")
    lines=[]
    for s in nodes.splitlines():
        name,bed,depth,zero,extra,pond=s.split()
        check(name.startswith("J") and float(depth)>0 and zero==extra==pond=="0","Unexpected junction")
        lines.append(f"{name} {bed} {depth} 0 FUNCTIONAL 0 0 1.35 0 0")
    return start+"[STORAGE]\n"+"\n".join(lines)+"\n[OUTFALLS]\n"+end


def solve(original,path,net,world,quick,c):
    old=read(original/"results.json")
    baseline=original/"dynamic/wave.inp"
    check(sha(baseline)==old["records"]["dynamic/wave.inp"],"Original deck changed")
    src=baseline.read_text("ascii")
    expected=shafts(src)
    receipt=path/"result.json"
    if not receipt.exists():
        base=city_wave.deck

        def deck(*args,**kw):
            code,*other=base(*args,**kw)
            check(code==src,"Different input")
            return (shafts(code),*other)

        @contextmanager
        def folder():
            path.mkdir(exist_ok=False,parents=True)
            yield str(path)

        with patch.object(city_wave,"scratch",folder),patch.object(city_wave,"deck",deck):
            alt=city_wave.compare(world,step=STEP,components=[c],prepared=(net,quick))
        export(receipt,dict(input=sha(path/"wave.inp"),report=sha(path/"wave.rpt"),
                            source=sha(Path(__file__)),result=alt))
    row=read(receipt)
    check(row["input"]==sha(path/"wave.inp") and row["report"]==sha(path/"wave.rpt") and
          row["source"]==sha(Path(__file__)) and expected==(path/"wave.inp").read_text("ascii"),
          "Result or deck differs")
    alt=row["result"]
    ref=old["summary"]
    check(alt["step"]==STEP and alt["approximate"]==ref["quickSpill"],"Reference differences")
    return dict(originalError=ref["dynamicError"],shaftError=alt["error"],
                originalPass=ref["dynamicPass"],shaftPass=alt["ok"],
                originalSpill=ref["dynamicSpill"],shaftSpill=alt["wave"],quickSpill=ref["quickSpill"],
                warnings=alt["warnings"],inflow=alt["inflow"])


def main():
    os.chdir(ROOT)
    d=arrays("drain")
    pools=dict(components(d))
    check(len(pools)==7,"Scope changed")
    rows=[]
    for rain in (90,180):
        for kind,levels in CASES.items():
            level=np.zeros(len(d["a"]))
            env=np.full(len(level),float(rain))
            for order in pools.values():
                level[order[:len(levels)]]=levels
            world=level,d["mid"],env,env
            net=branches(d,*world)
            quick=simulate(net,level,{})[0]
            for c in pools:
                name=f"{rain}-{kind}-{c}"
                path=FOLDER.parent/"shafts"/name
                row=solve(FOLDER/name,path,net,world,quick,c)
                rows.append(dict(rain=rain,component=c,scenario=kind,**row))
            print(rain,kind,flush=True)
    counts=dict(total=len(rows),original=sum(r["originalPass"] for r in rows),
                explicit=sum(r["shaftPass"] for r in rows),
                both=sum(r["shaftPass"] and r["originalPass"] for r in rows),
                maxAbsOriginalPct=max(abs(r["originalError"]) for r in rows),
                maxAbsExplicitPct=max(abs(r["shaftError"]) for r in rows),
                totalAbsSpillDifferenceM3=round(sum(abs(r["shaftSpill"]-r["originalSpill"]) for r in rows),5))
    check(counts["total"]==84 and counts["original"]==read(PUBLIC/"flows.json")["summary"]["dynamicPass"],
          "Missing original test")
    export(PUBLIC/"shafts.json",dict(counts=counts,rows=rows,limitPct=.1,step=STEP,
        scope="Sensitivity to explicit nominal shaft storage. Separate DYNWAVE model. "
              "No changes to the original 84 results, station readings, city forecast or grading."))
    print(counts)


if __name__=="__main__":
    main()
