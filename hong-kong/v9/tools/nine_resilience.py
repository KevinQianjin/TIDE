"""Independent failure-domain study. No test worlds, simulator or observer.

Keep each receiver at its original first link. Exchange only its second
lead, once per receiver. Distances are straight-line lower bounds, not
installation costs. No mask, station, geometry or reading in TIDE is edited.
"""
from pathlib import Path
from collections import defaultdict
import hashlib
import json
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from nine_topology import ROOT, public, check, outage, LEVELS

RADIUS = 100.
REPLICATES = 128


def counters(pairs, g, sizes):
    a,b = g[pairs.T]
    return sizes - np.bincount(a[a == b], minlength=len(sizes))


def locations(positions, pairs):
    return np.linalg.norm(positions[pairs[:,0]]-positions[pairs[:,1]],axis=1)


def swaps(pairs, g, positions):
    """Complete enumeration of useful exchanges under the two span rules.

    Each original and final lead is <= RADIUS. Thus anchors are <= 2R apart
    by the triangle inequality, and a 2R grid with 8 neighbours is sufficient.
    A pair cannot introduce a new within-component common failure.
    """
    x,y=positions[pairs[:,0]],positions[pairs[:,1]]
    dist=locations(positions,pairs)
    left,right=g[pairs.T]
    same=left==right
    boxes=defaultdict(list)
    for i,xy in enumerate(np.floor(x/(2.*RADIUS)).astype(int)):
        if dist[i] <= RADIUS:
            boxes[tuple(xy)].append(i)
    boxes={k:np.asarray(v,dtype=int) for k,v in boxes.items()}
    out=[]
    for (ix,iy),a in boxes.items():
        a=a[same[a]]
        if not len(a): continue
        b=np.concatenate([boxes[ix+i,iy+j] for i in (-1,0,1) for j in (-1,0,1)
                          if (ix+i,iy+j) in boxes])
        for start in range(0,len(a),32):
            q=a[start:start+32]
            u,v=np.nonzero((left[q,None]!=right[b]) & (right[q,None]!=left[b]) &
                           ((q[:,None]<b) | ~same[b]))
            i,j=q[u],b[v]
            s,t=dist[i],dist[j]
            first=np.linalg.norm(x[i]-y[j],axis=1)
            second=np.linalg.norm(x[j]-y[i],axis=1)
            valid=((first+second <= s+t) & (np.maximum(first,second)<=np.maximum(s,t)))
            strict=(first<=s)&(second<=t)
            if np.any(valid):
                out.append(np.stack([i[valid],j[valid],strict[valid].astype(int)],axis=1))
    return np.concatenate(out) if out else np.empty((0,3),int)


def risk(n, maxsize):
    k=np.array([(n*p+50)//100 for p in LEVELS])
    table=np.array([outage(n,q,maxsize) for q in k])
    weights=(n-k)/(n-k).sum()
    return k, table, weights


def optimise(pairs,g,sizes,positions,edges,strict):
    n=len(pairs)
    k,table,w=risk(n,int(sizes.max()))
    loss=w@table
    before=counters(pairs,g,sizes)
    groups=g[pairs[:,0]]
    same=groups==g[pairs[:,1]]
    candidates=edges[edges[:,2]==1] if strict else edges
    i,j=candidates[:,:2].T
    # Upper bound for one pass of admissible swaps, even allowing anchors
    # to be reused as partners and treating all touched duplicate leads as split.
    touched=np.unique(candidates[:,:2].ravel())
    touched=touched[same[touched]]
    cap=before+np.bincount(groups[touched],minlength=len(sizes))
    marginal=np.r_[loss[:-1]-loss[1:],0.]
    delta=(marginal[before-1]*sizes)[groups]*same
    order=np.lexsort((j,i,-(delta[i]+delta[j])))
    taken=np.zeros(n,bool)
    new=pairs.copy()
    for e in order:
        a,b=i[e],j[e]
        if taken[a] or taken[b]: continue
        new[a,1],new[b,1]=pairs[b,1],pairs[a,1]
        taken[[a,b]]=True
    after=counters(new,g,sizes)
    old=locations(positions,pairs)
    now=locations(positions,new)
    check(np.array_equal(np.sort(new.ravel()),np.arange(2*n)) and
          np.array_equal(new[:,0],pairs[:,0]),"Changed stations or coverage")
    check(np.all((after>=before)&(after<=cap)) and np.all(cap<=sizes),"Invalid component gains")
    check(now.sum()<=old.sum()+1.e-6 and (not strict or np.all(now<=old+1.e-9)),"Extra span")
    check(np.all(now[taken]<=RADIUS+1.e-9),"Nonlocal exchange")
    gain=lambda a: 100.*(table[:,before-1]-table[:,a-1])@sizes/sizes.sum()
    doc=dict(candidates=len(i),swaps=int(taken.sum()//2),gainedDomains=int((after-before).sum()),
             componentsWithGain=int((after>before).sum()),singleStationAfter=int((after==1).sum()),
             sumSpanChangeM=round(float(now.sum()-old.sum()),5),
             largestIncreaseM=round(float(np.max(now-old)),5),eligibleDuplications=len(touched),
             scatteredPP=gain(after).round(9).tolist(),weightedScatteredPP=round(float(w@gain(after)),9),
             optimisticForTheseSwapsPP=round(float(w@gain(cap)),9),
             simpleRelaxationPP=round(float(w@gain(sizes)),9),
             designHash=hashlib.sha256(new.astype("<i4").tobytes()).hexdigest())
    return new,doc


def corridor(pairs,layouts,g,sizes,positions):
    """Independent synthetic spatial failures. One rank tape per orientation.

    One public-only orientation per replicate, common geographic jitter and
    anchors in every arm. No calibration from a test pattern or from a fault.
    """
    rng=np.random.default_rng(503193)
    n=len(pairs)
    k,_,w=risk(n,int(sizes.max()))
    centers=positions[pairs[:,0]]
    centers=centers-centers.mean(axis=0)
    counts=np.empty((REPLICATES,len(layouts),len(k)))
    for r in range(REPLICATES):
        angle=rng.uniform(0,2*np.pi)
        z=centers@np.array([np.cos(angle),np.sin(angle)])+rng.normal(0.,150.,n)
        ranks=np.argsort(np.argsort(z,kind="stable"),kind="stable").repeat(2)
        for j,match in enumerate(layouts):
            first=np.full(len(sizes),n)
            np.minimum.at(first,g[match.ravel()],ranks)
            counts[r,j]=(first[:,None]>=k).T.astype(float)@sizes
        if r==0:
            for j,match in enumerate(layouts):
                for ix,q in enumerate(k):
                    direct=np.bincount(g[match.ravel()][ranks<q],minlength=len(sizes))
                    check(sizes[direct==0].sum()==counts[r,j,ix],"Rank cut differs from direct mask")
    check(np.all(counts<=2*(n-k)),"More dark than unresponsive links")
    conditional=counts/(2*(n-k))
    result=[]
    for j in range(1,len(layouts)):
        change=100.*(conditional[:,0]-conditional[:,j])
        point=change@w
        bs=point[rng.integers(len(point),size=(4096,len(point)))].mean(axis=1)
        result.append(dict(perLevelPP=change.mean(0).round(8).tolist(),weightedPP=round(float(point.mean()),8),
                      paired95PP=np.percentile(bs,[2.5,97.5]).round(8).tolist(),
                      worseOrientations=int((point<0).sum())))
    return result


def sanity():
    # Verify the exact edge set against all-pairs enumeration on synthetic layouts.
    rng=np.random.default_rng(73)
    for n in range(2,34):
        pairs=np.arange(2*n).reshape(n,2)
        x=rng.normal(size=(n,2))*180
        pos=np.stack([x,x+rng.normal(size=(n,2))*52],axis=1).reshape(-1,2)
        g=rng.integers(5,size=2*n)
        raw=locations(pos,pairs)
        want=set()
        for i in range(n):
            for j in range(i+1,n):
                a,b=g[pairs[i]]
                c,d=g[pairs[j]]
                if (a!=b and c!=d) or a==d or c==b or max(raw[i],raw[j])>RADIUS: continue
                p,q=locations(pos,np.array([[2*i,2*j+1],[2*j,2*i+1]]))
                if max(p,q)<=max(raw[i],raw[j]) and p+q<=raw[i]+raw[j]:
                    want.add((i,j,int(p<=raw[i] and q<=raw[j])))
        got={(min(i,j),max(i,j),v) for i,j,v in swaps(pairs,g,pos)}
        check(got==want,"Missing strict or pooled neighbours")


def main():
    sanity()
    d=public()
    groups=d["component"][d["a"]].astype(int)
    sizes=np.bincount(groups)
    pairs=d["pairs"]
    x=d["mid"]
    edges=swaps(pairs,groups,x)
    layouts=[pairs]
    design={}
    for key,strict in (("individual",True),("pooled",False)):
        plan,doc=optimise(pairs,groups,sizes,x,edges,strict)
        layouts.append(plan)
        design[key]=doc
    for label,stats in zip(design,corridor(pairs,layouts,groups,sizes,x),strict=True):
        design[label]["corridor"]=stats
    report=dict(regime="Alternative physical pairing only. Not a measured gain or available to the observer.",
                stations=len(pairs),maxEligibleMetres=RADIUS,levels=list(LEVELS),exhaustiveSmallGraphs=32,
                corridorReplicates=REPLICATES, fixedLinkMaskGain=0, layouts=design)
    print(json.dumps(report,indent=2))
    (ROOT/"reports/v9/resilience.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")


if __name__=="__main__":
    main()
