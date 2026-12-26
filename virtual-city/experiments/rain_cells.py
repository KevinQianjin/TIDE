"""Spatial forcing checks for maps with 2, 3, 6 or 12 simultaneous rain cells.

For each sealed run, independently reconstruct the local boundary in scalar
math, replay its unmodified future from zero, then exchange the largest and
smallest rainfall peaks. Decisions never receive the authored site list.
"""
from __future__ import annotations
import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sys
import time

for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
import numpy as np
from harbour.flood.forecast import joint_error
from harbour.flood.hydro import A, XZ, N, HORIZON, Case, Pulse, rain_line, route
from harbour.flood.session import FloodSession
from harbour.flood.terrain import DT, streets

SEED=970413223
COUNTS=(2,3,6,12)
TRIALS=256


def rates(cells):
    # Independent per-inlet calculation, including simultaneous weak cells.
    return np.array([max(v*(.12+.88*math.exp(-math.dist(p,XZ[j])**2/8450))
                         for j,v in cells) for p in XZ[:N]])


def simulate(case,cells,at):
    k,v=cells[0]
    storm=Pulse(v,k,cells)
    local=rates(cells)
    delta=float(np.max(np.abs(storm.peak*storm.weights()-local)))
    assert delta<1e-10
    other,rate=cells[-1]
    refocused=Pulse(rate,other,cells[::-1])
    assert np.array_equal(storm.weights(),refocused.weights())
    assert storm.peak==refocused.peak
    rain=rain_line(storm,at+HORIZON)
    pipes=route((case,),rain,catchment=A*storm.weights())
    street=streets(pipes)
    volume=float(480*(local@A))
    assert abs(volume-pipes.catchment.sum()*rain.sum())<1e-9
    peak=float(street.series[at//DT:,0].max())*100
    bound=joint_error(pipes,street)[1]
    return local,volume,peak,bound,delta


def encoded(values):
    return "|".join(f"D{k+1:02d}={v}" for k,v in values)


def run(i):
    rng=np.random.default_rng([SEED,i])
    size=COUNTS[i%len(COUNTS)]
    loc=list(map(int,rng.choice(N,size,replace=False)))
    strength=list(map(int,rng.choice(146,size,replace=False)+35))
    cells=tuple(zip(loc,strength))
    a,b=strength.index(max(strength)),strength.index(min(strength))
    strength[a],strength[b]=strength[b],strength[a]
    moved=tuple(zip(loc,strength))
    n=int(rng.integers(2,N+1))
    losses=tuple((int(k),int(rng.integers(35,101))) for k in rng.choice(N,n,replace=False))
    case=Case.from_points(losses)
    storm=Pulse(cells[0][1],cells[0][0],cells)
    s=FloodSession(storm,case,int(rng.integers(2**32)))
    while s.pending:
        s.inspect()
    ok=s.agent.resolved
    chosen=s.agent.points
    at=s.agent.at
    s.predict()
    key=s.forecast.choice
    s.preview(key)
    assert s.validation is None
    s.execute(key)
    trial=s.validation
    exact=set(chosen)=={k for k,_ in losses}
    assert trial["matched"]==(exact if ok else None)
    local,volume,peak,first,dx=simulate(case,cells,at)
    other,shifted,changed,second,dy=simulate(case,moved,at)
    assert np.max(np.abs(local-other))>0
    error=abs(peak-100*trial["untreated"]["peak"])
    assert error<1e-9
    budget=max(first,second,trial["budget"])
    assert budget<1e-8
    return dict(i=i,cells=size,centres=encoded(cells),swapped=encoded(moved),faults=n,
                truth=encoded(case.points),guess="|".join(f"D{k+1:02d}" for k in chosen),
                status=("exact" if exact else "wrong") if ok else "abstain",
                visits=len(s.agent.log),credits=s.agent.spent/10,at=at,action=key,
                rainErrorMmH=float(f"{max(dx,dy):.7g}"),inputM3=round(volume,8),
                swappedInputM3=round(shifted,8),peakCm=round(peak,8),
                swappedPeakCm=round(changed,8),peakShiftCm=round(abs(changed-peak),8),
                restartErrorCm=float(f"{error:.7g}"),actualCm=round(100*trial["actual"]["peak"],8),
                forecastErrorCm=round(100*trial["error"],8),budget=float(f"{budget:.7g}"))


def summary(rows):
    def aggregate(batch):
        def mean(k):
            return math.fsum(r[k] for r in batch)/len(batch)
        return dict(n=len(batch),exact=sum(r["status"]=="exact" for r in batch),
                    wrong=sum(r["status"]=="wrong" for r in batch),
                    abstain=sum(r["status"]=="abstain" for r in batch),
                    visits=mean("visits"),credits=mean("credits"),
                    forecastMaeCm=mean("forecastErrorCm"),
                    meanAbsolutePeakShiftCm=mean("peakShiftCm"),
                    changedByAtLeast1cm=sum(r["peakShiftCm"]>=1 for r in batch),
                    maxForcingErrorMmH=max(r["rainErrorMmH"] for r in batch),
                    maxBudgetFraction=max(r["budget"] for r in batch),
                    maxRestartErrorCm=max(r["restartErrorCm"] for r in batch))
    return dict(seed=SEED,synthetic=True,all=aggregate(rows),
                byCells={str(c):aggregate([r for r in rows if r["cells"]==c]) for c in COUNTS})


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--workers",type=int,choices=range(1,5),default=2)
    parser.add_argument("--release",action="store_true")
    parser.add_argument("--quick",action="store_true")
    args=parser.parse_args()
    if args.release and args.quick:
        raise SystemExit("Quick checks must not replace evidence.")
    start=time.perf_counter()
    rows=[]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for row in pool.map(run,range(8 if args.quick else TRIALS)):
            rows.append(row)
            if len(rows)%32==0:
                print(len(rows),"combined trials",round(time.perf_counter()-start,1),"s",flush=True)
    report=summary(rows)
    print(report["all"])
    f=io.StringIO()
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    for name,body in (("rain-cell-trials.csv",f.getvalue()),("rain-cell-results.json",
                json.dumps(report,indent=2,allow_nan=False)+"\n")):
        target=ROOT/"reports"/name
        data=body.encode("utf-8")
        print(name,hashlib.sha256(data).hexdigest())
        if args.release:
            target.write_bytes(data)
        elif not args.quick and data!=target.read_bytes():
            raise SystemExit("Changed results in "+name)


if __name__=="__main__":
    main()
