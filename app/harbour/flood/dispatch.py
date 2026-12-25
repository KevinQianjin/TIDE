"""Meter, decision and verification are separate stages of a sealed service."""
from __future__ import annotations
import base64
import secrets
from types import SimpleNamespace
import numpy as np

from ..channel import Channel
from .blind import DISTRICT,REMOTE,Request
from .drawdown import District,local,STANDARD
from .forecast import WAIT,forward,joint_error
from .hydro import A,FULL,START
from .maintenance import Method,assess
from .plant import Plant,ObservationPort
from .presentation import geometry,timeline


def encode_reading(plan,value):
    # Fixed precision, fixed width. No parameters, identifiers, locations,
    # latent fields or random seeds are serialised to the policy.
    if plan.district:
        if type(value) is not District:
            raise ValueError("District report required")
        signals=(*value.gauges,value.outlets,*value.sums)
        return [int(round(10*v)) for row in signals for v in row]
    return [int(round(10*v)) for v in local(value)]


class DrainJob:
    def __init__(self,weather,case,*,seed=None,isolated=True):
        self.channel=Channel("drains",isolated=isolated)
        self._trial=Plant.build(weather,case)
        self._instruments=ObservationPort(self._trial,secrets.randbits(64) if seed is None else seed)
        self.forecast=self.selected=self.validation=self.comparison=None
        self.episode=secrets.token_urlsafe(9)
        self._load(self.channel.opening())

    @property
    def agent(self):
        # Only the offline test harness opts into in-process execution.
        if not self.channel.local:
            raise AttributeError("Interactive policies are in separate processes")
        return self.channel.local.policy

    def _load(self,data):
        self.report=data["agent"]
        self.scene=data["scene"]
        self.instruments=data["instruments"]
        raw=data["pending"]
        self.pending=None
        if raw is not None:
            k=DISTRICT if raw["kind"]=="district" else REMOTE+raw["site"]
            self.pending=Request(k,raw["at"],raw["gain"],tuple(raw["expected"]),tuple(raw["sd"]),
                                 raw["purpose"],raw.get("mode",STANDARD))
        self.phase="diagnose" if self.pending else "diagnosed"

    def inspect(self,instrument=None):
        if instrument is not None:
            raise ValueError("The observer chooses each visit")
        if self.phase!="diagnose" or self.pending is None:
            raise ValueError("No pending visit")
        locked=self.pending
        reading=self._instruments.measure(locked)
        self._load(self.channel.send(encode_reading(locked,reading)))

    def predict(self):
        if self.phase!="diagnosed":
            raise ValueError("Complete the investigation first")
        data=self.channel.send([])
        # The policy terminates before the operator sees the four alternatives.
        self.channel.close()
        plan=data["forecast"]
        self.forecast=SimpleNamespace(choice=plan["recommended"],options={o["id"]:o for o in plan["options"]},
                                      runs=data["scenes"],public=plan)
        self.selected="wait"
        self.comparison=self.scene=self.forecast.runs["wait"]
        self.phase="forecast"

    def preview(self,key):
        if self.phase not in ("forecast","preview") or key not in self.forecast.runs:
            raise ValueError("Choose a simulated action")
        self.scene=self.forecast.runs[key]
        self.selected=key
        self.phase="preview"

    def execute(self,key):
        if self.phase!="preview" or self.selected!=key or not self.channel.closed:
            raise ValueError("Preview this method before dispatch")
        guess=self.forecast.options[key]
        private=self._trial
        action=WAIT if key=="wait" else Method(key,guess["site"],tuple(guess.get("sites",())[1:]))

        def replay(method):
            return forward(private.cases,np.ones(1),private.boundary,self.report["at"],
                           private.pipes,private.surface,np.array([0]),method)

        actual=replay(action)
        untreated=replay(WAIT) if action!=WAIT else actual
        result=assess(actual)
        case=private.cases[0]
        # Compare against the actual distributed forecast, to its 1 mm resolution.
        predicted=np.frombuffer(base64.b64decode(self.scene["depths"]),dtype="<u2").reshape(
            actual.surface.depth[:,0].shape)/1000.
        rates=private.pipes.rain[START]*private.pipes.catchment/A
        sites={i for i,_ in case.points}
        left=np.maximum(0.,100*(1.-actual.pipes.after[0]/FULL))
        remaining=[i for i in sorted(sites) if left[i]>.0001]
        soundings,flagged=self._instruments.recheck(actual.pipes.after[0])
        resolved=self.report["status"] in ("located","clear")
        self.validation=dict(site=case.site,loss=case.loss,points=[dict(site=i,loss=v) for i,v in case.points],
             actual=result,untreated=assess(untreated),error=abs(guess["peak"]-result["peak"]),
             matched=set(self.report["points"])==sites if resolved else None,
             fieldMae=float(np.abs(predicted-actual.surface.depth[:,0]).mean()),
             gaugeMae=float(np.abs(rates-np.array(self.report["rainRates"])).mean()),
             budget=joint_error(actual.pipes,actual.surface)[1],controlBudget=joint_error(untreated.pipes,untreated.surface)[1],
             cleared=not remaining,clearedSites=sorted(sites-set(remaining)),remaining=remaining,
             afterLoss=left.tolist(),recheck=soundings,flagged=flagged,actualRain=rates.tolist())
        self.scene=timeline(actual)
        self.comparison=timeline(untreated)
        self.phase="verified"
        self.forecast.runs.clear()

    def snapshot(self):
        return dict(episode=self.episode,service=True,synthetic=True,phase=self.phase,agent=self.report,
                    pending=self.pending.public() if self.pending else None,instruments=self.instruments,
                    geometry=geometry(),scene=self.scene,selected=self.selected,
                    forecast=self.forecast.public if self.forecast else None,
                    validation=self.validation,comparison=self.comparison if self.selected!="wait" else None)
