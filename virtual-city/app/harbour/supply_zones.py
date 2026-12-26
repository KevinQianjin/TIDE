"""Pressure-dependent emitters and the seven shared district flow meters.

Codes 0..3 denote off/small/medium/large inside the two public models.
Only the simulator receives a case authored by the operator. The observer
creates its own alternatives from permitted, noisy meter readings.
"""
from __future__ import annotations
from dataclasses import dataclass
from itertools import product
import math
import numpy as np

from . import hydraulics as h
from .mapped import RATE

CENTRE = 5
PAIRS = tuple((i, i+1) for i in range(0, h.N, 2))
COEFF = np.asarray((0., *h.EMITTERS))
HEAD = 32.         # m of regulated test head, relative to the test outlets
RESISTANCE = .045  # m / (L/s)^2, common feed to the two test outlets
SIGMA = .14        # L/s per shared meter
SURVEY = 2.6       # one remote read of all seven channels at the first visit
WIDTH = 3 + len(PAIRS)
GATE = 6.0
LIMIT = 32768      # pathological meter combinations cannot exhaust the worker


@dataclass(frozen=True, slots=True)
class SiteCase:
    codes: tuple[int, ...]
    load: float

    def __post_init__(self):
        if self.load not in h.LOADS or len(self.codes)!=h.N or any(
                type(k) is not int or k not in range(4) for k in self.codes):
            raise ValueError("Invalid pressure or emitter configuration")

    @property
    def sites(self):
        return [i for i,k in enumerate(self.codes) if k]

    @property
    def mask(self):
        return sum(1<<i for i in self.sites)

    @property
    def key(self):
        return "+".join(h.SITES[i] for i in self.sites) or "OK"

    def public(self):
        # Only the post-service verifier serializes the authored case.
        sites=self.sites
        levels={h.SITES[i]:self.codes[i]-1 for i in sites}
        common=set(levels.values())
        return dict(site=(sites or [-1])[0],secondary=(sites+[-1,-1])[1],
                    sites=sites,key=self.key,load=self.load,levels=levels,
                    level=next(iter(common)) if len(common)==1 else -1)

    def coeffs(self):
        return COEFF[list(self.codes)]

    def repaired(self,targets):
        return SiteCase(tuple(0 if targets & (1<<i) else k for i,k in enumerate(self.codes)), self.load)


def district_flow(demand,coefficient):
    """Positive solution to q = D + C * sqrt(H - R*q^2).

    Each paid district test temporarily feeds two adjacent outlets from one
    pressure-regulated bypass. Normal line flow is restored before the valve
    test. Combined flow includes ordinary demand under the unknown load.
    Swapping emitter sizes in a pair gives exactly the same observation.
    """
    a=1.+RESISTANCE*coefficient**2
    return (demand+coefficient*np.sqrt(HEAD*a-RESISTANCE*demand**2))/a


def measure(case):
    q0=(case.load*h.DEMAND).reshape(-1,2).sum(axis=1)
    c=case.coeffs().reshape(-1,2).sum(axis=1)
    return district_flow(q0,c)


# Standard configurations only. No case, site choice or simulation seed.
OPTIONS = tuple(product(range(4),repeat=2))
_CODES = np.array(OPTIONS)
_P = np.asarray((1-RATE,RATE/3,RATE/3,RATE/3))
_LOG = np.log(_P[_CODES]).sum(axis=1)
_MODEL = district_flow(np.asarray(h.LOADS)[:,None,None]*h.DEMAND.reshape(-1,2).sum(axis=1)[None,:,None],
                       COEFF[_CODES].sum(axis=1)[None,None,:])
PRIOR_COUNT = len(h.LOADS) * 4**h.N


def candidates(observed):
    """Enumerate independent grades using a noisy, pairwise feasibility gate.

    For any specific valid world, P(its exclusion) <= 7*erfc(6/sqrt(2))
    under the simulated noise law. This is a frequentist screening bound,
    not a bound on posterior error. Overflow or inconsistency prevents repair.
    """
    y=np.asarray(observed,float)
    if y.shape!=(len(PAIRS),) or not np.isfinite(y).all() or (np.abs(y)>1.e5).any():
        raise ValueError("One finite flow reading per district required")
    z=(y[:,None]-_MODEL)/SIGMA
    records=[]
    total=0
    for l,load in enumerate(h.LOADS):
        viable=[np.flatnonzero(np.abs(err)<=GATE).tolist() for err in z[l]]
        total+=math.prod(map(len,viable))
        records.append((l,load,viable))
    if not 0<total<=LIMIT:
        return None
    cases=[]
    prior=[]
    for l,load,viable in records:
        terms=_LOG-.5*z[l]**2
        # Every pair is kept in both orientations. No shortlist by truth,
        # inferred location, count, or assumption that grades have to match.
        for choices in product(*viable):
            cases.append(SiteCase(tuple(code for k in choices for code in OPTIONS[k]),load))
            prior.append(sum(terms[j,k] for j,k in enumerate(choices))-math.log(len(h.LOADS)))
    return tuple(cases),np.asarray(prior)
