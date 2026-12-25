"""Paired physical and acquisition ablations. Separate development episodes.

Each simulation uses the same three-level logger and every paid observation
is passed through ObservationPort. Perturbations add to its unchanged noise.
"""
import argparse
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))

from economy_eval import (scenario, plant, PulsedPlant, PulseOnly, ObservationPort, ROOT,
                          N, PAIRS, wilson, fingerprint)
from harbour.flood import manifold, drawdown
from harbour.flood.blind import DrainObserver
from harbour.flood.hydro import route
from harbour.flood.drawdown import LOCAL_SD, PAIR_SD, REGULATED, District

DEV = 900672915
RESERVE = manifold.RESERVE
GAPS = (0.,.005,.008,.01,.0125,.015,.02,.03)
LEFT = tuple(a for a,b in PAIRS)
RIGHT = tuple(b for a,b in PAIRS)
MODES = {"nominal":(RIGHT,6,0.,0.),"switch3":(RIGHT,3,0.,0.),"switch4":(RIGHT,4,0.,0.),
         "switch5":(RIGHT,5,0.,0.),"reversed":(LEFT,6,0.,0.),"originalOrder":(RIGHT,6,0.,0.),
         "offset":(RIGHT,6,0.,.5),"feed0.1":(RIGHT,6,.001,0.),"feed0.25":(RIGHT,6,.0025,0.),
         "combined":(RIGHT,6,.001,.5)}


MODES.update({f"gap{g}":(RIGHT,6,0.,0.) for g in GAPS if g!=RESERVE})


def reserve(mode):
    return float(mode[3:]) if mode.startswith("gap") else RESERVE


@lru_cache(maxsize=32)
def table(pulsed, switch, gap):
    # Cache is keyed by the entire public fixture. Do not reuse a curve
    # from a different pulse size when running the controlled ablation.
    with patch.object(manifold, "RESERVE", gap):
        return manifold.table.__wrapped__(pulsed,switch)


class Variation(PulseOnly):
    def _refinement(self, sums):
        pulsed, switch, _, _ = MODES[self.mode]
        return manifold.Belief(sums, self._prior(), table(pulsed,switch,reserve(self.mode)))

    def _choose_fine(self, *args):
        if self.mode=="originalOrder":
            return DrainObserver._choose_fine(self,*args)
        return super()._choose_fine(*args)


class TestRig(PulsedPlant):
    def loggers(self):
        def combined(cases):
            rows=[manifold.trace(cases,i,pulsed=self.pulsed,switch=self.switch,
                                 multiplier=self.feed[i]) for i in range(N)]
            return np.stack([rows[a]+rows[b] for a,b in PAIRS],axis=1)
        with patch("harbour.flood.metered.sums",combined), patch.object(manifold,"RESERVE",self.gap):
            return super().loggers()

    def pressure_test(self, site, mode):
        if mode!=REGULATED:
            return super().pressure_test(site,mode)
        def change(*args,**kwargs):
            kwargs["catchment"]=kwargs["catchment"]*self.feed[site]
            return route(*args,**kwargs)
        with patch.object(drawdown,"route",change):
            return super().pressure_test(site,mode)


def variants(i):
    weather,case,seed=scenario(DEV,"light",i)
    simple=plant(weather,case)
    rig=TestRig(simple.cases,simple.pipes,None,simple.boundary)
    rng=np.random.default_rng((DEV,i,512))
    feed=rng.normal(size=N)
    pair_bias=rng.normal(size=(len(PAIRS),1))
    local_bias=rng.normal(size=N)
    rows=[]
    for mode,(rig.pulsed,rig.switch,sd,offset) in MODES.items():
        rig.gap=reserve(mode)
        rig.feed=1.+feed*sd
        port=ObservationPort(rig,seed)
        a=Variation()
        a.mode=mode
        while p:=a.choose():
            reading=port.measure(p)
            if offset:
                if p.district:
                    reading=District(reading.gauges,reading.outlets,
                                     np.round(reading.sums+offset*pair_bias*PAIR_SD,1))
                else:
                    reading=tuple(np.round(reading+offset*local_bias[p.site]*LOCAL_SD[p.site],1))
            a.accept(p,reading)
        rows.append((int(a.resolved and a.points==[k for k,v in case.points]),len(a.log),
                     int(not a.resolved),1+len(case.points)+int(len(case.points)<N)))
    return rows


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--workers",type=int,default=6,choices=range(1,13))
    cli.add_argument("--write",action="store_true")
    args=cli.parse_args()
    t=time.perf_counter()
    rows=[]
    with ProcessPoolExecutor(args.workers) as pool:
        for r in pool.map(variants,range(1024),chunksize=4):
            rows.append(r)
            if len(rows)%256==0:
                print(len(rows),round(time.perf_counter()-t,1),flush=True)
    data=np.asarray(rows)
    report=dict(seed=DEV, files=fingerprint(), synthetic=True,
                perfectMean=float(data[:,0,3].mean()), groups={})
    for j,label in enumerate(MODES):
        exact,visits,abstain,_=data[:,j,:].sum(0).tolist()
        report["groups"][label]=dict(n=len(rows),exact=exact,abstain=abstain,
             mean=visits/len(rows),wilson95=wilson(exact,len(rows)))
        print(label,exact,visits/len(rows))
    path=ROOT/"reports"/"economy-controls.json"
    body=(json.dumps(report,indent=2)+"\n").encode()
    if args.write:
        path.write_bytes(body)
    assert path.read_bytes()==body


if __name__=="__main__":
    main()
