"""Sensor-only drain diagnosis, forecast and comparison of simulated service methods.

No API request, trial, operator setup or private sensor simulator is available here.
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np

from .forecast import Action, WAIT, forward, RETAIN
from .hydro import HORIZON, TIMES, FULL
from .blind import DrainObserver


@dataclass(frozen=True,slots=True)
class Method:
    """Capacity restored as a fraction of clean design conveyance.

    These are synthetic action assumptions. The simulator cannot infer material
    or actual cleaning requirements from echo intensity alone.
    """
    key: str
    site: int
    additional: tuple[int,...]=()

    @property
    def sites(self):
        return (self.site,*self.additional)

    @property
    def kind(self):
        return "pump" if self.key=="pump" else "clear"

    @property
    def restore(self):
        return .65 if self.key=="jet" else 1.

    @property
    def delay(self):
        travel=Action("clear",self.site,self.additional).delay
        return travel+(-25 if self.key=="jet" else 25)

    @property
    def pump_delay(self):
        return Action("pump",self.site).pump_delay if self.kind=="pump" else 0

    @property
    def cost(self):
        return (2 if self.key=="jet" else 5)*len(self.sites)+(6 if self.kind=="pump" else 0)


def assess(run):
    m=run.metrics()
    # Maintenance cost of leaving restricted conveyance, including after the
    # rain stops. This also scores a cheap but incomplete flushing attempt.
    fraction=np.maximum(0.,1.-run.pipes.after/FULL)
    residual=float(run.p@fraction.sum(1))
    pending=float(run.p@(fraction>.005).sum(1))
    m.update(residual=residual,remaining=pending,
             score=m["score"]+12.*residual+6.*pending)
    return m


MIN_CLEAR_PROBABILITY=.95


def completion(agent,method):
    """Posterior probability of fully restoring the proposed sites.

    This is a planning estimate under the simulated capacity recovery law.
    Use every paired state, retaining the correlation of two nearby sites.
    """
    if method.kind=="wait":
        return None
    if method.restore>=1.:
        return 1.
    return agent.recovery_probability(method.sites,100.*method.restore)


class ServicePlan:
    def __init__(self,agent:DrainObserver):
        if agent.available():
            raise ValueError("Finish the inspection first")
        order=np.argsort(-agent.weights)
        n=int(np.searchsorted(agent.weights[order].cumsum(),RETAIN))+1
        rows=order[:n]
        retained=float(agent.weights[rows].sum())
        p=agent.weights[rows]/retained
        bank=agent.bank
        cases=tuple(bank.cases[i] for i in rows)
        self.runs={}
        self.options={}

        def test(method):
            run=forward(cases,p,bank.rain,agent.at,bank.pipes,bank.surface,rows,method,retained)
            self.runs[method.key]=run
            chance=completion(agent,method)
            self.options[method.key]=dict(**assess(run),completion=chance,
                eligible=chance is None or chance>=MIN_CLEAR_PROBABILITY)

        test(WAIT)
        if agent.status=="located":
            if any(not agent.counts[i] for i in agent.points):
                raise ValueError("Every proposed service location needs an active scan")
            spill=p@self.runs["wait"].pipes.spill[1:].sum(0)
            first=max(agent.points,key=lambda i:(spill[i],agent.mass[i],-i))
            rest=tuple(i for i in agent.points if i!=first)
            for key in ("jet","mechanical","pump"):
                test(Method(key,first,rest))
        self.choice=min((k for k,o in self.options.items() if o['eligible']),key=lambda k:self.options[k]['score'])

    def public(self):
        return dict(options=list(self.options.values()),recommended=self.choice,horizon=HORIZON,
                    intervals=list(TIMES),eventThreshold=.01,minimumCompletion=MIN_CLEAR_PROBABILITY)
