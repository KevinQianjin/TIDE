"""Supply map experiment: one known load and a fixed emitter class, any subset.

All 2^14 location sets are simulated regardless of the operator's selection.
The little compressed asset is a public table of valve pressure responses.
Rebuilding it does not involve the hidden run or a source of randomness.
"""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import hashlib

import numpy as np
from . import hydraulics as h

SIZE = 1 << h.N
RATE = .18
TABLE = Path(__file__).with_name("valves.npz")


@dataclass(frozen=True, slots=True)
class Pattern:
    mask: int
    load: float = 1.
    level: int = 1

    @property
    def sites(self):
        return [i for i in range(h.N) if self.mask & (1 << i)]

    @property
    def site(self):
        return (self.sites or [-1])[0]

    @property
    def secondary(self):
        return (self.sites + [-1, -1])[1]

    @property
    def key(self):
        return "+".join(h.SITES[i] for i in self.sites) or "OK"

    def coeffs(self):
        return IMPACTS[self.mask] * h.EMITTERS[1]

    def public(self):
        return dict(site=self.site, level=self.level, load=self.load, secondary=self.secondary,
                    sites=self.sites, key=self.key)


IMPACTS = ((np.arange(SIZE)[:,None] >> np.arange(h.N)) & 1).astype(float)
PATTERNS = tuple(Pattern(i) for i in range(SIZE))


def choose(key):
    if key == "OK":
        return 0
    if not isinstance(key, str) or len(key)>64:
        raise ValueError("Invalid supply selection")
    points=key.split("+")
    if len(points)!=len(set(points)) or not all(p in h.SITES[:h.N] for p in points):
        raise ValueError("Invalid supply selection")
    return sum(1<<h.SITES.index(code) for code in points)


def signature():
    return hashlib.sha256(Path(h.__file__).read_bytes() + Path(__file__).read_bytes()).hexdigest()


def valve_grid():
    pressures = np.empty((SIZE,len(h.PROBES)))
    for valve in sorted(set(p.valve for p in h.PROBES)):
        solved = h.solve(PATTERNS,valve)
        for k,p in enumerate(h.PROBES):
            if p.valve==valve:
                pressures[:,k] = solved.pressure[:,p.site]
    return pressures


def rebuild(write=False):
    grid = valve_grid()
    if write:
        np.savez_compressed(TABLE, pressures=grid, signature=signature())
    with np.load(TABLE,allow_pickle=False) as packed:
        assert signature()==str(packed["signature"])
        assert np.allclose(grid,packed["pressures"],rtol=0,atol=1.e-8)
    return grid.shape


class OnDemand:
    """Full valve maps are solved only for the active inspection."""
    @lru_cache(2)
    def __getitem__(self, valve):
        return h.solve(PATTERNS,valve)


@lru_cache(1)
def catalog():
    base=h.solve(PATTERNS)
    pressure=None
    if TABLE.is_file():
        with np.load(TABLE,allow_pickle=False) as packed:
            if signature()==str(packed["signature"]):
                pressure=packed["pressures"]
    if pressure is None:
        pressure=valve_grid()
    grid=np.stack([np.column_stack((base.pressure[:,p.site],base.flow[:,p.meters].sum(axis=1),
                                    pressure[:,k]-base.pressure[:,p.site]))
                   for k,p in enumerate(h.PROBES)],axis=1)
    _,labels=np.unique(grid[:,h.STANDARD].round(7).reshape(SIZE,-1),axis=0,return_inverse=True)
    members=[[] for _ in range(int(labels.max())+1)]
    for i,j in enumerate(labels):
        members[j].append(i)
    # One action per row. The implicit identity saves a 16384 x 16384 matrix.
    return h.Catalog(PATTERNS,base,OnDemand(),grid,labels,members,None,IMPACTS)
