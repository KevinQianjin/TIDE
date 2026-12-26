"""Inference on anonymous candidate rows. There is no judge, fault ID or RNG state here."""
from __future__ import annotations
from .active import Predictive, Reading, entropy, information
import math
import numpy as np
from bbx.belief import ExactBelief
from bbx.contracts import SensorConfig, WorldSpec
from .hydraulics import BASE_SIGMA, PROBES, STANDARD, EXTRA, ACTIONS, Catalog, catalog

STRATEGIES = ("adaptive", "eig", "value", "horizon", "random", "fixed")
LOSS = 45.0               # synthetic penalty units for recommending a wrong inspection
HAZARD = .018
ALARM = .90
RISK_LIMIT = .05

def norm(logp):
    hi = float(np.max(logp))
    v = np.exp(logp-hi)
    return v/v.sum(),float(hi+np.log(v.sum()))

class Observer:
    """A Bayesian posterior on steady states, driven only by public observations.

    Fixed-hazard model comparison: the candidate can persist or be re-drawn from the
    uniform prior. A strong change signal restarts the local stationary filter.
    Scoring may truncate negligible terms, Bayesian updates never do.
    """
    def __init__(self, noise=1., monitor=True, public:Catalog | None=None):
        self.public = public or catalog()
        self.sigma = BASE_SIGMA * noise
        self.sensor = SensorConfig(*self.sigma)
        self.monitor = monitor
        self.rows = tuple(WorldSpec(label=f"candidate-{i}") for i in range(len(self.public.grid)))
        self.ids = {v:i for i,v in enumerate(self.rows)}
        self.mapped = self.public.locations is None
        if self.mapped:
            from .mapped import RATE
            n=self.public.impacts.sum(1)
            self.log_prior = n * math.log(RATE)+(self.public.impacts.shape[1]-n)*math.log1p(-RATE)
            self.prior = ExactBelief(self.rows,self.predict,self.log_prior)
        else:
            self.prior = ExactBelief(self.rows,self.predict)
            self.log_prior = np.full(len(self.rows),-math.log(len(self.rows)))
        self.belief = self.prior
        self.recent = []
        self.counts = np.zeros(len(PROBES),int)
        self.last_change = 0.
        self.offset = 0
        self.count = 0

    def predict(self,rows,probes):
        vals = self.public.grid if rows is self.rows else self.public.grid[[self.ids[w] for w in rows]]
        return vals[:,list(probes),:]

    def update(self, probe:int, reading):
        raw=np.asarray(reading,float)
        if raw.shape!=(3,) or not np.isfinite(raw).all() or np.max(np.abs(raw))>1e5:
            raise ValueError("A sensor visit needs three finite measurements.")
        ll = -.5*np.square((self.public.grid[:,probe]-raw)/self.sigma).sum(axis=1)
        logw=self.belief._log_weights
        _,z=norm(logw)
        _,same=norm(logw-z+ll)
        _,fresh=norm(self.log_prior+ll)
        odds = fresh-same + math.log(HAZARD/(1-HAZARD))
        self.last_change = float(np.exp(-np.logaddexp(0.,-odds))) if self.count and self.monitor else 0.
        alarm = self.last_change>=ALARM
        if alarm:
            self.belief=self.prior
            self.recent=[]
            self.offset=self.count
        self.belief=self.belief.update(probe,Reading(tuple(raw)),self.sensor)
        self.count+=1
        self.recent.append(probe)
        self.counts[probe]+=1
        return alarm

    @property
    def weights(self):
        return self.belief.posterior()

    def forecast(self, k:int):
        """Marginal exact Gaussian-mixture quantiles by bisection."""
        means=self.public.grid[:,k]
        w=self.weights
        predicted=Predictive(w,means,self.sigma)
        avg,_=predicted.moments()
        limits=predicted.central90()
        valve = self.public.valves[PROBES[k].valve]
        preview = dict(pressure=(w @ valve.pressure).tolist(),flow=(w @ valve.flow).tolist())
        return dict(probe=k,mean=avg.tolist(),interval=limits,restricted=preview,
                    unused=bool(self.counts[k]==0), cost=PROBES[k].cost)

    def assessment(self):
        w=self.weights
        by_action=w if self.mapped else w@self.public.locations
        def name(i):
            return self.public.cases[i].key if self.mapped else ACTIONS[i]
        i=int(by_action.argmax())
        loc=w@self.public.impacts
        mass=np.bincount(self.public.class_of,weights=w,minlength=len(self.public.members))
        winner=int(np.argmax(mass))
        ordered=np.argsort(-by_action,kind='stable')[:4]
        twin=loc[-2]+loc[-1]
        if self.mapped:
            # Both branches can be leaking. Only exclusive alternatives need
            # a portable meter to break the symmetry.
            twin=w@np.abs(self.public.impacts[:,-2]-self.public.impacts[:,-1])
        return dict(index=i,choice=name(i), confidence=float(by_action[i]),risk=float(1-by_action[i]),
                    location=loc.tolist(), healthy=float(by_action[0]),
                    top=[dict(key=name(j),prob=float(by_action[j])) for j in ordered],
                    worlds=int(np.sum(w>1e-4)),entropy=entropy(w),
                    classMass=float(mass[winner]), classSize=len(self.public.members[winner]),
                    ambiguous=bool(twin>=.90 and abs(loc[-1]-loc[-2])<1e-7 and not any(k in EXTRA for k in self.recent)),
                    stop=bool(1-by_action[i]<=RISK_LIMIT), hazard=self.last_change,
                    flow=(w@self.public.normal.flow).tolist(),pressure=(w@self.public.normal.pressure).tolist())

    def _plans(self, probs, options, *, need_rows=False):
        """Plug-in approximation as in the original EIG selector, with expected action risk."""
        active=np.flatnonzero(probs>1.e-10)
        p=probs[active].copy()
        p/=p.sum()
        if self.mapped and len(active)>128:
            # Deterministic stratified draws for planning. All locations remain
            # in the exact posterior, forecasts, and final decision.
            q,c=np.unique(np.searchsorted(p.cumsum(),(np.arange(128)+.5)/128),return_counts=True)
            active=active[q]
            p=c/128.
        base=entropy(p)
        grid=self.public.grid[active][:,options,:]/self.sigma
        loss0=LOSS*(1-float(np.max(p if self.mapped else p@self.public.locations[active])))
        outcomes=[]
        for j, k in enumerate(options):
            x=grid[:,j]
            ig,post=information(p,x,base)
            success=(post if self.mapped else post @ self.public.locations[active]).max(axis=1)
            gain=loss0-LOSS*(1-float(p@success))
            cost=PROBES[k].cost
            record=dict(probe=k,bits=ig,cost=cost,value=gain-cost,improvement=gain)
            if need_rows:
                record["_post"]=post
            outcomes.append(record)
        return active, p, outcomes

    def rank(self, mode="adaptive", *, all_options=False, random_seed=0, no_repeat=False):
        if mode not in STRATEGIES: raise ValueError("Unknown strategy")
        w=self.weights
        opts = list(range(len(PROBES))) if all_options else list(STANDARD)
        if no_repeat: opts=[k for k in opts if not self.counts[k]] or opts
        active,p,rows=self._plans(w,opts,need_rows=mode=="horizon")
        rng=np.random.default_rng((random_seed,self.count,710))
        random_first=int(rng.integers(len(opts))) if mode=="random" else -1
        akey=w if self.mapped else w@self.public.locations
        confident=akey.max()>.85 or (w@self.public.impacts)[-2:].sum()>.85
        for order,row in enumerate(rows):
            k=row["probe"]
            bits=row["bits"]
            # Under an almost resolved hypothesis explore places where a change
            # drawn from the public prior would have been visible to this instrument.
            data=self.public.grid[:,k]
            mu=w@data
            distance=np.linalg.norm((data-mu)/self.sigma,axis=1)
            watch=float(np.minimum(distance/5.,1.).mean())
            row["monitor"]=watch
            row["extra"]=PROBES[k].extra
            if mode=="random":
                score=1.0 if order==random_first else float(rng.random())
            elif mode=="fixed":
                score=-((k-self.count)%len(opts))
            elif mode=="value":
                score=row["value"]
            elif mode=="adaptive":
                cooldown=.42 if k in self.recent[-3:] else 1.0
                score=bits/row["cost"] + (.44 if confident else .015)*watch*cooldown
            else:
                score=bits
            row["score"]=float(score)
        if mode=="horizon":
            # Approximate two-visit lookahead: integrate six posterior quantile outcomes
            # for the three best first visits. No samples from the hidden site.
            candidates=sorted(rows,key=lambda r:-r["bits"])[:3]
            ix=np.searchsorted(np.cumsum(p),(np.arange(6)+.5)/6.)
            for row in candidates:
                total=0.
                for i in ix:
                    updated=np.zeros_like(w)
                    updated[active]=row["_post"][i]
                    next_rows=self._plans(updated,[k for k in opts if k!=row["probe"]])[2]
                    total+=max((r["bits"] for r in next_rows),default=0.)
                row["score"]+=.83*total/len(ix)
            for row in rows:
                row.pop("_post",None)
        return sorted(rows,key=lambda r:(-r["score"],r["probe"]))

def replay(records, noise=1., monitor=True, public=None):
    agent=Observer(noise,monitor,public)
    for row in records:
        agent.update(row["probe"],row["reading"])
    return agent
