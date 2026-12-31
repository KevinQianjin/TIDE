"""Offline factorization of public HK drainage response by connected component.

Each column groups at most one edge per connected component. This is the
Jacobian of the original commissioning operator with respect to a unit
dipole. No incident, observation or challenge appears in this build.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from eight_boot import MODELS, OUT, ROOT
import hashlib
import json
import numpy as np
import time
from six_field import wet, witness, clean, restrictions
from graph_ops import solve
from seven_inverse import components

def generate():
    time0=time.perf_counter()
    p=wet()
    a,b,G=p["a"],p["b"],p["conduct"]
    group=components()
    n=len(group)
    sizes=np.bincount(group)
    edges=np.argsort(group,kind="stable").astype("i4")
    bygroup=np.r_[0,np.cumsum(sizes)]
    order=np.argsort(edges).astype("i4")
    slot=(order-bygroup[group]).astype("i4")
    offset=np.r_[0,np.cumsum(sizes[group])].astype("i4")
    # Row is the source and column the measured link. Midpoint pressure
    # and signed head difference reconstruct all channels and interactions.
    table=np.empty((int(offset[-1]),2),"f4")
    diag=np.zeros(n)
    span=24
    source_index=np.repeat(np.arange(n,dtype="i4"),sizes[group].astype("i4"))
    observer_index=edges[bygroup[group[source_index]]+np.arange(len(source_index))-offset[source_index]]
    for first in range(0,sizes.max(),span):
        last=min(first+span,sizes.max())
        row=np.flatnonzero((slot>=first)&(slot<last))
        key=slot[row]-first
        command=np.zeros((len(p["order"]),last-first))
        command[a[row],key]+=G[row]
        command[b[row],key]-=G[row]
        field=solve(command,p)
        diag[row]=field[a[row],key]-field[b[row],key]
        lengths=sizes[group[row]]
        select=np.repeat(offset[row]-np.cumsum(lengths)+lengths,lengths)+np.arange(sum(lengths))
        j=observer_index[select]
        col=slot[source_index[select]]-first
        x=field[a[j],col]
        y=field[b[j],col]
        table[select,0]=(x+y)*0.5
        table[select,1]=x-y
        if first%(span*6)==0:
            print("block",first,len(row),round(time.perf_counter()-time0,2),flush=True)
    assert np.isfinite(table).all() and np.max(abs(diag-witness()[-1]))<2e-6
    dest=MODELS/"drain-response.npz"
    with dest.open("xb") as file:
        np.savez(file,edge=edges,slot=slot,begin=bygroup[group].astype("i4"),size=sizes[group].astype("i4"),
                 offset=offset,transfer=table,lever=diag)
    print("stored",dest,flush=True)
    return time.perf_counter()-time0

def validate():
    from eight_physics import operator, compare_forward, differential_check
    model=operator()
    rng=np.random.default_rng(173135381)
    row=0
    worst=0.
    derivative=0.
    tests=[]
    for j in range(24):
        measured=np.sort(rng.choice(len(components()), 1536, replace=False))
        count=1+j%8
        anchor=int(rng.choice(np.flatnonzero(model.size>20)))
        pool=model.edge[model.begin[anchor]:model.begin[anchor]+model.size[anchor]]
        sites=rng.choice(pool,count,replace=False) if j%2 else rng.choice(len(components()),count,replace=False)
        levels=rng.integers(1,101,count,dtype='i4').astype(float)
        if j%5==1:levels[0]=100.
        measured=np.union1d(measured,pool)
        ref=clean(measured)
        error=compare_forward(ref,measured,sites,levels)
        de=differential_check(ref,measured,sites,np.minimum(99.,levels))
        worst=max(error,worst)
        derivative=max(de,derivative)
        row+=len(measured)
        tests.append([count,len(measured),error,de])
    report=dict(channels=row, cases=len(tests), maxScaledError=worst, gradientRelativeError=derivative, tests=tests,
                sources=len(model.lever), responses=len(model.transfer),
                sha256=hashlib.sha256((MODELS/"drain-response.npz").read_bytes()).hexdigest())
    print(str(report)[:180],flush=True)
    assert worst<5e-4 and derivative<1e-5
    return report

if __name__=="__main__":
    import sys
    if "--check" in sys.argv:
        result=validate()
        dest=OUT/"operator.json"
        if dest.is_file():assert json.loads(dest.read_bytes())==result
        else:dest.write_text(json.dumps(result,indent=2)+"\n",encoding="utf8")
    else:print("Time",generate())
