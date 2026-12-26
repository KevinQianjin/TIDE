"""The simulation owns the settings. The observer lives in supply_inference."""
from __future__ import annotations
import secrets
import numpy as np

from . import hydraulics as h
from .mapped import choose
from .supply_bank import NetworkCase
from .supply_zones import SiteCase,CENTRE,SIGMA,measure
from .channel import Channel
from .session import Settings, Session


class Instruments:
    """Private hydraulic solver. Exposes one paid, noisy observation at a time."""
    def __init__(self,case,seed):
        self.case=case
        self.raw=h.solve((case,))
        streams=np.random.SeedSequence(seed).spawn(3)
        self.district=np.random.default_rng(streams[2])
        self.fresh=True
        self.noise=np.random.default_rng(streams[0])
        self.post=np.random.default_rng(streams[1])

    def observe(self,probe):
        meter=h.PROBES[probe]
        valve=h.solve((self.case,),meter.valve)
        pressure=self.raw.pressure[0,meter.site]
        q=self.raw.flow[0,list(meter.meters)].sum()
        normal=np.array([pressure,q,valve.pressure[0,meter.site]-pressure])+self.noise.normal(size=3)*h.BASE_SIGMA
        if self.fresh:
            if probe!=CENTRE:
                raise ValueError("Read the shared meters at the central station first")
            self.fresh=False
            # A separate instrument circuit. Only seven aggregate flow readings
            # leave it, never their decomposition, demand, or emitter codes.
            return np.r_[normal,self.district.normal(measure(self.case),SIGMA)]
        return normal

    def verify(self,targets,estimated_load):
        # Dispatch is fixed before validation. No oracle repairs: a mistaken
        # dispatch cannot remove a leak elsewhere in the district.
        original=self.case
        after=(original.repaired(targets) if isinstance(original,SiteCase) else
               NetworkCase(original.mask&~targets,original.load,original.level))
        # The reference is fixed by the observer's final estimate. The
        # withheld demand is used only to run the before/after simulator.
        healthy=NetworkCase(0,estimated_load,0)
        solved=h.solve((original,after,healthy))
        def state(i,case):
            return dict(**case.public(),pressure=solved.pressure[i].tolist(),
                        leaks=solved.leaks[i].tolist(),flow=solved.flow[i].tolist())
        before,remaining=state(0,original),state(1,after)
        # Three fresh pairs of sensors at the source and the central junction.
        readings=self.post.normal([solved.pressure[1,5],solved.flow[1,0]],h.BASE_SIGMA[:2],(3,2))
        reference=[float(solved.pressure[2,5]),float(solved.flow[2,0])]
        z=np.abs(readings.mean(0)-reference)*np.sqrt(3)/h.BASE_SIGMA[:2]
        checks=dict(probe=5,estimatedLoad=estimated_load,readings=readings.tolist(),reference=reference,
                    afterFlow=float(solved.flow[1,0]),beforeFlow=float(solved.flow[0,0]),
                    restored=bool(np.max(z)<=3.5),residualFlow=float(solved.leaks[1].sum()),
                    beforePressure=float(solved.pressure[0].min()),
                    afterPressure=float(solved.pressure[1].min()),
                    requested=[i for i in range(h.N) if targets&(1<<i)],
                    fixed=[i for i in original.sites if targets&(1<<i)],remaining=after.sites)
        return before,remaining,checks


class SupplyJob(Session):
    """One setup, blind sensing and an explicitly confirmed service visit."""
    phone=False
    mapped=True
    LIMIT=14

    def __init__(self,settings:Settings,*,seed=None,isolated=True):
        # No preference from the editing form passes to the observer.
        sites=choose(settings.site)
        if settings.mode!="map" or not sites or settings.load not in h.LOADS:
            raise ValueError("Choose leak locations and demand")
        levels=settings.levels
        if "levels" in settings.model_fields_set:
            if levels is None or "severity" in settings.model_fields_set or set(levels)!=set(settings.site.split("+")):
                raise ValueError("Exactly one size for each selected site is required")
        else:
            levels={s:settings.severity for s in settings.site.split("+")}
        case=SiteCase(tuple(levels.get(s,-1)+1 for s in h.SITES[:h.N]),settings.load)
        self.__port=Instruments(case,secrets.randbits(64) if seed is None else seed)
        self.settings=Settings(mode="map",budget=self.LIMIT,monitor=False)
        self.channel=Channel("supply",isolated=isolated)
        self.episode=secrets.token_urlsafe(10)
        self.records=[]
        self.result=self.pending=None
        self.waiting=False
        self._plan(self.channel.opening())

    def _plan(self,data):
        self.stats,self.rank,self.special=data["stats"],data["rank"],data["special"]
        self.recommend,self._next,self._replay=data["recommend"],data["next"],data["replay"]
        if self._next is None:
            self.channel.close()

    @property
    def available(self):
        if self.result or self.stats["stop"] or self.stats.get("conflict"):
            return []
        return (list(h.STANDARD) if self.used<self.LIMIT else [])+([] if self.has_extra else list(h.EXTRA))

    def snapshot(self):
        return dict(service=True,config=self.settings.model_dump(exclude={"site","severity","levels","load","seed"}),
                    episode=self.episode,summary=self.stats,records=self.records,allowed=self.available,
                    used=self.used,extra=self.has_extra,ranking=self.rank if self.result is None else [],
                    recommended=self.recommend if self.result is None else None,
                    advice=self.special if self.result is None else [],
                    cost=round(sum(r["cost"] for r in self.records),2),pending=self.pending,
                    waiting=False,result=self.result)

    def commit(self,k):
        if not self.recommend or k!=self.recommend["probe"]:
            raise ValueError("The observer chooses each visit")
        if self.pending or k not in self.available:
            raise ValueError("Measurement already committed")
        self.pending=self._next

    def run(self):
        if self.result is not None or self.pending is None:
            raise ValueError("Commit one measurement first")
        observed=self.__port.observe(self.pending["probe"])
        before=self.stats["entropy"]
        self._plan(self.channel.send(observed.tolist()))
        zone={"district":observed[3:].tolist()} if len(observed)>3 else {}
        observed=observed[:3]
        self.records.append(dict(**self.pending,**zone,step=len(self.records)+1,reading=observed.tolist(),
                                 error=(observed-self.pending["mean"]).tolist(),alarm=False,
                                 before=before,summary=self.stats))
        self.pending=None

    def reveal(self,*args,**kwargs):
        raise ValueError("Finish the inspection and verify the action")

    def change(self,*args,**kwargs):
        raise ValueError("The supply map is sealed")

    def repair(self):
        if self.result is not None or self.pending or not self.records or self.available:
            raise ValueError("Finish the inspection before checking the repair")
        unresolved=not self.stats["stop"]
        targets=0 if unresolved else self.stats["index"]
        estimated_load=h.LOADS[int(np.argmax(self.stats["loads"]))]
        truth,remaining,check=self.__port.verify(targets,estimated_load)
        matched=not unresolved and truth["key"]==self.stats["choice"]
        errors=[r["error"] for r in self.records if r["unused"]]
        self.result=dict(truth=truth,repair=remaining,verification=check,unresolved=unresolved,
                         correct=matched,equivalent=[],changes=[],rmse=np.sqrt(np.mean(np.square(errors),axis=0)).tolist(),
                         unseen=len(errors),initial=None,penalty=0 if matched else 45.,
                         replay=self._replay,
                         saved=86.4*max(0.,check["beforeFlow"]-check["afterFlow"]))
