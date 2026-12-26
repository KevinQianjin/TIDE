"""The judge boundary and sequential experiment protocol."""
from __future__ import annotations
import secrets
from typing import Literal, Annotated
import numpy as np
from pydantic import BaseModel, ConfigDict, Field
from .hydraulics import CASES, ACTIONS, PROBES, STANDARD, EXTRA, catalog
from .agent import Observer, entropy, replay, LOSS

class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)
    mode: Literal["demo","challenge","lab","phone","map"]="demo"
    strategy: Literal["adaptive","eig","horizon","fixed","random","value"]="adaptive"
    seed:int=Field(0,ge=0,le=2147483646)
    budget:int=Field(8,ge=1,le=24)
    noise:float=Field(1.,ge=.25,le=4)
    monitor:bool=True
    site:str|None=None
    severity:int=Field(1,ge=0,le=2)
    levels:dict[str,Annotated[int,Field(ge=0,le=2)]]|None=Field(None,min_length=1,max_length=14)
    load:float=Field(1.,ge=.88,le=1.12)

def select_case(site,level=1,load=1.):
    if site is None:
        return secrets.randbelow(len(CASES))
    for i,c in enumerate(CASES):
        if c.key==site and c.load==load and (c.level==level or site=="OK" or "+" in site):
            return i
    raise ValueError("Unknown hidden scenario")

class Session:
    """A single sealed run. Do not serialize this object. Only snapshot() is public."""
    def __init__(self, settings:Settings):
        if settings.levels is not None:
            raise ValueError("Site-specific emitters belong to the supply service")
        self.settings=settings
        self.phone=settings.mode=="phone"
        self.mapped=settings.mode=="map"
        if self.mapped:
            from .mapped import catalog as full_catalog, choose
            if settings.severity!=1 or settings.load!=1.:
                raise ValueError("Map runs use nominal demand and matched emitters")
            self.__hidden=choose(settings.site)
            self.bank=full_catalog()
        else:
            self.bank=catalog()
            self.__hidden=None if self.phone else (select_case("QB") if settings.mode=="demo" else
                        select_case(settings.site,settings.severity,settings.load))
        self.__start=self.__hidden
        # Only the judge can inspect which rows agree with each phone observation.
        self.__compatibility=[]
        self.__changes=[]
        self.agent=Observer(settings.noise,settings.monitor,self.bank)
        self.rng=np.random.default_rng(settings.seed)
        self.pending=None
        self.waiting=False
        self.result=None
        self.records=[]
        self.episode=secrets.token_hex(6)
        self._plan()

    def _plan(self):
        self.stats=self.agent.assessment()
        self.rank=self.agent.rank(self.settings.strategy, random_seed=self.settings.seed)
        # Quote every available meter, including manually selected ones. A quote
        # never spends a visit. Suggest a portable one only for the twin case.
        self.special=[] if self.has_extra else sorted(
            self.agent._plans(self.agent.weights,list(EXTRA))[2],key=lambda p:-p["bits"])
        self.recommend=self.special[0] if self.special and self.stats["ambiguous"] else self.rank[0]

    @property
    def used(self):
        return sum(r["probe"] in STANDARD for r in self.records)
    @property
    def has_extra(self):
        return any(r["probe"] in EXTRA for r in self.records)
    @property
    def available(self):
        if self.result is not None: return []
        return (list(STANDARD) if self.used<self.settings.budget else []) + (list(EXTRA) if not self.has_extra else [])

    def snapshot(self):
        """The sealed view contains forecasts and observations, never any judge indices."""
        recommended=self.recommend if self.recommend["probe"] in self.available else None
        return dict(config=self.settings.model_dump(exclude={"site","load","severity","levels"}),episode=self.episode,
                    summary=self.stats,records=self.records,used=self.used,extra=self.has_extra,
                    allowed=self.available,ranking=self.rank if self.result is None else [],
                    recommended=recommended,advice=self.special if self.result is None and not self.has_extra else [],
                    cost=round(sum(r["cost"] for r in self.records),2),
                    pending=self.pending,waiting=self.waiting,result=self.result)

    def commit(self,k:int):
        if self.pending or k not in self.available:
            raise ValueError("Forecast already committed, station unavailable or run closed")
        self.pending=self.agent.forecast(k)
        self.pending["recommended"]=k==self.recommend["probe"]
        self.pending["bits"]=next((r["bits"] for r in self.rank if r["probe"]==k),None)
        if self.pending["bits"] is None:
            self.pending["bits"]=self.agent._plans(self.agent.weights,[k])[2][0]["bits"]

    def run(self):
        if self.result or self.waiting or self.pending is None:
            raise ValueError("Commit a forecast first")
        if self.phone:
            self.waiting=True
            return
        self._ingest(self.bank.grid[self.__hidden,self.pending["probe"]])

    def respond(self, raw):
        if self.result or not self.phone or not self.waiting or self.pending is None:
            raise ValueError("No phone observation requested")
        k=self.pending["probe"]
        x=np.asarray(raw,float)
        if x.shape!=(3,) or not np.isfinite(x).all():
            raise ValueError("Unsupported sensor reading")
        consistent=np.all(np.abs(catalog().grid[:,k]-x)<1.e-6,axis=1)
        if not np.any(consistent):
            raise ValueError("Inconsistent phone observations")
        self.__compatibility.append(consistent)
        self._ingest(x)

    def _ingest(self,raw):
        observed=np.asarray(raw)+self.rng.standard_normal(3)*self.agent.sigma
        self._accept_reading(observed)

    def _accept_reading(self,observed):
        before=self.stats["entropy"]
        k=self.pending["probe"]
        alarm=self.agent.update(k, observed)
        record=dict(**self.pending,step=len(self.records)+1,reading=observed.tolist(),
                    error=(observed-self.pending["mean"]).tolist(),alarm=alarm,
                    before=before,summary=self.agent.assessment())
        self.records.append(record)
        self.pending=None
        self.waiting=False
        self._plan()

    def change(self,site=None,level=1,load=1.):
        if self.phone or self.result or self.pending or not self.records or self.used>=self.settings.budget:
            raise ValueError("Change is allowed only between local observations")
        if self.__changes and self.__changes[-1]["after"]==len(self.records):
            raise ValueError("Measure before another change")
        if site is None and self.settings.mode=="demo":
            site="J03" if CASES[self.__hidden].key!="J03" else "J09"
        if self.mapped:
            from .mapped import choose
            if level!=1 or load!=1.:
                raise ValueError("Map runs use nominal demand and matched emitters")
            target=choose(site) if site is not None else 1<<secrets.randbelow(len(PROBES))
            if site is None and target==self.__hidden:
                target=0
        else:
            target=select_case(site,level,load)
            if site is None:
                while CASES[target].key==CASES[self.__hidden].key:
                    target=select_case(None)
        if target==self.__hidden: raise ValueError("Choose a different state")
        self.__changes.append(dict(after=len(self.records),previous=self.bank.cases[self.__hidden].public(),state=self.bank.cases[target].public()))
        self.__hidden=target
        # No message, timestamp or reset reaches the inference path.

    def reveal(self,index=None,history=None):
        if self.result or self.pending or not self.records:
            raise ValueError("Finish a measurement before revealing")
        if self.phone:
            if not isinstance(index,int) or not 0<=index<len(CASES): raise ValueError("Reveal on the paired phone")
            if history is None:
                history=[index]*len(self.records)
            if (len(history)!=len(self.records) or history[-1]!=index or
                    any(type(i) is not int or not 0<=i<len(CASES) or not mask[i]
                        for i,mask in zip(history,self.__compatibility,strict=True))):
                raise ValueError("The reveal conflicts with the observations")
            self.__hidden=index
            self.__start=history[0]
            self.__changes=[dict(after=j,previous=CASES[i].public(),state=CASES[k].public())
                            for j,(i,k) in enumerate(zip(history,history[1:]),1) if i!=k]
        elif index is not None:
            raise ValueError("Local judge already selected")
        truth=self.bank.truth(self.__hidden)
        equivalent=self.bank.members[self.bank.class_of[self.__hidden]]
        correct=self.stats["choice"]==truth["key"]
        actual=[r for r in self.records if r["unused"]]
        error=np.array([r["error"] for r in actual])
        # Evaluate change recovery retrospectively without feedback to the observer.
        rebuilt=Observer(self.settings.noise,self.settings.monitor,self.bank)
        masses=[]
        for rec in self.records:
            rebuilt.update(rec["probe"],rec["reading"])
            masses.append(np.bincount(self.bank.class_of,weights=rebuilt.weights,minlength=len(self.bank.members)))
        hazard=[]
        for i,change in enumerate(self.__changes):
            after=change["after"]
            end=self.__changes[i+1]["after"] if i+1<len(self.__changes) else len(self.records)
            detection=next((r["step"] for r in self.records[after:end] if r["alarm"]),None)
            state=change["state"]
            if self.mapped:
                from .mapped import choose
                target=self.bank.class_of[choose(state["key"])]
            else:
                target=self.bank.class_of[select_case(state["key"],state["level"],state["load"])]
            recovery=next((step for step in range(detection or end+1,end+1) if masses[step-1][target]>=.90),None)
            located=next((r["step"] for r in self.records[after:end] if detection and r["step"]>=detection and
                     r["summary"]["choice"]==state["key"] and r["summary"]["confidence"]>=.90),None)
            hazard.append({**change,"detected":detection,"recovered":recovery,"located":located})
        healthy=0 if self.mapped else select_case("OK",load=truth["load"])
        repaired=self.bank.truth(healthy)
        # Steady 24 h equivalent for this specific synthetic load, not a field forecast.
        saved=max(0.,(truth["flow"][0]-repaired["flow"][0])*86.4)
        self.result=dict(truth=truth, repair=repaired, saved=saved, unresolved=self.stats["ambiguous"], correct=correct, equivalent=[self.bank.cases[i].key for i in equivalent],
                        changes=hazard, rmse=np.sqrt((error*error).mean(axis=0)).tolist(),
                        unseen=len(actual), replay=bool(np.allclose(rebuilt.weights,self.agent.weights,atol=1e-12,rtol=0)),
                        penalty=0 if correct else LOSS,
                        initial=self.bank.cases[self.__start].public() if self.__start is not None else None)

def phone_catalog():
    """A phone may hold its private scenario locally, using this same public grid."""
    return {"candidates":[c.public() for c in CASES],"grid":catalog().grid.tolist()}
