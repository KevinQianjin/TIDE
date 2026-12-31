"""Review repeated identifiers across disconnected public drainage components.

Compute a hypothetical reachability envelope on groups of component IDs.
Never synthesise an edge, assume a real connection or emit link-level data.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from collections import defaultdict,Counter
from itertools import combinations,product
from math import floor,dist
import numpy as np
import gzip
import json
from nine_topology import ROOT,public,partition,outage,LEVELS,check,sha
from nine_stages import PUBLIC,read,export


def exposure(d,labels):
    g=labels[d["component"][d["a"]]]
    g=np.unique(g,return_inverse=True)[1].ravel().astype(np.int64)
    n=len(d["pairs"])
    sizes=np.bincount(g)
    keys=np.unique(g[d["pairs"].ravel()]*n+np.arange(n).repeat(2))
    devices=np.bincount(keys//n)
    check(np.all((devices<=sizes)&(sizes<=2*devices)),"Device counts")
    silent=[]
    den=[]
    for pct in LEVELS:
        k=(n*pct+50)//100
        silent.append(float(sizes @ outage(n,k,int(devices.max()))[devices-1])/len(g))
        den.append(n-k)
    return dict(components=len(sizes),singleDevice=int((devices==1).sum()),
                weightedDark=float(np.average(silent,weights=den)))


def nearby(d,blank,size=.35):
    index=defaultdict(list)
    for i,(x,y) in enumerate(d["node"]):
        index[floor(x/size),floor(y/size)].append(i)
    sites=set()
    for i in blank:
        x,y=(floor(v/size) for v in d["node"][i])
        for dx,dy in product((-1,0,1),repeat=2):
            for j in index.get((x+dx,y+dy),()):
                if d["component"][i]!=d["component"][j] and dist(d["node"][i],d["node"][j])<=size:
                    sites.add(tuple(sorted((i,j))))
    return sites


def study():
    d=public()
    base=read(PUBLIC/"topology.json")
    for name,h in base["publicFiles"].items():
        check(h==sha(ROOT/"data/city"/name),"Public geometry changed")
    with gzip.open(ROOT/"data/city/drain.json.gz","rb") as f:
        terrain=json.load(f)
    byname=defaultdict(list)
    g=d["component"]
    kinds=defaultdict(set)
    for k,row in enumerate(terrain["nodes"]):
        byname[row[2]].append(k)
    for r in terrain["links"]:
        for i in (r["a"],r["b"]):
            kinds[i].add(r["k"])
    blank=byname.pop("")
    unlabelled=nearby(d,blank)
    ids={k:v for k,v in byname.items() if len(v)>1}
    cases=[v for v in ids.values() if len(set(g[v]))>1]
    repeated={(i,j):dist(d["node"][i],d["node"][j]) for v in cases
              for i,j in combinations(v,2) if g[i]!=g[j]}
    check(len(ids)==base["hydraulics"]["reusedIDs"] and
          len(unlabelled)==base["hydraulics"]["nearbyUnlabelledPairs"],"Review mismatch")
    n=base["components"]
    baseline=exposure(d,np.arange(n))
    stress=[]
    pairsForCheck=set()
    for threshold in (.35,1.,5.,25.,None):
        linked={pair for pair,r in repeated.items() if threshold is None or r<=threshold}
        pairs=linked|unlabelled
        check(pairsForCheck<=pairs,"Non-monotone review")
        pairsForCheck=pairs
        a,b=map(np.array,zip(*sorted(pairs)))
        labels=partition(g[a],g[b],n)
        envelope=exposure(d,labels)
        gain=100*(baseline["weightedDark"]-envelope["weightedDark"])
        check(gain>=-1.e-9 and (not stress or gain>=stress[-1]["structuralPP"]-1.e-9),"Envelope")
        stress.append(dict(repeatedDistanceM=threshold,repeatedPairs=len(linked),
            closeIDMissing=len(unlabelled),reviewPairs=len(pairs),
            differentClassPairs=sum(kinds[i].isdisjoint(kinds[j]) for i,j in pairs),
            reviewComponents=len(set(g[a])|set(g[b])),structuralPP=gain,**envelope))
    return dict(reusedLabels=len(ids),crossGroupLabels=len(cases),crossGroupPairs=len(repeated),
                original=baseline,stress=stress,linksChanged=0,observationsAdded=0,
                scope="Post hoc grouping only. All rows also include candidate pairs with one blank ID "
                      "within 0.35 m. Null distance is an unrestricted stress test, not a proposed repair. "
                      "Exposure is weighted by missing links for uniform station loss and has no diagnosis credit.")


if __name__=="__main__":
    doc=study()
    export(PUBLIC/"gaps.json",doc)
    print(doc["crossGroupLabels"],doc["crossGroupPairs"])
    for row in doc["stress"]:
        print(row["repeatedDistanceM"],row["reviewPairs"],row["structuralPP"])
