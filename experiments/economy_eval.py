"""Independent, exact-set evaluation with the original physical observation port.

All visits are counted, including district, controls, repeats and withdrawals.
Only the surface visualisation and post-decision forecasts are omitted here.
Use economy_service.py for complete dispatch trials on the original fixtures.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import sys
import time
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from precision_eval import (HOLDOUT, ROOT, Diagnosis, plant, scenario, wilson, ObservationPort,
                            CAP, COST, FIXED, CREDITS, START, LIMIT, SECONDS, PAIRS, N,
                            District, encode_reading, THRESHOLD, REGULATED)
from harbour.flood.economy import Acquisition, Limited
from harbour.flood.metered import PulsedPlant
from harbour.flood.manifold import programme

NEW = 163591207
SIZES = {"light":20000, "regular":2048, "mixed":1024, "clear":512, "onePercent":512}
FILES = ("app/harbour/flood/economy.py", "app/harbour/flood/manifold.py",
         "app/harbour/flood/metered.py","app/harbour/flood/blind.py",
         "app/harbour/flood/drawdown.py","app/harbour/flood/precision.json",
         "app/harbour/flood/precision.py","app/harbour/flood/plant.py",
         "app/harbour/flood/dispatch.py","app/harbour/flood/hydro.py",
         "experiments/service.py","experiments/precision_eval.py")


def fingerprint():
    return {p:sha256((ROOT/p).read_bytes()).hexdigest() for p in FILES}


class Headless:
    def _project(self):
        pass


class PulseOnly(Headless, Acquisition):
    pass


class Budgeted(Headless, Limited):
    pass


class StandardOnly(PulseOnly):
    pulsed = False


ALGORITHMS = {"previous":Diagnosis, "ordinary":StandardOnly, "pulsed":PulseOnly, "limited":Budgeted}


def execute(observer, port):
    while visit := observer.choose():
        data = encode_reading(visit,port.measure(visit))
        assert len(data) == (57 if visit.district else 3) and all(type(v) is int for v in data)
        y = [v/10. for v in data]
        if visit.district:
            y = District([y[k:k+12] for k in range(0,36,12)], y[36:39],
                         [y[k:k+3] for k in range(39,57,3)])
        observer.accept(visit, y)
    return observer


def score(agent, case, group, i, label):
    truth = {j:v for j,v in case.points}
    path = agent.log
    seen = {q["site"] for q in path[1:]}
    assert path[0]["site"] == -1 and len(path) <= CAP
    assert agent.spent == FIXED + COST*(len(path)-1) <= CREDITS
    assert agent.at-START == SECONDS*len(path) <= LIMIT and agent.counts.max() <= 3
    assert len(path) == agent.counts.sum()+1
    supported = agent.resolved
    if supported:
        assert agent.consistent and agent.confidence >= THRESHOLD
        assert set(agent.points) <= seen and any(set(p) <= seen for p in PAIRS)
        assert len(agent.points)==N or seen-set(agent.points)
        if label in ("pulsed","limited","ordinary"):
            assert agent.fine.missed(agent.points) <= .005
    hits = len(set(agent.points) & set(truth)) if supported else 0
    return dict(group=group,i=i,model=label,count=len(truth),minimum=min(truth.values(),default=0),
                truth=" ".join(f"{k}/{v}" for k,v in truth.items()),
                estimated=" ".join(map(str,agent.points)),
                status=agent.status, abstain=int(not supported),
                exact=int(supported and agent.points==sorted(truth)), hits=hits,
                visits=len(path), local=len(path)-1, distinct=len(seen),
                credits=agent.spent/10., confidence=round(agent.confidence,10),
                regulated=sum(r.get("mode")==REGULATED for r in path),
                path=" ".join(f"{r['site']}{'r' if r.get('mode')==REGULATED else 's'}" for r in path[1:]))


def replay(key):
    group,i,versions = key
    weather,case,seed = scenario(HOLDOUT if group=="replay" else NEW, "light" if group=="replay" else group, i)
    world = plant(weather,case)
    special = PulsedPlant(world.cases, world.pipes, None, world.boundary)
    records=[]
    for v in versions:
        obs = ALGORITHMS[v]()
        port = ObservationPort(world if v in ("previous","ordinary") else special,seed)
        execute(obs,port)
        records.append(score(obs,case,group,i,v))
    return records


def metrics(rows):
    n = len(rows)
    exact = sum(r["exact"] for r in rows)
    abstain = sum(r["abstain"] for r in rows)
    visits = np.array([r["visits"] for r in rows])
    avg = float(visits.mean())
    ci = 1.95996398454*float(visits.std(ddof=1))/math.sqrt(n)
    return dict(n=n, exact=exact, rate=round(exact/n,7), wilson95=wilson(exact,n),
                abstain=abstain, wrong=n-exact-abstain, visits=int(visits.sum()),
                mean=round(avg,7), mean95=[round(avg-ci,7),round(avg+ci,7)],
                max=int(visits.max()), checksAll=sum(r["distinct"]==N for r in rows),
                meanCost=round(sum(r["credits"] for r in rows)/n,7),
                confirmedMean=round(sum(r["visits"] for r in rows if not r["abstain"])/(n-abstain),7) if n>abstain else None,
                earlyUnresolved=sum(r["visits"]<CAP and r["abstain"] for r in rows))


def grouped(rows):
    result = metrics(rows)
    if rows[0]["group"] in ("light","replay"):
        for key, bins in (("minimum",[(1,4),(5,9),(10,14),(15,34)]),
                          ("count",[(1,1),(2,2),(3,3),(4,12)]+[(n,n) for n in range(4,13)])):
            result[key] = {f"{a}-{b}": metrics([r for r in rows if a<=r[key]<=b]) for a,b in bins}
    return result


def bounds(rows):
    # Evaluator-only oracles. An exact answer requires a visit to each
    # actual site, a normal control unless all are blocked, and the district.
    k = np.array([r["count"] for r in rows])
    lower = 1+k+(k<N)
    n = len(k)
    def floor(array):
        errors = len(array)//10
        return int(np.sort(array)[:len(array)-errors].sum()) + 3*errors
    stratified = sum(floor(lower[k.clip(max=4)==j]) for j in range(1,5))
    saved = np.r_[0,np.cumsum(np.sort(lower-3)[::-1])]
    need = np.searchsorted(saved, int(lower.sum()-5*n))
    return dict(perfectMean=float(lower.mean()), if90PctByCountMinThree=stratified/n,
                atLeastFailuresIfFiveMinThree=int(need), idealAt90MinThree=floor(lower)/n)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers",type=int,default=6,choices=range(1,13))
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    out = dict(seed=NEW, oldSeed=HOLDOUT, synthetic=True, files=fingerprint(),
               additionalDistrictFeedM3=float(sum(programme(i).sum() for i in range(N))),
               extraDistrictSwitches=len(PAIRS), sampleSeconds=[3,6,10],
               alternative="Pulsed district fixture required for pulsed and limited",
               coefficients=Limited.coefficients, standardCredits=51.2)
    t=time.perf_counter()
    all_rows=[]
    with ProcessPoolExecutor(args.workers) as pool:
        for group,n in {"replay":2400, **SIZES}.items():
            versions=tuple(ALGORITHMS) if group in ("replay","light") else ("pulsed","limited")
            buckets={v:[] for v in versions}
            for i,batch in enumerate(pool.map(replay, ((group,i,versions) for i in range(n)), chunksize=8)):
                for r in batch:
                    buckets[r["model"]].append(r)
                all_rows.extend(batch)
                if (i+1)%1024==0:
                    print(group,i+1,round(time.perf_counter()-t,1),flush=True)
            if group=="replay":
                with (ROOT/"reports/precision-blind.csv").open(encoding="utf8",newline="") as f:
                    prior=[r for r in csv.DictReader(f) if r["group"]=="light"]
                for r,a in zip(prior,buckets["previous"],strict=True):
                    assert all(r[k]==str(a[k]) for k in ("truth","estimated","path","exact","visits"))
            out[group]={v:grouped(rows) for v,rows in buckets.items()}
            if group in ("light","replay"):
                out[group]["bounds"]=bounds(buckets["pulsed"])
            for v in versions:
                r=out[group][v]
                print(group,v,r["exact"],n,r["mean"],r["abstain"],flush=True)
    assert fingerprint()==out["files"]
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=list(all_rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(all_rows)
    for ext,body in (("csv",buf.getvalue()), ("json",json.dumps(out,indent=2)+"\n")):
        path=ROOT/"reports"/f"economy-holdout.{ext}"
        if args.write:
            path.write_bytes(body.encode())
        assert path.read_bytes()==body.encode()


if __name__=="__main__":
    main()
