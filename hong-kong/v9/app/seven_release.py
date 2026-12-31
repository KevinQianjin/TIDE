"""Preserve the incumbent's measured drain visits before any new acquisitions.

This policy does not run a second survey. It has just one observer, one
budget and a single transcript. A new choice is possible only after the
incumbent would have stopped and the original evidence rules still apply.
"""
from seven_observer import Acquisition, Search
from six_observer import Investigator
from six_priority import SixPriority
from seven_inverse import observability
from selection import MOBILE_LIMIT
from model_field import FIELD


class Reserved(Search):
    def __init__(self,mode,*,calibration=None,branch=None):
        self.preserving=False
        self.prefix=None
        self.reach=None
        super().__init__(mode,calibration=calibration,branch=branch)

    def accept(self,packet):
        if self.mode=="drain" and self.pending and self.pending["site"]==FIELD and self.use_pulse and packet:
            self.preserving=True
            row=Investigator.accept(self,packet)
            self.reach=observability(self.selector,self.field.obs[0])
            return self.report()
        return super().accept(packet)

    def dispatch(self):
        if not self.preserving:
            return super().dispatch()
        if not isinstance(self.field,SixPriority):
            raise RuntimeError("Unrecognised prefix controller")
        Investigator.dispatch(self)
        if self.pending is not None:
            return
        self.prefix=self.mobileCount
        if self.steps>=self.budget or self.mobileCount>=MOBILE_LIMIT:
            return
        self.preserving=False
        self.field=Acquisition(self.field,self.calibration,self.ranking)
        self.base.fleet.field=self.field
        self.recompute()
        return super().dispatch()

    def report(self):
        row=super().report()
        if self.reach is not None:
            s=row["selection"]
            s["observability"]=self.reach
            s["reservedVisits"]=self.mobileCount if self.prefix is None else self.prefix
        return row


def schedule():
    """Immutable, population-level thresholds. No session-specific parameters."""
    from common import DATA
    import numpy as np
    with np.load(DATA/"v7"/"drain-guard-policy.npz",allow_pickle=False) as d:
        if set(d.files)!={"acquisition"} or d["acquisition"].shape!=(4,):
            raise ValueError("Invalid drain policy")
        cut,late,temper,reward=map(float,d["acquisition"])
    if not (0<cut<1 and 1<=late<=4 and 0<=temper<=1 and 0<=reward<=1):
        raise ValueError("Invalid drain policy bounds")
    return cut,late,temper,reward


class Controller(Reserved):
    """The desktop and test observers share this public-only constructor."""
    def __init__(self,mode):
        if mode not in ("drain","supply"):
            raise ValueError("Unknown public network")
        super().__init__(mode,calibration=schedule() if mode=="drain" else None)
