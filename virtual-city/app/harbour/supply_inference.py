"""Blind supply observer. It sees no setup, simulator, episode or noise seed.

Three unknown demand states and independent off/small/medium/large emitters
at all 14 sites are allowed. The first central visit supplies seven aggregate
test flows plus the usual triplet. Further visits supply the triplet alone.
"""
from functools import lru_cache
from types import SimpleNamespace
import math
import numpy as np

from bbx.belief import ExactBelief
from bbx.contracts import WorldSpec, SensorConfig
from . import hydraulics as h
from .active import entropy, Predictive, Reading
from .agent import Observer
from .mapped import IMPACTS, RATE, SIZE
from .supply_zones import SiteCase, CENTRE, WIDTH, SURVEY, PRIOR_COUNT, candidates

RISK = .01


def name(mask):
    return "+".join(h.SITES[i] for i in range(h.N) if mask & (1<<i)) or "OK"


def compile_rows(cases,prior,opening=False):
    # Solve all the remaining hydraulic worlds at normal pressure and under
    # each public valve test. Opening predictions only need the central valve.
    n=len(cases)
    base=h.solve(cases)
    grid=np.zeros((n,len(h.PROBES),3))
    for v in ({h.PROBES[CENTRE].valve} if opening else sorted({p.valve for p in h.PROBES})):
        altered=h.solve(cases,v)
        for k,p in enumerate(h.PROBES):
            if p.valve!=v:
                continue
            grid[:,k,0]=base.pressure[:,p.site]
            grid[:,k,1]=base.flow[:,p.meters].sum(axis=1)
            grid[:,k,2]=altered.pressure[:,p.site]-base.pressure[:,p.site]
    codes=np.asarray([c.codes for c in cases],int)
    masks=(codes>0)@(1<<np.arange(h.N))
    loads=np.asarray([h.LOADS.index(c.load) for c in cases],int)
    # Swapping the two identical quay branches cannot be resolved by a
    # standard meter. The portable branch probe can distinguish the two.
    equivalent=codes.copy()
    equivalent[:,-2:]=np.sort(codes[:,-2:],axis=1)
    _,label=np.unique(np.c_[loads,equivalent],axis=0,return_inverse=True)
    return SimpleNamespace(cases=cases,grid=grid,pressure=base.pressure,flow=base.flow,
            masks=masks,codes=codes,loads=loads,class_of=label,class_size=np.bincount(label),
            rows=tuple(WorldSpec(label=f"sector-{i}") for i in range(n)),log_prior=prior)


@lru_cache(1)
def unmeasured():
    # Deterministic prior quadrature for the first preview and pressure map
    # only. Replaced entirely by the factorized likelihood at the first visit.
    rng=np.random.default_rng(31973)
    draws=rng.choice(4,(384,h.N),p=[1-RATE,*([RATE/3]*3)]).tolist()
    rows=tuple(SiteCase(tuple(row),load) for row in draws for load in h.LOADS)
    return compile_rows(rows,np.zeros(len(rows)),opening=True)


def strata(w,n):
    active=np.flatnonzero(w>1e-15)
    p=w[active]/w[active].sum()
    if len(active)<=n:
        return active,p
    q,c=np.unique(np.searchsorted(p.cumsum(),(np.arange(n)+.5)/n),return_counts=True)
    return active[q],c/n


class SupplyObserver(Observer):
    """Use noisy shared meters, then buy local evidence by gain per credit."""

    def __init__(self):
        self.mapped=True
        self.sigma=h.BASE_SIGMA.copy()
        self.sensor=SensorConfig(*self.sigma)
        self.counts=np.zeros(len(h.PROBES),int)
        self.recent=[]
        self.count=0
        self.conflict=False
        self.reset(unmeasured())

    def reset(self,public):
        self.public=public
        self.rows=public.rows
        self.log_prior=public.log_prior
        self.prior=ExactBelief(self.rows,self.predict,self.log_prior)
        self.belief=self.prior
        self.residual=np.zeros(len(self.rows))

    def predict(self,rows,probes):
        if rows is not self.rows:
            raise ValueError("Prediction requires the current anonymous hypotheses")
        return self.public.grid[:,list(probes),:]

    def update(self,probe,reading):
        y=np.asarray(reading,float)
        if (probe not in range(len(h.PROBES)) or self.conflict or
            (not self.count and probe!=CENTRE) or y.shape!=((3,) if self.count else (WIDTH,))
            or not np.isfinite(y).all() or (np.abs(y)>1.e5).any()):
            raise ValueError("Invalid station or meter channels")
        if not self.count:
            measured=candidates(y[3:])
            if measured is None:
                self.conflict=True
            else:
                self.reset(compile_rows(*measured))
        if not self.conflict:
            self.belief=self.belief.update(probe,Reading(tuple(y[:3])),self.sensor)
            self.residual+=np.square((self.public.grid[:,probe]-y[:3])/self.sigma).sum(1)
            df=3*(self.count+1)
            limit=df*(1.-2./(9*df)+4.5*math.sqrt(2./(9*df)))**3
            self.conflict=bool(self.residual.min()>limit)
        self.count+=1
        self.recent.append(probe)
        self.counts[probe]+=1
        return False

    def assessment(self):
        w=self.weights
        lib=self.public
        initial=not self.count or self.conflict
        if initial:
            n=IMPACTS.sum(1)
            locations=np.power(RATE,n)*np.power(1.-RATE,h.N-n)
            sizes=np.tile([1-RATE,*([RATE/3]*3)],(h.N,1))
            loads=np.full(len(h.LOADS),1./len(h.LOADS))
        else:
            locations=np.bincount(lib.masks,weights=w,minlength=SIZE)
            sizes=np.stack([np.bincount(col,weights=w,minlength=4) for col in lib.codes.T])
            loads=np.bincount(lib.loads,weights=w,minlength=3)
        i=int(locations.argmax())
        loc=1.-sizes[:,0]
        best=np.argsort(-locations,kind="stable")[:4]
        mass=np.bincount(lib.class_of,weights=w)
        winner=int(mass.argmax())
        portable=any(k in h.EXTRA for k in self.recent)
        different=float(w@(lib.codes[:,-2]!=lib.codes[:,-1]))
        twin=(not initial and different>=.90 and not portable)
        # A location decision never rests on the central survey alone.
        # Resolve size ambiguity where more visits are available, particularly
        # along the physically symmetric quays. The action threshold concerns
        # the full set, rather than a marginal confidence at a single site.
        sites=np.flatnonzero(IMPACTS[i])
        ok=not initial and self.count>=2 and 1.-locations[i]<=RISK
        grades_known=not len(sites) or bool(np.all(sizes[sites,1:].max(1)>=.95))
        stop=ok and ((not twin and grades_known) or self.count>=9 and not twin)
        # Retain a normalized single-number summary for the legacy common
        # size comparison. The live display uses all per-site marginals.
        grades=np.r_[locations[0],sizes[:,1:].mean(0)]
        grades[1:]*=(1.-grades[0])/max(1.e-300,grades[1:].sum())
        return dict(index=i,choice=name(i),confidence=float(locations[i]),risk=max(0.,float(1-locations[i])),
                    location=np.clip(loc,0.,1.).tolist(),healthy=float(locations[0]),ambiguous=bool(twin),
                    top=[dict(key=name(j),prob=float(locations[j])) for j in best],
                    classMass=float(mass[winner]) if not initial else 0.,
                    classSize=int(lib.class_size[winner]) if not initial else 0,
                    worlds=PRIOR_COUNT if initial else len(w),
                    entropy=(math.log2(len(h.LOADS))+h.N*entropy(sizes[0])) if initial else entropy(w),
                    hazard=0.,conflict=self.conflict,stop=bool(stop),grades=grades.tolist(),loads=loads.tolist(),
                    siteGrades=sizes.tolist(),pressure=(w@lib.pressure).tolist(),flow=(w@lib.flow).tolist())

    def forecast(self,k):
        w=self.weights
        vals=self.public.grid[:,k]
        ids,p=strata(w,1024)
        interval=Predictive(p,vals[ids],self.sigma).central90()
        ids,p=strata(w,128)
        valve=h.solve(tuple(self.public.cases[i] for i in ids),h.PROBES[k].valve)
        return dict(probe=k,mean=(w@vals).tolist(),interval=interval,
                    restricted=dict(pressure=(p@valve.pressure).tolist(),flow=(p@valve.flow).tolist()),
                    unused=not bool(self.counts[k]),cost=h.PROBES[k].cost+(SURVEY if not self.count else 0.))

    def plans(self):
        if not self.count:
            # The only station with the installed district manifold.
            return [dict(probe=CENTRE,bits=0.,cost=h.PROBES[CENTRE].cost+SURVEY,
                         value=0.,improvement=0.,score=0.)]
        probes=list(h.STANDARD)
        if self.count==1:
            probes.remove(CENTRE)
        w=self.weights
        _,_,rows=self._plans(w,probes)
        loc=w@(self.public.codes>0)
        for r in rows:
            r["score"]=r["bits"]/r["cost"]
        return sorted(rows,key=lambda r:(-round(r["score"],10),self.counts[r["probe"]],
                       -loc[r["probe"]],r["cost"],r["probe"]))
