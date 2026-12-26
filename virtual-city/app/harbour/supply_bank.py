"""Public forward solutions for dispatch. A load selects a library, never a fault.
Each nonempty subset is included under *all* emitter sizes. The empty set occurs once.
"""
from __future__ import annotations
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import hashlib

import numpy as np
from . import hydraulics as h
from .mapped import Pattern, IMPACTS, SIZE

COUNT = 1 + (SIZE-1)*len(h.EMITTERS)
MASKS = np.r_[0, np.tile(np.arange(1,SIZE),len(h.EMITTERS))]
LEVELS = np.r_[-1,np.repeat(np.arange(len(h.EMITTERS)),SIZE-1)]


@dataclass(frozen=True, slots=True)
class NetworkCase(Pattern):
    def coeffs(self):
        return IMPACTS[self.mask]*h.EMITTERS[self.level]


def row(mask, level):
    if not 0 <= mask < SIZE or not 0 <= level < len(h.EMITTERS):
        raise ValueError("Bad supply settings")
    return 0 if not mask else (SIZE-1)*level+mask


def table(load):
    if load not in h.LOADS:
        raise ValueError("Choose a supported demand")
    return Path(__file__).with_name(f"supply-{round(load*100)}.npz")


def cases_for(load):
    return tuple(NetworkCase(int(i),load,max(0,int(k))) for i,k in zip(MASKS,LEVELS,strict=True))


def signature():
    return hashlib.sha256(Path(h.__file__).read_bytes()+Path(__file__).with_name("mapped.py").read_bytes()
                          +Path(__file__).read_bytes()).hexdigest()


def compute(cases):
    # Work in bounded batches, independent of the observations and the user's selection.
    head=np.empty((len(cases),h.N))
    flow=np.empty((len(cases),h.M))
    restricted=np.empty((len(cases),len(h.PROBES)))
    residual=0.
    worst=0
    for start in range(0,len(cases),8192):
        sl=slice(start,start+8192)
        batch=cases[sl]
        state=h.solve(batch)
        head[sl],flow[sl]=state.head,state.flow
        residual=max(residual,state.residual)
        worst=max(worst,state.iterations)
        for valve in sorted({p.valve for p in h.PROBES}):
            other=h.solve(batch,valve)
            for k,p in enumerate(h.PROBES):
                if p.valve==valve:
                    restricted[sl,k]=other.pressure[:,p.site]
    return dict(head=head,flow=flow,restricted=restricted,residual=residual,iterations=worst)


def build(load):
    values=compute(cases_for(load))
    np.savez_compressed(table(load),**values,load=load,signature=signature())
    print(table(load).name, COUNT, "worlds, worst residual", values["residual"], flush=True)


@lru_cache(1)
def catalog(load):
    path=table(load)
    cases=cases_for(load)
    raw=None
    if path.is_file():
        with np.load(path,allow_pickle=False) as z:
            if str(z["signature"])==signature() and float(z["load"])==load:
                raw={k:z[k] for k in ("head","flow","restricted","residual","iterations")}
    if raw is None:
        raw=compute(cases)
    impacts=IMPACTS[MASKS]
    head=raw["head"]
    height=head-h.HEIGHT[:-1]
    leaks=impacts*np.asarray(h.EMITTERS)[LEVELS,None]*np.sqrt(height)
    base=h.State(head,h.G*height,raw["flow"],leaks,float(raw["residual"]),int(raw["iterations"]))
    grid=np.stack([np.column_stack((base.pressure[:,p.site],base.flow[:,p.meters].sum(1),
                                    raw["restricted"][:,k]-base.pressure[:,p.site]))
                   for k,p in enumerate(h.PROBES)],axis=1)
    _,labels=np.unique(grid[:,h.STANDARD].round(7).reshape(len(cases),-1),axis=0,return_inverse=True)
    members=[[] for _ in range(int(labels.max())+1)]
    for i,j in enumerate(labels):
        members[j].append(i)
    return h.Catalog(cases,base,{},grid,labels,members,None,impacts)


if __name__=="__main__":
    for factor in (1.,.88,1.12):
        build(factor)
