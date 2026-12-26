"""Steady, pressure-dependent leak experiments on a fictional harbour district.

SI heads/coordinates, L/s for flows. All UI geometry is derived from TOPOLOGY.
This is an educational Darcy–Weisbach model with constant f, not a utility model.
We solve the mixed energy/mass equations together, never a lookup of hand-set pressures.
"""
from __future__ import annotations
from dataclasses import asdict, dataclass
from functools import lru_cache
import math
import numpy as np

G = 9.80665
HEAD = 43.0                 # effective supply hydraulic grade (m)
GRADE = 6.0                 # street datum (m)
FRICTION = 0.024
EMITTERS = (0.38, 0.68, 1.08)  # L/s per sqrt(m)
LOADS = (0.88, 1., 1.12)
X = (-105., -35., 35., 105.)
Z = (-64., 0., 64.)
LABELS = [
    ("Depot", "車廠"), ("North Gate", "北門"), ("Exchange", "交易廣場"), ("Observatory", "天文臺"),
    ("Pump Square", "泵站廣場"), ("Market", "街市"), ("Central", "中環路"), ("Garden", "海濱公園"),
    ("Ferry", "碼頭"), ("Sea Wall", "海堤"), ("Marina", "遊艇港"), ("East Pier", "東棧橋"),
    ("Quay A", "碼頭 A"), ("Quay B", "碼頭 B"), ("Intake", "供水站")
]
DEMAND = np.array([1.21, 1.05, 1.69, 1.33, 1.28, 1.65, 1.75, 1.05, 1.06, 1.20, 1.05, 1.32, .71, .71])
DEPTH = np.array([2.4, 2.9, 3.5, 2.35, 1.9, 2.6, 3., 2.1, 1.8, 2.2, 2.6, 2.15, 1.95, 1.95, 2.6])
POS = [(x,z) for z in Z for x in X] + [(12.,95.), (58.,95.), (-143.,0.)]
N = len(DEMAND)
SUPPLY = N
SITES = tuple([f"J{i+1:02d}" for i in range(12)] + ["QA","QB","IN"])
# The lateral branches are physically distinct and hydraulically symmetric.
EDGES = [(SUPPLY,4,192), (0,1,106), (1,2,109), (2,3,100),
         (4,5,151), (5,6,134), (6,7,121),
         (8,9,103), (9,10,111), (10,11,112),
         (4,0,131), (5,1,109), (6,2,125), (7,3,117),
         (4,8,121), (5,9,114), (6,10,120), (7,11,109),
         (10,12,85), (10,13,85)]
M = len(EDGES)
INC = np.zeros((N+1,M))
for k,(a,b,_) in enumerate(EDGES):
    INC[a,k], INC[b,k] = 1., -1.
B = INC[:-1]
HEIGHT = GRADE - DEPTH
LENGTH = np.array([math.dist((*POS[a],HEIGHT[a]),(*POS[b],HEIGHT[b])) for a,b,_ in EDGES])
D = np.array([d/1000 for _,_,d in EDGES])
AREA = math.pi * D**2 / 4
K = (FRICTION*LENGTH/D + 1.6) / (2*G*AREA**2*1e6)
BASE_SIGMA = np.array([1.25, .235, .43])  # kPa, L/s, kPa

@dataclass(frozen=True)
class Probe:
    site: int
    meter: int
    valve: int
    cost: float
    extra: bool = False
    @property
    def meters(self):
        # A common manifold meter reads the SUM feeding the two symmetric piers.
        return (18,19) if self.site==10 else (self.meter,)
    def public(self):
        return {**asdict(self), "code": SITES[self.site], "meters":list(self.meters)} 

# A visit yields pressure, signed flow on the specified edge, and pressure change
# under a transiently *configured* valve. The two observations are steady solves.
PROBES = tuple(Probe(*p) for p in [
    (0,10,10,2.6), (1,1,11,1.5), (2,12,5,2.0), (3,3,13,2.8),
    (4,0,4,1.8), (5,11,4,1.0), (6,5,5,1.4), (7,6,6,2.1),
    (8,14,14,2.1), (9,7,15,1.3), (10,18,16,1.7), (11,17,9,2.5),
    (12,18,18,4.5,True), (13,19,19,4.5,True)])
STANDARD = tuple(i for i,p in enumerate(PROBES) if not p.extra)
EXTRA = tuple(i for i,p in enumerate(PROBES) if p.extra)

@dataclass(frozen=True)
class Case:
    site: int                     # -1 means no leak
    level: int
    load: float
    secondary: int = -1
    @property
    def key(self):
        return "+".join(SITES[i] for i in (self.site,self.secondary) if i != -1) or "OK"
    def public(self):
        return {**asdict(self), "key": self.key}
    def coeffs(self):
        c = np.zeros(N)
        if self.site >= 0:
            c[self.site] = EMITTERS[self.level]
        if self.secondary >= 0:
            c[self.secondary] = EMITTERS[0]
        return c

PAIRS = ((1,8),(3,9),(4,7),(2,11))
CASES = tuple(c for load in LOADS for c in [
    Case(-1,0,load), *(Case(i,l,load) for i in range(N) for l in range(3)),
    *(Case(i,1,load,j) for i,j in PAIRS)])
ACTIONS = tuple(dict.fromkeys(c.key for c in CASES))

@dataclass
class State:
    head: np.ndarray
    pressure: np.ndarray
    flow: np.ndarray
    leaks: np.ndarray
    residual: float
    iterations: int

def resistance(valve: int | None, friction_factor=FRICTION):
    r = K.copy() if friction_factor == FRICTION else (friction_factor*LENGTH/D+1.6)/(2*G*AREA**2*1e6)
    if valve is not None:
        # Extra local loss coefficient, not a complete shutoff.
        r[valve] += 145.0/(2*G*AREA[valve]**2*1e6)
    return r

def solve(cases=CASES, valve=None, *, friction_factor=FRICTION, head=HEAD, demand_scale=1.) -> State:
    """Global-gradient Newton solve across a batch of independent worlds."""
    if not cases or not np.isfinite([friction_factor,head,demand_scale]).all() or min(friction_factor,head,demand_scale)<=0:
        raise ValueError("Invalid hydraulic settings")
    r = resistance(valve,friction_factor)
    demand = np.array([c.load for c in cases])[:,None] * DEMAND * demand_scale
    coeff = np.array([c.coeffs() for c in cases])
    h = np.full((len(cases),N),float(head)-.6)
    q = -(demand+coeff*np.sqrt(h-HEIGHT[:-1])) @ np.linalg.pinv(B).T
    # Small smooth absolute value for a differentiable derivative at zero flow.
    for it in range(1,61):
        phead = h - HEIGHT[:-1]
        root = np.sqrt(np.maximum(phead,1e-10))
        leak = coeff*root
        mass = q@B.T + demand + leak
        aq = np.sqrt(q*q + 1e-8)
        energy = r*q*aq - (h@B + head*INC[-1])
        norm = max(float(np.max(np.abs(mass))),float(np.max(np.abs(energy))))
        if norm < 2e-10:
            if np.any(phead <= 0):
                raise ArithmeticError("Negative pressure in fixed-demand case")
            return State(h, G*phead, q, leak, norm, it)
        inv = 1/(r*(aq+q*q/aq))
        jac = (B[None,:,:]*inv[:,None,:]) @ B.T
        jac[:,np.arange(N),np.arange(N)] += .5*coeff/root
        rhs = (inv*energy)@B.T - mass
        dh = np.linalg.solve(jac, rhs[:,:,None])[:,:,0]
        h += dh
        q += inv*(dh@B-energy)
    raise ArithmeticError(f"Network did not converge, error {norm:.8f}")

@dataclass
class Catalog:
    cases: tuple[Case,...]
    normal: State
    valves: dict[int,State]
    grid: np.ndarray
    class_of: np.ndarray
    members: list[list[int]]
    locations: np.ndarray | None   # None is the implicit identity in map mode
    impacts: np.ndarray
    def truth(self, index:int):
        return {**self.cases[index].public(), "pressure":self.normal.pressure[index].tolist(),
                "flow":self.normal.flow[index].tolist(), "leaks":self.normal.leaks[index].tolist()}

def build(cases=CASES, **settings):
    cases = tuple(cases)
    normal = solve(cases, **settings)
    valves = {v: solve(cases,v,**settings) for v in {p.valve for p in PROBES}}
    grid = np.stack([np.column_stack([normal.pressure[:,p.site],normal.flow[:,p.meters].sum(axis=1),
                                      valves[p.valve].pressure[:,p.site]-normal.pressure[:,p.site]]) for p in PROBES],1)
    # Group worlds solely by allowed public noiseless measurements.
    _, labels = np.unique(grid[:,STANDARD].round(7).reshape(len(cases),-1),axis=0,return_inverse=True)
    members = [np.flatnonzero(labels==i).tolist() for i in range(int(labels.max())+1)]
    locations = np.array([[int(c.key==a) for a in ACTIONS] for c in cases],float)
    impacts = np.array([[float(i in (c.site,c.secondary)) for i in range(N)] for c in cases])
    return Catalog(cases,normal,valves,grid,labels,members,locations,impacts)

@lru_cache(1)
def catalog():
    return build()

def topology():
    return {"nodes":[dict(id=i,code=SITES[i],name=LABELS[i],x=x,z=z,depth=float(DEPTH[i]),
                         demand=float(DEMAND[i]) if i<N else None) for i,(x,z) in enumerate(POS)],
            "edges":[dict(a=a,b=b,diameter=d,length=float(LENGTH[i])) for i,(a,b,d) in enumerate(EDGES)],
            "probes":[p.public() for p in PROBES], "sourceHead":HEAD, "sites":list(ACTIONS),
            "severity":list(EMITTERS), "loads":list(LOADS), "sigma":BASE_SIGMA.tolist(),
            "worlds":len(CASES), "classes":len(catalog().members), "standard":len(STANDARD)}
