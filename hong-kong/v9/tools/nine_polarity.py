"""Counterfactual commissioning design on synthetic masks only.

Change the sign of all commands in an entire connected component together.
The same healthy linear solve, peak magnitude, per-epoch Euclidean energy,
absolute dose and actuator work are conserved. No readings, pump states,
fault labels or test schedules are consumed. Nothing invokes the observer.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from nine_atlas import (ROOT,NOISE,LEVELS,AVAILABLE,SEPARATION,public,check,sha,components,
                         slices,clean,panel,MAX_FIELD,signatures,separation)
from six_field import wet,polarities
from graph_ops import solve
from nine_stages import PUBLIC,read,export


def evaluate_sign(ref,sites,rows,lag,grade):
    a,lever=signatures(ref,sites,rows,lag,grade,1.)
    a=a.reshape(len(a),-1)
    _,margin,_=separation(a @ a.T,lever)
    return margin[None,:,:]>=(np.asarray(NOISE)[:,None,None]*SEPARATION)**2


def choose_sign(h,rev,sites,rows):
    # Fixed public proxy. Design never receives the independent scoring lag
    # vector or gain scores, nor a target, level, rain, noise or failure mode.
    z=np.zeros(len(rows),dtype=int)
    m=np.full(len(rows),.79)
    scores=[int(evaluate_sign(u,sites,rows,z,m).sum()) for u in (h,rev)]
    return scores[1]>scores[0]


def verify_budget(active,h,flips):
    p=wet()
    nodes,sign=polarities(active,p)
    raw=np.zeros(len(h))
    raw[nodes]=sign*p["drive"][nodes]
    rawhead=solve(raw,p)
    group=p["component"]
    div=np.ones(int(group.max())+1)
    np.maximum.at(div,group,abs(rawhead)/1.2)
    base=raw/div[group]
    direction=np.where(flips[group],-1.,1.)
    alt=base*direction
    heads=solve(alt,p)
    y=h[:,0]
    required=np.array([1.,-1.,1.])
    check(np.array_equal(np.abs(base),np.abs(alt)) and np.array_equal(h,y[:,None]*required),
          "Different per-actuator dose")
    err=float(abs(heads-y*direction).max())
    check(err<1.e-9 and abs(heads).max()<=1.2+1.e-10,"Nonlinear command or exceeded head limit")
    check(np.allclose(alt*heads,base*y,rtol=1.e-9,atol=1.e-10),"Different public mechanical work")
    return err


def evaluate(kind,pct,order,pairs,lag,grade,atlas):
    n=(len(order)*pct+50)//100
    live=np.zeros(2*len(order),bool)
    live[pairs[order[:n]].ravel()]=True
    active=np.asarray(panel(live,np.zeros(len(live)),min(MAX_FIELD,int(live.sum()))),dtype=np.int32)
    check(len(active)==atlas["rows"] and live[active].all(),"Unavailable panel")
    h=clean(active)
    reverse=-h
    group=components()
    src,si=slices(group,np.flatnonzero(~live))
    dst,di=slices(group,active)
    flips=np.zeros(int(group.max())+1,dtype=bool)
    tests=np.flatnonzero((np.diff(si)>0)&(np.diff(di)>0))
    counts=np.zeros((5,len(NOISE),len(LEVELS)),dtype=np.int64)
    changed=0
    for c in tests:
        sites=src[si[c]:si[c+1]]
        rows=dst[di[c]:di[c+1]]
        flips[c]=choose_sign(h,reverse,sites,rows)
        a,b=(evaluate_sign(r,sites,rows,lag[rows],grade[rows]) for r in (h,reverse))
        x=a.sum(2)
        y=b.sum(2)
        if flips[c]:
            changed+=int(np.count_nonzero(a!=b))
        counts[0]+=x
        counts[1]+=y if flips[c] else x
        counts[2]+=y if y.sum()>x.sum() else x
        counts[3]+=(a|b).sum(2)
        counts[4]+=y
    error=verify_budget(active,h,flips)
    check(np.array_equal(counts[0],np.asarray(atlas["counts"])[:,:,0]),"Nominal baseline changed")
    check(counts[2].sum()>=max(counts[1].sum(),counts[0].sum()) and
          (counts[3]>=counts).all(),"Invalid sign bound")
    return dict(kind=kind,pct=pct,ports=len(active),groups=len(tests),switched=int(flips.sum()),
                changed=changed,maxError=error,hidden=len(src),counts=counts.tolist())


def main():
    d=public()
    pairs=d["pairs"]
    xy=d["mid"][pairs[:,0]]
    rng=np.random.default_rng(6421952)
    scattered=rng.permutation(len(pairs))
    v=np.array([.6,.8])
    corridor=np.argsort((xy-xy.mean(axis=0))@v+rng.normal(0.,150.,len(pairs)),kind="stable")
    u=rng.integers(256,size=(2*len(pairs),2))
    lag=(u[:,0]>=177).astype(int)+(u[:,0]>=238)
    grade=(58.+u[:,1]*43//256)/100.
    origin=PUBLIC/"atlas.json"
    design={(r["kind"],r["pct"]):r for r in read(origin)["designs"]}
    source=sha(Path(__file__))
    rows=[]
    folder=ROOT/"evidence/v9/sign"
    folder.mkdir(exist_ok=True,parents=True)
    for kind,order in (("scattered",scattered),("corridor",corridor)):
        for pct in AVAILABLE:
            path=folder/f"{kind}-{pct}.json"
            if not path.exists():
                result=evaluate(kind,pct,order,pairs,lag,grade,design[kind,pct])
                export(path,dict(program=source,atlas=sha(origin),value=result))
            held=read(path)
            check(held["program"]==source and held["atlas"]==sha(origin),"Input mismatch")
            rows.append(held["value"])
            print(kind,pct,rows[-1]["switched"],flush=True)
    comparison={}
    for tag in ("all","scattered","corridor"):
        batch=[x for x in rows if x["kind"]==tag or tag=="all"]
        n=sum(r["hidden"] for r in batch)
        matrix=np.sum([x["counts"] for x in batch],axis=0)
        totals=matrix.sum((1,2))
        den=n*len(NOISE)*len(LEVELS)
        levels=matrix.sum(1)
        comparison[tag]=dict(hypotheses=den,resolvable=totals.tolist(),byLevel=levels.tolist(),
                             gainPP=(100*(totals-totals[0])/den).round(7).tolist(),
                             gainByLevelPP=(100*(levels-levels[0])/(n*len(NOISE))).round(7).tolist())
    check(len(rows)==len(design)==18,"Incompleteness")
    doc=dict(levels=LEVELS,noise=NOISE,scope="Fixed panel and three signed epochs. Every missing site "
       "is tested as a single hypothetical source. Separation from a continuous rival is a design metric. "
       "Not a recovered fault or a change in the deployed commissioning programme.",
       order=["reference","publicNominalChoice","perfectLagGradePerGroup","perSitePerLevelOracle","alwaysReverse"],
       maxError=max(x["maxError"] for x in rows),componentDesigns=sum(x["groups"] for x in rows),
       switched=sum(x["switched"] for x in rows),comparison=comparison,rawReadings=0,
       addedActions=0,source=source,atlas=sha(origin))
    export(PUBLIC/"polarity.json",doc)
    print(comparison["all"]["resolvable"],comparison["all"]["gainPP"])


if __name__=="__main__":
    main()
