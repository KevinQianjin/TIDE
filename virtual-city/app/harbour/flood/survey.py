"""Multi-site exercises with a local, permanently installed echo sensor at every inlet.

The ordinary blind trial uses five instrument types and a single-failure prior.
Here the number of blockages is unknown. Each station has an independent
spike-and-slab prior, so no bound on their number or adjacency is required.
Every visit uses a separate public policy, sealed port and cost ledger.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from types import SimpleNamespace
import numpy as np

from bbx.belief import ExactBelief
from bbx.contracts import SensorConfig, WorldSpec
from ..active import Predictive, Reading, information
from .hydro import A, CLEAR, HORIZON, N, START, Case, Pulse, rain_line, route
from .inference import Proposal, PASSIVE, SENSORS, SDS, THRESHOLD
from .terrain import streets

REMOTE = 3*N
SECONDS = 10
# Each head can issue one independent repeat, after a complete sweep.
# This reserve belongs only to the operator-authored map exercises.
REPEATS = 2
CAP = N+REPEATS
LIMIT = CAP*SECONDS
CREDITS = SENSORS[REMOTE].price*CAP
LOSS = np.array([0., *range(15,101,5)])
PRIOR = np.array([.82]+[.18/(len(LOSS)-1)]*(len(LOSS)-1))
ROWS = tuple(WorldSpec(label=f"echo-{j}") for j in range(len(LOSS)))
MEANS = np.repeat(LOSS[:, None],3,axis=1)
SIGMA = SDS[REMOTE]


def predictor(rows, probes):
    values=MEANS if rows is ROWS else MEANS[[ROWS.index(r) for r in rows]]
    return np.repeat(values[:,None,:],len(probes),axis=1)


@dataclass(frozen=True, slots=True)
class Visit(Proposal):
    def public(self):
        return dict(super(Visit,self).public(), seconds=SECONDS, remote=True)


@lru_cache(maxsize=4)
def order_inputs(profile: Pulse):
    # Reference perturbations are common to every possible hidden case.
    cases=(Case(CLEAR,0),*(Case(i,65) for i in range(N)))
    area=A*profile.weights()
    pipes=route(cases,rain_line(profile,START),catchment=area)
    obs=np.column_stack((100*pipes.depths(START)[:,3],1000*pipes.flow[-1,:,8],
                         1000*pipes.flow[-1,:,10]))
    spill=pipes.spill[1:].sum((0,2))
    return obs,np.maximum(0.,spill[1:]-spill[0])


class Survey:
    """The public profile and permitted readings are the only data inputs.

    Passive measurements order the site visits. They are not counted again
    as independent local evidence. Updated marginals drive both the 3D model
    and deterministic stratified simulations of the joint forecast.
    """
    loss_grid=LOSS

    def _beliefs(self):
        return [ExactBelief(ROWS,predictor,np.log(PRIOR)) for _ in range(N)]

    def __init__(self, profile: Pulse, passive):
        self.profile=profile
        self.passive=np.asarray(passive,dtype=float)
        if self.passive.shape!=(3,) or not np.isfinite(self.passive).all():
            raise ValueError("Invalid passive signals")
        self.log=[]
        self.used=set()
        self.rechecked=set()
        self.residuals=np.zeros((N,len(self.loss_grid)))
        self.spent=0
        self.at=START
        self.quality="normal"
        self.beliefs=self._beliefs()
        self.chi=0.
        ref,spill=order_inputs(profile)
        self.baseline=ref[0]
        self.anomaly=bool(np.sum(np.square((self.passive-self.baseline)/SDS[PASSIVE]))>16.)
        fit=np.linalg.norm((ref[1:]-self.passive)/SDS[PASSIVE],axis=1)
        self.priority=1.+1./(1.+fit)+.4*spill/(1.+spill)
        self._refresh()
        self.initial=self.mass.tolist()

    @property
    def consistent(self):
        dof=3*(len(self.used)+len(self.rechecked))
        return self.chi <= dof+5*np.sqrt(2*dof)+6

    @property
    def resolved(self):
        return len(self.used)==N and self.confidence>=THRESHOLD and self.consistent

    @property
    def status(self):
        if self.resolved:
            return "located" if self.points else "clear"
        if not self.available():
            return "uncertain" if self.consistent else "conflict"
        return "investigating" if self.used else "ready"

    def available(self):
        if self.at+SECONDS>START+LIMIT or self.spent+SENSORS[REMOTE].price>CREDITS:
            return []
        if len(self.used)<N:
            return [REMOTE+i for i in range(N) if REMOTE+i not in self.used]
        if not self.consistent or self.resolved:
            return []
        # A second acquisition at a clear-cut well has no diagnostic value.
        # Expose only the most ambiguous well, selected from measured data.
        choices=[k for k in self.used if k not in self.rechecked]
        key=min(choices,key=lambda k:(abs(self.mass[k-REMOTE]-.5),k))
        return [key]

    def choose(self, *, instrument=None):
        allowed=self.available()
        if instrument is not None:
            if type(instrument) is not int or instrument not in allowed:
                raise ValueError("Invalid remote instrument")
            allowed=[instrument]
        if not allowed:
            return None
        def offer(key):
            i=key-REMOTE
            p=self.beliefs[i].posterior()
            gain=information(p,MEANS/SIGMA)[0]
            return gain*self.priority[i],gain,-key
        _,gain,neg=max(offer(k) for k in allowed)
        key=-neg
        weights=self.beliefs[key-REMOTE].posterior()
        avg,sd=Predictive(weights,MEANS,SIGMA).moments()
        return Visit(key,self.at+SECONDS,gain,tuple(map(float,avg)),tuple(map(float,sd)))

    def accept(self,plan,value):
        if plan.key not in self.available() or plan.at!=self.at+SECONDS:
            raise ValueError("Stale map visit")
        y=np.asarray(value,float)
        if y.shape!=(3,) or not np.isfinite(y).all() or np.max(abs(y))>1e6:
            raise ValueError("Invalid echo")
        i=plan.key-REMOTE
        b=self.beliefs[i]
        self.beliefs[i]=b.update(plan.key,Reading(tuple(y)),SensorConfig(*SIGMA))
        # Repeated echoes must fit the same stationary obstruction.
        self.residuals[i]+=np.square((y-MEANS)/SIGMA).sum(1)
        self.chi=float(self.residuals.min(axis=1).sum())
        if plan.key in self.used:
            self.rechecked.add(plan.key)
        self.used.add(plan.key)
        self.spent+=SENSORS[plan.key].price
        self.at=plan.at
        self._refresh()
        self.log.append(dict(**plan.public(),reading=y.tolist(),
                             delta=b.entropy()-self.beliefs[i].entropy(),posterior=self.mass.tolist()))

    def _refresh(self):
        probs=np.stack([b.posterior() for b in self.beliefs])
        clean=probs[:,0]
        self.mass=np.r_[1.-clean,clean.prod()]
        self.confidence=float(np.maximum(clean,1.-clean).prod())
        self.points=[i for i in range(N) if clean[i]<.5]
        self.best=int(np.argmax(self.mass[:N])) if self.points or len(self.used)<N else CLEAR

        # Equal-probability strata in each marginal, independently permuted.
        # A reconstructed ensemble never contains an injected hidden row.
        count=20 if not self.available() else 8
        rng=np.random.default_rng(28017)
        columns=np.stack([self.loss_grid[np.searchsorted(p.cumsum(),(rng.permutation(count)+.5)/count)]
                          for p in probs],axis=1)
        samples,n=np.unique(columns,axis=0,return_counts=True)
        cases=tuple(Case.from_points((i,float(v)) for i,v in enumerate(row) if v) for row in samples)
        self.weights=n/count
        boundary=rain_line(self.profile,START+LIMIT+HORIZON)
        pipes=route(cases,boundary[:self.at+1],catchment=A*self.profile.weights())
        self.bank=SimpleNamespace(cases=cases,profile=self.profile,rain=boundary,
                                  pipes=pipes,surface=streets(pipes))

    def public(self):
        return dict(quality=self.quality,at=self.at,budget=CREDITS/10,spent=self.spent/10,
                    limit=LIMIT,elapsed=self.at-START,count=len(self.log),maxVisits=CAP,
                    status=self.status,confidence=self.confidence,best=self.best,threshold=THRESHOLD,
                    entropy=sum(b.entropy() for b in self.beliefs),posterior=self.mass.tolist(),
                    history=self.log.copy(),baseline=self.baseline.tolist(),passive=self.passive.tolist(),
                    initial=self.initial,anomaly=self.anomaly,consistent=bool(self.consistent),
                    multi=True,points=self.points.copy(),centre=self.profile.centre,
                    intensity=self.profile.intensity,
                    cells=[dict(site=k,rain=v) for k,v in self.profile.cells])
