"""Reference library used only by tests of the earlier common-size model."""
from functools import lru_cache
import math
from types import SimpleNamespace
import numpy as np
from bbx.contracts import WorldSpec
from . import hydraulics as h
from .mapped import IMPACTS, RATE
from .supply_bank import COUNT, MASKS, LEVELS, catalog

ALL_MASKS = np.tile(MASKS,len(h.LOADS))
ALL_LEVELS = np.tile(LEVELS,len(h.LOADS))
ALL_LOADS = np.repeat(np.arange(len(h.LOADS)),COUNT)
WORLD_COUNT = COUNT*len(h.LOADS)


def name(mask):
    return "+".join(h.SITES[i] for i in range(h.N) if mask & (1<<i)) or "OK"


@lru_cache(1)
def library():
    # Allocate the observation columns once. No call depends on the room.
    grid=np.empty((WORLD_COUNT,len(h.PROBES),3))
    pressure=np.empty((WORLD_COUNT,h.N))
    flow=np.empty((WORLD_COUNT,h.M))
    classes=np.empty(WORLD_COUNT,dtype=int)
    cases=[]
    offset=0
    for i,load in enumerate(h.LOADS):
        c=catalog(load)
        sl=slice(i*COUNT,(i+1)*COUNT)
        grid[sl]=c.grid
        pressure[sl]=c.normal.pressure
        flow[sl]=c.normal.flow
        classes[sl]=c.class_of+offset
        offset+=len(c.members)
        cases.extend(c.cases)
        del c
    catalog.cache_clear()
    impacts=IMPACTS[ALL_MASKS]
    n=impacts.sum(1)
    # Uniform unknown load. Only nonempty masks have an emitter grade.
    log_prior=(n*math.log(RATE)+(h.N-n)*math.log1p(-RATE)
               -math.log(len(h.LOADS))-(n>0)*math.log(len(h.EMITTERS)))
    for arr in grid,pressure,flow,classes,impacts,log_prior:
        arr.setflags(write=False)
    return SimpleNamespace(cases=tuple(cases),grid=grid,pressure=pressure,flow=flow,
                           class_of=classes,class_size=np.bincount(classes),impacts=impacts,
                           log_prior=log_prior, rows=tuple(WorldSpec(label=f"w{i}") for i in range(WORLD_COUNT)))
