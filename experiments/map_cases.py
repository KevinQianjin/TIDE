"""Independent map exercises. The original blind benchmark uses its own protocol.

For speed, the supply loop only advances the posterior and sensor policy (no
rendering, predictive quantile bisection or manual controls). The complete
interactive path, including both locks, is replayed by the browser tests.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import time
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
import numpy as np
from harbour import hydraulics as h
from harbour.agent import Observer
from harbour.mapped import catalog as public_catalog
from harbour.flood.hydro import Case, Pulse
from harbour.flood.session import FloodSession

SEED=970412587
N=1024
WEAK=256


def segment(rng,i,total):
    # Equal-sized, published strata. One case with 2, 3 and 4 faults plus
    # one larger case in each block of four. Keep all sites selectable.
    count=2+i%4 if i%4<3 else int(rng.integers(5,total+1))
    return sorted(map(int,rng.choice(total,count,replace=False)))


def encode(points):
    return ",".join(str(k+1) for k in points)


def row(i,domain,actual,guess,confidence,t,cost,**data):
    return dict(i=i,domain=domain,n=len(actual),truth=encode(actual),prediction=encode(guess),
                confidence=round(confidence,9),checks=t,cost=round(cost,2),
                firstPrediction=data.pop("initial",""),firstConfidence=data.pop("firstConfidence",""),
                firstStatus=data.pop("firstStatus",""),
                status=("abstain" if not data.pop("resolved") else
                        "correct" if actual==guess else "incorrect"),**data)


def supply(i):
    rng=np.random.default_rng([SEED,0,i])
    points=segment(rng,i,h.N)
    mask=sum(1<<k for k in points)
    public=public_catalog()
    agent=Observer(public=public)
    visits=[]
    cost=0.
    regular=0
    extra=False
    stats=agent.assessment()
    while True:
        if stats["stop"]:
            break
        if stats["ambiguous"] and not extra:
            probe=max(agent._plans(agent.weights,list(h.EXTRA))[2],key=lambda r:r["bits"])["probe"]
            extra=True
        elif regular<14:
            probe=agent.rank()[0]["probe"]
            regular+=1
        else:
            break
        x=public.grid[mask,probe]+rng.standard_normal(3)*h.BASE_SIGMA
        agent.update(probe,x)
        visits.append(probe)
        cost+=h.PROBES[probe].cost
        stats=agent.assessment()
    guess=public.cases[stats["index"]].sites
    return row(i,"supply",points,guess,stats["confidence"],len(visits),cost,
               resolved=stats["stop"],order=encode(visits),rain="",centre="",losses="",
               action="",mae="",mass="",change="")


def drainage(i,weak=False):
    rng=np.random.default_rng([SEED,2 if weak else 1,i])
    points=segment(rng,i,12)
    lower,upper=(1,35) if weak else (35,101)
    losses=[int(rng.integers(lower,upper)) for _ in points]
    storm=Pulse(int(rng.integers(35,151)),12 if i//4%2==0 else int(rng.integers(12)))
    s=FloodSession(storm,Case.from_points(zip(points,losses)),int(rng.integers(2**32)))
    a=s.agent
    for _ in range(12):
        s.inspect()
    initial=encode(a.points)
    firstConfidence=round(a.confidence,9)
    firstStatus=("abstain" if not a.resolved else "correct" if a.points==points else "incorrect")
    while s.pending:
        assert firstStatus=="abstain"
        s.inspect()
    order=encode([r["site"] for r in a.log])
    assert len(set(order.split(",")[:12]))==12 and len(a.log)<=14
    assert a.spent==34*len(a.log) and a.at==180+10*len(a.log)
    check=dict(action="",mae="",mass="",change="")
    # Select evaluation replays by trial number BEFORE observing accuracy.
    if not weak and i%32==i//32%8:
        s.predict()
        key=s.forecast.choice
        s.preview(key)
        assert s.validation is None
        s.execute(key)
        v=s.validation
        check=dict(action=key,mae=round(100*v["error"],8),mass=float(f'{v["budget"]:.5g}'),
                   change=round(100*(v["untreated"]["peak"]-v["actual"]["peak"]),8))
    return row(i,"weak" if weak else "drain",points,a.points,a.confidence,len(a.log),a.spent/10,resolved=a.resolved,
               initial=initial,firstConfidence=firstConfidence,firstStatus=firstStatus,
               order=order,rain=storm.intensity,centre=storm.centre+1 if storm.centre<12 else "all",
               losses=",".join(map(str,losses)),**check)


def job(index):
    if index>=N:
        return (drainage(index-N,True),)
    return supply(index),drainage(index)


def summary(rows):
    def sub(r):
        correct=sum(x["status"]=="correct" for x in r)
        abstain=sum(x["status"]=="abstain" for x in r)
        return dict(n=len(r),exact=correct,wrong=len(r)-correct-abstain,abstain=abstain,
                    accuracy=correct/len(r),visits=sum(x["checks"] for x in r)/len(r),
                    cost=sum(x["cost"] for x in r)/len(r))
    replays=[r for r in rows if r["action"]]
    result={"seed":SEED,"synthetic":True}
    for source in ("supply","drain","weak"):
        selected=[r for r in rows if r["domain"]==source]
        if not selected:
            continue
        result[source]=dict(**sub(selected),byCount=[sub([r for r in selected if min(r["n"],5)==k]) for k in range(2,6)])
        if source!="supply":
            baseline=[dict(r,status=r["firstStatus"],checks=12,cost=40.8) for r in selected]
            result[source]["fixedSweep"]=sub(baseline)
            result[source]["repeatHistogram"]=[sum(r["checks"]==v for r in selected) for v in (12,13,14)]
    result["verified"]=dict(n=len(replays),peakMaeCm=sum(r["mae"] for r in replays)/len(replays),
        mass=max(r["mass"] for r in replays),benefit=sum(r["change"]>0 for r in replays),
        worse=sum(r["change"]<0 for r in replays),same=sum(r["change"]==0 for r in replays))
    return result


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--workers",type=int,default=2,choices=range(1,5))
    p.add_argument("--release",action="store_true")
    p.add_argument("--quick",action="store_true")
    args=p.parse_args()
    if args.release and args.quick:
        raise SystemExit("Quick checks must not replace release evidence")
    start=time.perf_counter()
    rows=[]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for pair in pool.map(job,range(8 if args.quick else N+WEAK),chunksize=4):
            rows.extend(pair)
            if len(rows)%128==0:
                print(len(rows),"trials",round(time.perf_counter()-start,2),"s",flush=True)
    report=summary(rows)
    print(report)
    csvfile=io.StringIO()
    writer=csv.DictWriter(csvfile,fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    for name,body in (("map-trials.csv",csvfile.getvalue()),("map-results.json",json.dumps(report,indent=2,allow_nan=False)+"\n")):
        output=ROOT/"reports"/name
        data=body.encode("utf-8")
        print(name,hashlib.sha256(data).hexdigest())
        if args.release:
            output.write_bytes(data)
        elif not args.quick and data!=output.read_bytes():
            raise SystemExit("Changed results: "+name)


if __name__=="__main__":
    main()
