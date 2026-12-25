"""Observation-only autonomous service policy. No simulation or form arguments.

The six installed instruments each measure an aggregate over two branches.
Their posterior is a JOINT distribution, so a negative local test can raise
the probability of a fault at the other end. A decision requires separate
evidence at every proposed work site. The action planner sees these beliefs,
the measured rain estimate and the public physics only.
"""
from __future__ import annotations
from dataclasses import dataclass
from types import SimpleNamespace
import numpy as np
from bbx.belief import ExactBelief
from bbx.contracts import SensorConfig, WorldSpec
from ..active import Predictive, Reading, information
from .drawdown import (District, PAIRS, GROUP, TIMES, STEPS, LOCAL_SD, PAIR_SD,
                       response, local)
from .drawdown import STANDARD, REGULATED
from . import precision
from .hydro import A, N, CLEAR, START, Case, HORIZON, route, rain_line
from .inference import THRESHOLD, PASSIVE, SDS
from .rainfall import RainEstimate
from .survey import order_inputs
from .terrain import streets

REMOTE=36
DISTRICT=REMOTE+N
FIXED=36  # tenths. The regional measurement is charged as inspection one.
COST=34
CAP=15
SECONDS=STEPS
LIMIT=CAP*SECONDS
CREDITS=FIXED+(CAP-1)*COST
LOSS=np.arange(0.,100.01,2.5)
DENSITY=np.minimum(1.,LOSS[1:]/20.)**2
PRIOR=np.r_[.82,.18*DENSITY/DENSITY.sum()]
LOG=np.log(np.outer(PRIOR,PRIOR)).ravel()
SIZE=len(LOSS)
ROWS=tuple(WorldSpec(label=f"pair-{i}") for i in range(SIZE*SIZE))
# Generated solely from the published network. All combinations, including
# no fault and both endpoints blocked, are possible from the start.
GRID=np.array([response((Case.from_points((j,float(v)) for j in range(N) if v),))[0] for v in LOSS]).transpose(1,0,2)
PAIR=np.stack([(GRID[i,:,None,:]+GRID[j,None,:,:]).reshape(-1,3) for i,j in PAIRS])
LOCAL=np.empty((N,SIZE*SIZE,3))
for i,j in PAIRS:
    LOCAL[i]=np.repeat(GRID[i],SIZE,axis=0)
    LOCAL[j]=np.tile(GRID[j],(SIZE,1))
for a in (LOG,GRID,PAIR,LOCAL,LOSS):
    a.flags.writeable=False


def predict(rows,keys):
    if rows is not ROWS:
        raise ValueError("Unknown hypothesis bank")
    return np.stack([LOCAL[k-REMOTE] if k>=REMOTE else PAIR[k] for k in keys],axis=1)


@dataclass(frozen=True,slots=True)
class Request:
    key:int
    at:int
    gain:float=0.
    prediction:tuple[float,...]=()
    sd:tuple[float,...]=()
    purpose:str='district'
    mode:str=STANDARD

    def __post_init__(self):
        if self.mode not in (STANDARD, REGULATED) or (self.district and self.mode != STANDARD):
            raise ValueError('Invalid test setting')

    @property
    def district(self):
        return self.key==DISTRICT

    @property
    def price(self):
        return FIXED if self.district else COST

    @property
    def site(self):
        return -1 if self.district else self.key-REMOTE

    def public(self):
        return dict(kind="district" if self.district else "drawdown",purpose=self.purpose,
                    site=self.site,cost=self.price/10,seconds=SECONDS,at=self.at,
                    unit="mixed" if self.district else "mm",gain=round(self.gain,4),
                    expected=list(self.prediction),sd=list(self.sd),
                    **({"mode":self.mode} if self.mode != STANDARD else {}))


class DrainObserver:
    def __init__(self):
        self.fine=None
        self.axis=LOSS
        self.packet=None
        self.profile=RainEstimate((0.,)*N)
        self.passive=self.baseline=()
        self.priority=np.ones(N)
        self.anomaly=False
        self.spent=0
        self.at=START
        self.log=[]
        self.used=set()
        self.counts=np.zeros(N,int)
        self.beliefs=[ExactBelief(ROWS,predict,LOG) for _ in PAIRS]
        self.residuals=np.zeros((len(PAIRS),len(ROWS)))
        self._refresh()
        self.initial=self.mass.tolist()

    @property
    def consistent(self):
        n=(len(PAIRS)*3 if self.packet else 0)+3*int(self.counts.sum())
        return bool(self.residuals.min(1).sum()<=n+5*np.sqrt(2*n)+6)

    def controls(self):
        """Require both sides of at least one implicated meter. If every
        inferred fault is paired with another fault, test a reference outside
        that set as well. This depends only on current beliefs and visit history.
        """
        seen=set(np.flatnonzero(self.counts))
        if not seen:
            return set()
        candidates=set(self.points)
        if not candidates:
            return set(PAIRS[GROUP[min(seen)]])-seen
        implicated=[set(pair) for pair in PAIRS if candidates.intersection(pair)]
        if not any(pair<=seen for pair in implicated):
            missing=set().union(*(pair-seen for pair in implicated if pair&seen))
            if missing:
                return missing
        if len(candidates)<N and not seen-candidates and candidates<=seen:
            return set(range(N))-candidates
        return set()

    @property
    def resolved(self):
        return bool(self.packet and self.consistent and self.confidence>=THRESHOLD
                    and np.count_nonzero(self.counts)>=2 and all(self.counts[i] for i in self.points)
                    and not self.controls() and self.safe_to_stop())

    def safe_to_stop(self):
        # Reserve a tighter error budget for omitted faults than for the
        # complete decision. Pairwise independence is assumed only across
        # different installed meters. A lack of positive sites is not a pass.
        if self.fine is None:
            return True
        low = self.marginals[:, 1:self.axis.searchsorted(10., side="right")].sum(1)
        if low.max() > .5 and np.any(self.counts == 0):
            return False
        return self.fine.missed(self.points) <= .005

    def available(self):
        if not self.packet:
            return [DISTRICT]
        if (self.at+SECONDS>START+LIMIT or self.spent+COST>CREDITS
                or self.resolved or not self.consistent):
            return []
        return [REMOTE+i for i in range(N) if self.counts[i]<3]

    @property
    def status(self):
        if self.resolved:
            return "located" if self.points else "clear"
        if not self.available():
            return "uncertain" if self.consistent else "conflict"
        return "investigating" if self.packet else "ready"

    def choose(self,*,instrument=None):
        choices=self.available()
        if instrument is not None:
            if type(instrument) is not int or instrument not in choices:
                raise ValueError("Invalid meter")
            choices=[instrument]
        if not choices:
            return None
        if choices==[DISTRICT]:
            return Request(DISTRICT,self.at+SECONDS)
        controls=self.controls()
        # Defer extra control-only trips while another proposed site still
        # needs its own local reading. A visit on that branch can corroborate
        # an already tested neighbour. The final evidence rule is unchanged.
        unvisited={i for i in self.points if not self.counts[i]}
        preferred=controls & unvisited if unvisited else controls
        if self.fine is not None:
            return self._choose_fine(choices,controls,preferred)
        return self._choose_standard(choices,controls,preferred,GRID)

    def _choose_standard(self,choices,controls,preferred,grid):
        def offer(key):
            i=key-REMOTE
            p=self.marginals[i]
            gain,branches=information(p,grid[i]/LOCAL_SD[i])
            def binary(a):
                a=np.clip(a,1.e-15,1.-1.e-15)
                return -a*np.log2(a)-(1.-a)*np.log2(1.-a)
            site=max(0.,float(binary(p[0])-p@binary(branches[:,0])))
            witness=1.6*(1-p[0]) if not self.counts[i] and i in self.points else 0.
            # Value identification before refinement of an already known size.
            score=(site+.012*gain+witness+5.*(i in preferred))*self.priority[i]/COST
            return score,gain,-key
        _,gain,neg=max(map(offer,choices))
        i=-neg-REMOTE
        avg,sd=Predictive(self.marginals[i],grid[i],LOCAL_SD[i]).moments()
        purpose="control" if i in controls else "repeat" if self.counts[i] else "locate"
        return Request(-neg,self.at+SECONDS,gain,tuple(map(float,avg)),tuple(map(float,sd)),purpose)

    def _refinement(self, sums):
        trunk_z = (np.asarray(self.passive) - self.baseline) / SDS[PASSIVE]
        if precision.needs_precision(sums, trunk_z):
            return precision.PairedModel(sums, precision.calibration()[0])

    def _modes(self):
        return (REGULATED, STANDARD)

    def _choose_fine(self, choices, controls, preferred):
        p = self.marginals
        weak = p[:, 1:self.axis.searchsorted(10., side="right")].sum(1)
        fault = np.clip(1. - p[:, 0], 0., 1.)
        # Consider a control and a visit to a proposed repair mandatory.
        # Retests compete primarily on unresolved location risk. Size alone
        # should not consume the reserve while sites remain untested.
        unseen = self.counts == 0
        urgency = 1.6 * fault * unseen + .6 * weak * unseen
        urgency += np.array([5. if i in preferred else 0. for i in range(N)])
        offers = []
        for mode in self._modes():
            location, bits = precision.values(p, mode)
            # Saturated regulated traces have low size information. A
            # conventional reading is a paid alternative in those cases.
            utility = location + (.012 * unseen + .0001) * bits + urgency
            for key in choices:
                i = key - REMOTE
                score = float(utility[i] * self.priority[i] / COST)
                offers.append((score, float(bits[i]), -key, mode))
        _, gain, neg, mode = max(offers)
        i = -neg - REMOTE
        avg, sd = Predictive(p[i], precision.library()[mode][i], LOCAL_SD[i]).moments()
        purpose = "control" if i in controls else "repeat" if self.counts[i] else "locate"
        return Request(-neg,self.at+SECONDS,gain,tuple(map(float,avg)),tuple(map(float,sd)),purpose,mode)

    def _observe(self,j,key,y,sigma,means):
        self.beliefs[j]=self.beliefs[j].update(key,Reading(y),SensorConfig(*sigma))
        self.residuals[j]+=np.square((np.asarray(y)-means)/sigma).sum(1)

    def accept(self,plan,value):
        if plan.key not in self.available() or plan.at!=self.at+SECONDS:
            raise ValueError("Stale inspection")
        before=self.entropy()
        if plan.district:
            if type(value) is not District:
                raise ValueError("Invalid district observation")
            self.profile=RainEstimate.estimate(value.gauges)
            self.packet=value
            self.passive=value.outlets
            # These three coarse trunk readings only order later checks.
            ref,spill=order_inputs(self.profile)
            self.baseline=tuple(map(float,ref[0]))
            self.anomaly=bool(np.square((self.passive-ref[0])/SDS[PASSIVE]).sum()>16.)
            fit=np.linalg.norm((ref[1:]-self.passive)/SDS[PASSIVE],axis=1)
            self.priority=1.+1./(1.+fit)+.4*spill/(1.+spill)
            self.fine = self._refinement(value.sums)
            if self.fine is None:
                for j,trace in enumerate(value.sums):
                    self._observe(j,j,trace,PAIR_SD[j],PAIR[j])
            else:
                self.axis = precision.LOSS
                self.residuals = self.fine.residuals.reshape(len(PAIRS), -1)
            y=value.outlets
        else:
            y=local(value)
            i=plan.site
            if self.fine is not None:
                self.fine.observe(i,plan.mode,y)
            elif plan.mode == STANDARD:
                self._observe(GROUP[i],plan.key,y,LOCAL_SD[i],LOCAL[i])
            else:
                raise ValueError("Unsupported test setting")
            self.counts[i]+=1
        self.at=plan.at
        self.used.add(plan.key)
        self.spent+=plan.price
        self._refresh()
        self.log.append(dict(**plan.public(),reading=list(y),delta=before-self.entropy(),
                             posterior=self.mass.tolist()))

    def entropy(self):
        if self.fine is not None:
            return float(self.fine.bits.sum())
        return sum(b.entropy() for b in self.beliefs)

    def _refresh(self):
        self.joint=(self.fine.joint if self.fine is not None else
                    np.stack([b.posterior().reshape(SIZE,SIZE) for b in self.beliefs]))
        self.marginals=np.zeros((N,len(self.axis)))
        self.confidence=1.
        self.points=[]
        for (a,b),p in zip(PAIRS,self.joint):
            self.marginals[a],self.marginals[b]=p.sum(1),p.sum(0)
            sets=(p[0,0],p[1:,0].sum(),p[0,1:].sum(),p[1:,1:].sum())
            pick=int(np.argmax(sets))
            self.confidence*=float(sets[pick])
            if pick&1:
                self.points.append(a)
            if pick&2:
                self.points.append(b)
        self.points.sort()
        self.mass=np.r_[np.clip(1.-self.marginals[:,0],0.,1.),self.joint[:,0,0].prod()]
        self.best=int(np.argmax(self.mass[:N])) if self.packet and (self.points or not self.resolved) else CLEAR
        self._project()

    def _project(self):
        size=len(self.axis)
        # Preserve within-pair correlations when propagating belief to the
        # terrain. Independent permutations across physically distinct meters.
        count=20 if not self.available() else 8
        rng=np.random.default_rng(28017)
        columns=np.empty((count,N))
        for (i,j),p in zip(PAIRS,self.joint):
            idx=np.searchsorted(p.ravel().cumsum(),(rng.permutation(count)+.5)/count)
            columns[:,i]=self.axis[idx//size]
            columns[:,j]=self.axis[idx%size]
        samples,n=np.unique(columns,axis=0,return_counts=True)
        cases=tuple(Case.from_points((i,float(v)) for i,v in enumerate(row) if v) for row in samples)
        self.weights=n/count
        boundary=rain_line(self.profile,START+LIMIT+HORIZON)
        pipes=route(cases,boundary[:self.at+1],catchment=A*self.profile.weights())
        self.bank=SimpleNamespace(cases=cases,profile=self.profile,rain=boundary,
                                  pipes=pipes,surface=streets(pipes))

    def recovery_probability(self,sites,maximum):
        size=len(self.axis)
        m=int(np.searchsorted(self.axis,maximum,side="right"))
        chance=1.
        for (i,j),p in zip(PAIRS,self.joint):
            if i in sites or j in sites:
                chance*=float(p[:m if i in sites else size,:m if j in sites else size].sum())
        return min(1.,chance)

    def public(self):
        data=self.packet
        return dict(quality="normal",at=self.at,budget=CREDITS/10,spent=self.spent/10,
                    fixedCost=FIXED/10 if data else 0.,limit=LIMIT,elapsed=self.at-START,
                    count=len(self.log),maxVisits=CAP,status=self.status,confidence=self.confidence,
                    best=self.best,threshold=THRESHOLD,entropy=self.entropy(),posterior=self.mass.tolist(),
                    history=self.log.copy(),baseline=self.baseline,passive=self.passive,
                    initial=self.initial,anomaly=self.anomaly,consistent=self.consistent,multi=True,
                    points=self.points.copy(),gauges=data.gauges if data else (),
                    rainRates=self.profile.rates if data else (),pairs=PAIRS,seconds=TIMES,
                    paired=data.sums if data else (),losses=(self.marginals@self.axis).tolist() if data else [])
