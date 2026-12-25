"""Paired, fully enumerated evaluation of the port district. No use of hidden IDs in planning."""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import sys
import time
from concurrent.futures import ProcessPoolExecutor
for key in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
from harbour.agent import Observer, LOSS, RISK_LIMIT, norm
from harbour.hydraulics import CASES, STANDARD, PROBES, ACTIONS, EXTRA, catalog, build
from bbx.metrics import expected_calibration_error
from functools import lru_cache

@lru_cache(2)
def source(shift):
    return build(friction_factor=.026,demand_scale=1.025) if shift else catalog()

def choose(agent,mode,seed):
    if mode=="random": return int(np.random.default_rng((seed,agent.count,710)).integers(len(STANDARD)))
    if mode=="fixed": return agent.count%len(STANDARD)
    if mode=="portable" and agent.assessment()['ambiguous'] and not any(agent.counts[list(EXTRA)]):
        return EXTRA[0]
    return agent.rank("adaptive" if mode in ("portable","no_monitor") else mode,random_seed=seed)[0]["probe"]


def joint_nll(active,k,raw):
    """Negative log predictive density *before* the update, in noise units."""
    old=active.belief._log_weights
    dev=(active.public.grid[:,k]-raw)/active.sigma
    ll=-.5*np.einsum("ij,ij->i",dev,dev)
    return 1.5*math.log(2.*math.pi)+norm(old)[1]-norm(old+ll)[1]

def marginal_pit(probabilities,means,sigma,observation):
    """Probability integral transform for each of the three noisy channels."""
    ii=np.flatnonzero(probabilities>1e-16)
    z=(means[ii]-observation)/(sigma*math.sqrt(2.))
    cdf=np.fromiter((.5*math.erfc(float(v)) for v in z.ravel()),dtype=float,count=z.size)
    return probabilities[ii] @ cdf.reshape(len(ii),3)

def holdout(agent,truth,unseen,seed,world):
    # Independent final noise on EVERY station, shared by index across policies.
    # Selection of the first unvisited station is made without seeing this draw.
    k=unseen[0]
    noise=np.random.default_rng((seed,world,29831)).standard_normal((len(STANDARD),3))
    x=truth.grid[world,k]+noise[k]*agent.sigma
    p=marginal_pit(agent.weights,agent.public.grid[:,k],agent.sigma,x)
    inside=(p>=.05)&(p<=.95)
    return dict(held=k,heldNLL=joint_nll(agent,k,x),
                pitP=float(p[0]),pitQ=float(p[1]),pitD=float(p[2]),
                coverP=int(inside[0]),coverQ=int(inside[1]),coverD=int(inside[2]))

def trial(args):
    scenario,mode,seed,i,noise,shift=args
    m=catalog()
    actual=source(shift)
    active=Observer(noise,monitor=mode!="no_monitor")
    rng=np.random.default_rng((seed,i,169))
    eps=rng.standard_normal((8,3))*active.sigma
    change_at=(2,3,4,5)[(seed+i)%4]
    j=i
    if scenario=="change":
        possible=[x for x,c in enumerate(CASES) if c.key!=CASES[i].key and c.load==CASES[i].load]
        j=int(np.random.default_rng((seed,i,54)).choice(possible))
    observed=not np.allclose(m.grid[i,:12],m.grid[j,:12],rtol=0,atol=1.e-7)
    cost=0.
    detects=0
    early=0
    recovered=0
    solved=9
    stops=0
    stoploss=None
    stopcost=None
    stopright=None
    portable=0
    row=dict(scenario=scenario,mode=mode,seed=seed,world=i,final=j,noise=noise,shift=shift)
    predictive_loss=0.
    path=[]
    for t in range(1,9):
        target=j if t>change_at else i
        k=choose(active,mode,seed*10000+i)
        path.append(k)
        cost+=PROBES[k].cost
        portable+=int(k in EXTRA)
        raw=actual.grid[target,k]+eps[t-1]
        predictive_loss+=joint_nll(active,k,raw)
        notify=active.update(k,raw)
        if notify:
            if t<=change_at: early=1
            elif not detects: detects=t
        w=active.weights
        by_action=w@m.locations
        best=int(by_action.argmax())
        confidence=float(by_action[best])
        right=ACTIONS[best]==CASES[target].key
        eqmass=float(w[m.class_of==m.class_of[target]].sum())
        if eqmass>=.9 and solved==9: solved=t
        if detects and not recovered and eqmass>=.9: recovered=t
        if stops==0 and (confidence>=1-RISK_LIMIT or t==8):
            stops=t
            stopcost=cost
            stopright=int(right)
            stoploss=cost+(0 if right else LOSS)
        if t in (2,4,8):
            row["acc"+str(t)]=int(right)
            row["resolved"+str(t)]=int(eqmass>=.9)
        if t==8:
            row.update(confidence=confidence,correct=int(right),classMass=eqmass,
                       logloss=float(-np.log(max(by_action[ACTIONS.index(CASES[j].key)],1.e-15))))
    # Unseen station predictions for this history, evaluated only in stationary runs.
    if scenario=="static":
        unseen=[p for p in STANDARD if p not in path]
        row.update(holdout(active,actual,unseen,seed,i))
        mu=w @ m.grid[:,unseen,:].reshape(len(w),-1)
        resid=mu.reshape(-1,3)-actual.grid[i,unseen]
        point=m.grid[int(np.argmax(w)),unseen]-actual.grid[i,unseen]
        row.update(rmseP=float(np.sqrt(np.mean(resid[:,0]**2))),
                   rmseQ=float(np.sqrt(np.mean(resid[:,1]**2))),
                   mapP=float(np.sqrt(np.mean(point[:,0]**2))),
                   mapQ=float(np.sqrt(np.mean(point[:,1]**2))))
    row.update(seqNLL=predictive_loss/8.,path="-".join(map(str,path)),visits=solved,cost=cost,stop=stops,stopCost=stopcost,stopLoss=stoploss,
               stopCorrect=stopright,changeAt=change_at,observable=int(observed),early=early,portable=portable,
               detection=detects,recovery=recovered,detected=int(detects!=0),recovered=int(recovered!=0),
               latency=detects-change_at if detects else -1,recoveryTime=recovered-detects if recovered else -1,
               alarm=int(early or detects>0))
    return row

def summarize(rows):
    out=[]
    ds={}
    for r in rows:
        ds.setdefault((r["scenario"],r["mode"],r["noise"],r["shift"]),[]).append(r)
    for (scenario,mode,noise,shift),group in ds.items():
        n=len(group)
        d=dict(scenario=scenario,mode=mode,noise=noise,shift=shift,n=n)
        def vals(key): return np.array([x[key] for x in group])
        for key in ("acc2","acc4","acc8","resolved2","resolved4","resolved8","visits","stopCorrect","stop","cost",
                    "stopCost","stopLoss","logloss","seqNLL","detected","recovered","alarm","early","portable","confidence"):
            d[key]=round(float(vals(key).mean()),7)
        if scenario=="static":
            for key in ("rmseP","rmseQ","mapP","mapQ","heldNLL","coverP","coverQ","coverD"):
                d[key]=round(float(vals(key).mean()),7)
            d["pitBins"]={tag:np.histogram(vals(tag),bins=np.linspace(0.,1.,11))[0].tolist() for tag in ("pitP","pitQ","pitD")}
        d["ece"]=round(expected_calibration_error(vals("confidence"),vals("correct")),7)
        for key in ("detected","recovered","alarm","observable","acc8"):
            d[key+"N"]=int(vals(key).sum())
        for key in ("latency","recoveryTime"):
            v=vals(key)
            d[key]=float(v[v>=0].mean()) if np.any(v>=0) else None
        d["earlyStop"]=float((vals("stop")<8).mean())
        out.append(d)
    return out,ds

def contrasts(ds,draws=2000):
    # Bootstrap complete world clusters, preserving all seeds and the comparison pair.
    rng=np.random.default_rng(190)
    fields=("acc8","visits","stopLoss","acc4","resolved8")
    out=[]
    ref=ds["static","adaptive",1.,False]
    for mode in ("random","fixed","eig","value","horizon","portable"):
        other=ds.get(("static",mode,1.,False))
        if not other: continue
        idx=rng.integers(len(CASES),size=(draws,len(CASES)))
        for key in fields:
            match={(r["seed"],r["world"]):r[key] for r in other}
            delta=[r[key]-match[r["seed"],r["world"]] for r in ref if (r["seed"],r["world"]) in match]
            x=np.asarray(delta).reshape(-1,len(CASES)).mean(0)
            lo,hi=np.quantile(x[idx].mean(1),[.025,.975])
            out.append(dict(metric=key,reference="adaptive",other=mode,mean=float(x.mean()),lo=float(lo),hi=float(hi),n=len(delta)))
    return out

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--seeds",type=int,default=8)
    parser.add_argument("--workers",type=int,default=4)
    parser.add_argument("--quick",action="store_true")
    parser.add_argument("--publish",action="store_true",help="Update the bundled benchmark (eight seeds only)")
    args=parser.parse_args()
    if args.publish and (args.quick or args.seeds!=8):
        parser.error("Release benchmark requires eight seeds and the full suite")
    if args.workers<1: parser.error("Expected positive workers")
    if args.seeds<1: parser.error("Expected positive seeds")
    start=time.perf_counter()
    out=ROOT/"reports" if args.publish else ROOT/".work"/"replication"
    out.mkdir(parents=True,exist_ok=True)
    prefix="smoke" if args.quick else "district"
    tasks=[]
    for mode in ("adaptive","random","fixed","eig","value","horizon","portable"):
        # All primary static arms use the same complete pairs.
        count=1 if args.quick else args.seeds
        if args.quick and mode=="horizon":continue
        tasks.extend(("static",mode,s,i,1.,False) for s in range(count) for i in range(len(CASES)))
    if not args.quick:
        for mode in ("adaptive","eig","random","no_monitor","portable"):
            tasks.extend(("change",mode,s,i,1.,False) for s in range(args.seeds) for i in range(len(CASES)))
        for mode in ("adaptive","random","eig"):
            for noise,shift in ((.5,False),(2.,False),(4.,False),(1.,True)):
                tasks.extend(("static",mode,s,i,noise,shift) for s in range(min(args.seeds,3)) for i in range(len(CASES)))
    print(f"Design: {len(tasks)} runs, {len(CASES)} worlds",flush=True)
    rows=[]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for r in pool.map(trial,tasks,chunksize=12):
            rows.append(r)
            if len(rows)%500==0:
                print(f"{len(rows)}/{len(tasks)}   {time.perf_counter()-start:.1f}s",flush=True)
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with open(out/(prefix+".csv"),"w",newline="",encoding="utf8") as f:
        writer=csv.DictWriter(f,fieldnames=keys)
        writer.writeheader()
        writer.writerows(rows)
    summary,ds=summarize(rows)
    result=dict(total=len(rows),seeds=args.seeds,worlds=len(CASES),classes=len(catalog().members),budget=8,
                groups=summary,contrast=contrasts(ds),threshold=RISK_LIMIT,loss=LOSS,
                schema=2,confidenceLevel=.90,pairedDraws=2000,holdoutSalt=29831,noiseSalt=169)
    (out/(prefix+".json")).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n","utf8",newline="\n")
    print(f"Complete in {time.perf_counter()-start:.2f} s")
if __name__=="__main__":
    main()
