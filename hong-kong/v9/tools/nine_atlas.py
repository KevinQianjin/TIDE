"""Citywide nominal observability audit on synthetic public reference designs.

No fault list, telemetry, trial generator or private scenario is loaded. Each
hypothesis is placed singly. Rival strengths are continuous. Other fault
models or different nuisance assumptions can give different separability.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import json
import numpy as np
from nine_topology import ROOT, public, check, sha, LEVELS as AVAILABLE
from nine_contrast import LEVELS, SEPARATION, signatures, separation
from six_field import clean, panel
from model_field import MAX_FIELD
from seven_inverse import components
from receipts import canonical, digest

NOISE=(1.,1.5,2.)


def slices(groups,ids):
    order=ids[np.argsort(groups[ids],kind="stable")]
    split=np.r_[0,np.cumsum(np.bincount(groups[ids],minlength=int(groups.max())+1))]
    return order, split


def evaluate(kind,pct,order,pairs,lag,grade):
    n=(len(order)*pct+50)//100
    live=np.zeros(2*len(order),bool)
    live[pairs[order[:n]].ravel()]=True
    # Nominal healthy survey. A real design adjusts its bonus from actual
    # passive residuals. Neither incident answers nor a test panel are used.
    active=np.asarray(panel(live,np.zeros(len(live)),min(MAX_FIELD,int(live.sum()))),dtype=np.int32)
    check(np.all(live[active]) and np.unique(active).size==len(active),"Invalid design")
    h=clean(active)
    g=components()
    hidden,idx=slices(g,np.flatnonzero(~live))
    receivers,jdx=slices(g,active)
    seen=np.bincount(g[live],minlength=int(g.max())+1)
    first=len(hidden)
    whole=int(np.diff(idx)[seen==0].sum())
    dark=int(np.diff(idx)[np.diff(jdx)==0].sum())
    present=0
    contrasts=0
    nmat=np.zeros((len(NOISE),len(LEVELS),4),np.int64)
    nmat[:,:,3]=dark
    for c in np.flatnonzero((np.diff(idx)>0)&(np.diff(jdx)>0)):
        sites=hidden[idx[c]:idx[c+1]]
        rows=receivers[jdx[c]:jdx[c+1]]
        columns,lever=signatures(h,sites,rows,lag[rows],grade[rows],1.)
        flat=columns.reshape(len(sites),-1)
        healthy,rival,_=separation(flat@flat.T,lever)
        present+=len(sites)
        contrasts+=len(sites)*(len(sites)-1)
        check(np.all(rival<=healthy+1.e-10),"Impossible rival")
        for j,f in enumerate(NOISE):
            k=(SEPARATION*f)**2
            nmat[j,:,0]+=(rival>=k).sum(1)
            nmat[j,:,1]+=((rival<k)&(healthy>=k)).sum(1)
            nmat[j,:,2]+=(healthy<k).sum(1)
    check(dark+present==first==2*(len(pairs)-n),"Missed a hypothesis")
    check(np.all(nmat.sum(2)==first) and np.all(np.diff(nmat[:,:,0],axis=0)<=0),
          "Expected exhaustive and noise-monotone partition")
    return dict(kind=kind,pct=pct,missing=first,noResponder=whole,outsidePanel=dark-whole,rows=len(active),
                candidatesCompared=contrasts,counts=nmat.tolist(),
                panel=digest(active.astype("<i4").tobytes()))


def main():
    destination=ROOT/"evidence/v9/atlas"
    destination.mkdir(exist_ok=True,parents=True)
    d=public()
    pairs=d["pairs"]
    rng=np.random.default_rng(6421952)
    xy=d["mid"][pairs[:,0]]
    scattered=rng.permutation(len(pairs))
    v=np.array([.6,.8])
    cluster=np.argsort((xy-xy.mean(axis=0))@v+rng.normal(0.,150.,len(pairs)),kind="stable")
    u=rng.integers(256,size=(2*len(pairs),2))
    lag=(u[:,0]>=177).astype(int)+(u[:,0]>=238)
    grade=(58.+u[:,1]*43//256)/100.
    signature=sha(Path(__file__))
    rows=[]
    for kind,order in (("scattered",scattered),("corridor",cluster)):
        for pct in AVAILABLE:
            path=destination/(kind+"-"+str(pct)+".json")
            if path.is_file():
                hold=json.loads(path.read_bytes())
                check(hold["source"]==signature,"Changed study")
                doc=hold["data"]
                check(digest(canonical(doc))==hold["digest"],"Corrupt result")
            else:
                doc=evaluate(kind,pct,order,pairs,lag,grade)
                hold=dict(source=signature,digest=digest(canonical(doc)),data=doc)
                with path.open("x",encoding="utf8") as f:
                    f.write(canonical(hold)+"\n")
            rows.append(doc)
            print(kind,pct,doc['missing'],doc["noResponder"],doc['counts'][0][-1],flush=True)
    summary={}
    for kind in ("scattered","corridor","all"):
        ss=[q for q in rows if kind=="all" or q["kind"]==kind]
        target=sum(q["missing"] for q in ss)
        count=np.sum([q["counts"] for q in ss],axis=0)
        summary[kind]=dict(hypotheses=target,compared=sum(q["candidatesCompared"] for q in ss),
            noResponder=sum(q["noResponder"] for q in ss),outsidePanel=sum(q["outsidePanel"] for q in ss),
            counts=count.tolist(),fractions=(count/target).round(8).tolist())
    report=dict(scenarios=len(rows),nominalSeparation=SEPARATION,noise=list(NOISE),levels=list(LEVELS),
            classes=["separated","detectableAmbiguous","weakOrZero","noActivePath"],
            scope="One healthy design per case; single-source nominal contrasts at grade and delay. "
                  "No gain drift or simultaneous faults. These are not probabilities or diagnoses.",
            summary=summary,designs=rows)
    (ROOT/"reports/v9/atlas.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
