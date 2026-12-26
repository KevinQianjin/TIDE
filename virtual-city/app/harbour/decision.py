"""Independent policies. The web service starts a fresh interpreter per job.

stdin is a sequence of numeric JSON arrays. An opening decision is emitted
before any read. There is no environment, setup, history, method or answer
parameter. Once the final responses are produced this interpreter exits.
"""
from __future__ import annotations
import json
import math
import sys

def vector(x,n):
    if type(x) is not list or len(x)!=n or any(
        type(v) not in (int,float) or not math.isfinite(v) or abs(v)>1.e5 for v in x
    ):
        raise ValueError("Only numeric instrument readings accepted")
    return x


class DrainProgram:
    def __init__(self, kind="drains"):
        if kind == "drains":
            from .flood.blind import DrainObserver
            self.policy = DrainObserver()
        else:
            from .flood.economy import Acquisition, Limited
            self.policy = {"pulsed": Acquisition, "limited": Limited}[kind]()
        self.pending=self.policy.choose()
        self.forecast=None
        self.done=False

    def status(self):
        from .flood.presentation import live
        from .flood.blind import DISTRICT,REMOTE,FIXED,COST,SECONDS
        return dict(agent=self.policy.public(),pending=self.pending.public() if self.pending else None,
                    instruments=[dict(key=k,kind="district" if k==DISTRICT else "drawdown",
                                      site=-1 if k==DISTRICT else k-REMOTE,
                                      cost=(FIXED if k==DISTRICT else COST)/10,seconds=SECONDS)
                                 for k in self.policy.available()],scene=live(self.policy))

    def step(self,x):
        if self.done:
            raise ValueError("Decision closed")
        if self.pending:
            from .flood.drawdown import District,local
            if self.pending.district:
                vector(x,57)
                if any(type(v) is not int for v in x):
                    raise ValueError("Meter resolution is one tenth")
                fields=[v/10. for v in x]
                value=District([fields[i:i+12] for i in range(0,36,12)],fields[36:39],
                               [fields[i:i+3] for i in range(39,57,3)])
            else:
                vector(x,3)
                if any(type(v) is not int for v in x):
                    raise ValueError("Meter resolution is one tenth")
                value=local([v/10. for v in x])
            self.policy.accept(self.pending,value)
            self.pending=self.policy.choose()
            return self.status()
        vector(x,0)
        from .flood.maintenance import ServicePlan
        from .flood.presentation import timeline
        self.forecast=ServicePlan(self.policy)
        self.done=True
        return dict(forecast=self.forecast.public(),scenes={
            k:timeline(r) for k,r in self.forecast.runs.items()})


class SupplyProgram:
    LIMIT=14

    def __init__(self):
        from .supply_inference import SupplyObserver
        self.policy=SupplyObserver()
        self.records=[]
        self.done=False

    def status(self):
        from . import hydraulics as h
        a=self.policy
        stats=a.assessment()
        used=sum(k in h.STANDARD for k in a.recent)
        extra=any(k in h.EXTRA for k in a.recent)
        finished=stats["stop"] or stats.get("conflict")
        rank=a.plans() if used<self.LIMIT and not finished else []
        special=[] if not self.records or extra or finished else sorted(
            a._plans(a.weights,list(h.EXTRA))[2],key=lambda p:-p["bits"])
        preferred=special if stats["ambiguous"] or not rank else rank
        self.next=None
        replay=None
        if preferred:
            k=preferred[0]["probe"]
            self.next=dict(**a.forecast(k),recommended=True,bits=preferred[0]["bits"])
        else:
            import numpy as np
            from .supply_inference import SupplyObserver
            other=SupplyObserver()
            for k,reading in self.records:
                other.update(k,reading)
            replay=bool(np.allclose(a.weights,other.weights,rtol=0,atol=1.e-12))
            self.done=True
        return dict(stats=stats,rank=rank,special=special,
                    recommend=preferred[0] if preferred else None,next=self.next,replay=replay)

    def step(self,x):
        from .supply_zones import WIDTH
        vector(x,3 if self.records else WIDTH)
        if self.done or not self.next:
            raise ValueError("Meter unavailable")
        k=self.next["probe"]
        self.policy.update(k,x)
        self.records.append((k,x.copy()))
        return self.status()


def create(kind):
    return SupplyProgram() if kind == "supply" else DrainProgram(kind)


def main(kind):
    def emit(y):
        sys.stdout.write(json.dumps(y,ensure_ascii=True,allow_nan=False,separators=(",",":"))+"\n")
        sys.stdout.flush()
    job=create(kind)
    emit(job.status())
    while not job.done:
        raw=sys.stdin.buffer.readline(1025)
        if not raw:
            return
        if not raw.endswith(b"\n") or len(raw)>1024:
            raise ValueError("Oversized instrument packet")
        emit(job.step(json.loads(raw)))


if __name__=="__main__":
    main(sys.argv[1])
