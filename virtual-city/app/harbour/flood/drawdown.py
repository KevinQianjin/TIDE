"""Hydraulic transients for the service instrument, in millimetres.

The standard isolated test starts at 80% of diameter. Each trace uses
the same public storage and discharge solver as the city. There is no runoff
or upstream inflow. A regulated test uses a preset clean-water feed. Its water stays in the test circuit, so this
experiment cannot change the street forecast. Six shared loggers each provide
one summed trace. A paid retest isolates exactly one inlet.
"""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from .hydro import Case, CLEAR, N, STORES, route, START, FULL, SHAFT, MAXIMUM

PAIRS=((0,1),(2,3),(4,5),(6,7),(8,11),(9,10))
GROUP=np.empty(N,int)
for k,(left,right) in enumerate(PAIRS):
    GROUP[left]=GROUP[right]=k
TIMES=(3,6,10)
WEATHER_AT=(60,120,START)
RAIN_SD=2.5
FILL=80
STEPS=TIMES[-1]
REFERENCE=STORES[FILL].copy()
# Like-pipe pairs have identical responses when their sites are exchanged.
# Do not pass a separate per-side trace for either end of a shared meter.


def response(cases,sites=tuple(range(N))):
    """Only sample initial and subsequent water levels. No loss labels,
    conveyance factors, simulated capacities or echoes are sensor inputs.
    The selected starting states are solved as isolated copies.
    """
    indices=np.tile(np.asarray(sites,dtype=int),len(cases))
    # The one non-empty reach in each row has no incoming flow, even if it
    # would have other conduits upstream in the connected drainage network.
    branches=tuple(c for c in cases for _ in sites)
    rows=np.arange(len(branches))
    water=np.zeros((len(rows),N))
    water[rows,indices]=REFERENCE[indices]
    flow=route(branches,np.zeros(STEPS+1),checkpoint=(water,0.,0.))
    first=flow.depths(0)[rows,indices]
    after=flow.depths(list(TIMES))[:,rows,indices]
    return (1000.*(first-after).T).reshape(len(cases),len(sites),len(TIMES))


# A second setting of the isolated test rig. At design discharge the
# regulated feed leaves a 350 mm fall in 10 s. With slower discharge the
# level can rise by at most 420 mm. No feedback from the unknown site.
STANDARD = "standard"
REGULATED = "regulated"
FREEBOARD = .420
DROP = .350


def regulated(cases, site):
    """One isolated ten-second test. Input and returned levels are distinct.

    A full shaft concentrates storage change in the shaft cross section.
    An open-loop feed keeps a clear reach above the crown during the test.
    The one-second forcing is a unit multiplier on the fixed feed (m³/s).
    Excess water goes to the solver's spill ledger. A clipped trace is
    ambiguous and may need a separate paid standard test.
    """
    if not 0 <= site < N:
        raise ValueError("Unknown test reach")
    water = np.zeros((len(cases), N))
    water[:, site] = MAXIMUM[site] - SHAFT * FREEBOARD
    feed = np.zeros(N)
    feed[site] = max(0., FULL[site] - SHAFT * DROP / STEPS)
    flow = route(cases, np.ones(STEPS + 1), checkpoint=(water, 0., 0.), catchment=feed)
    first = flow.depths(0)[:, site]
    later = flow.depths(list(TIMES))[:, :, site]
    return 1000. * (first - later).T


def pooled(traces):
    return traces[np.asarray(PAIRS)].sum(1)


NORMAL=response((Case(CLEAR,0),))[0]
# Instruments measure millimetres, with a fixed noise floor and wider
# tolerances for larger conduits. Calibration does not depend on the case.
LOCAL_SD=np.broadcast_to(np.maximum(1.,.032*NORMAL[:,2:]),(N,3)).copy()
PAIR_SD=np.broadcast_to(np.maximum(1.35,.015*pooled(NORMAL)[:,2:]),(len(PAIRS),3)).copy()
for constant in (NORMAL,LOCAL_SD,PAIR_SD,GROUP,REFERENCE):
    constant.flags.writeable=False


def _fixed(values,shape,limit):
    a=np.asarray(values)
    if (a.shape!=shape or a.dtype.kind not in "iuf" or not np.isfinite(a).all()
            or np.max(abs(a))>limit):
        raise ValueError("Invalid hydraulic instrument sample")
    return a.astype(float)


def rows(values):
    return tuple(tuple(map(float,row)) for row in values)


def local(values):
    return tuple(map(float,_fixed(values,(3,),500.)))


@dataclass(frozen=True,slots=True)
class District:
    """A fixed-width report available only after the first paid request."""
    gauges:tuple[tuple[float,...],...]
    outlets:tuple[float,...]
    sums:tuple[tuple[float,...],...]

    def __post_init__(self):
        a=_fixed(self.gauges,(3,N),300.)
        if a.min()<0:
            raise ValueError("Invalid rain gauge")
        object.__setattr__(self,"gauges",rows(a))
        object.__setattr__(self,"outlets",tuple(map(float,_fixed(self.outlets,(3,),2500.))))
        object.__setattr__(self,"sums",rows(_fixed(self.sums,(len(PAIRS),3),900.)))
