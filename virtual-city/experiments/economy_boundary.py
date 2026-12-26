"""Replay the new shared-meter protocol in separate worker processes.

Reuse the original, fixed-width wire checks and complete preview / dispatch
comparison on disjoint plants. This leaves both original proofs untouched.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys
from types import FunctionType
sys.path.insert(0,str(Path(__file__).resolve().parent))
import service_boundary as base
from harbour.flood.hydro import Case, Pulse
from harbour.flood.metered import PulsedJob, LimitedJob

REFERENCES = ((1,0),(0,1),(1,1),(2,4),(3,7),(8,12),(1,31),(19,33))


def run(args):
    label, idx = args
    job = PulsedJob if label=="pulsed" else LimitedJob
    def fixture(i):
        if i>=0:
            return base.drains(i)
        points=Case.from_points((k,v) for k,v in zip((1,6),REFERENCES[idx],strict=True) if v)
        return Pulse(63+idx*15,idx),points
    env=dict(vars(base),drains=fixture,DrainJob=job)
    env["play_drains"]=FunctionType(base.play_drains.__code__, env, "play_drains",
                                    base.play_drains.__defaults__)
    check=FunctionType(base.cohort.__code__,env,"cohort")
    _,score=check(("drains",8*idx,8))
    return label,score


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--workers",type=int,default=3,choices=range(1,7))
    cli.add_argument("--write",action="store_true")
    args=cli.parse_args()
    doc=dict(synthetic=True,separateProcess=True,ignored=["episode"])
    with ProcessPoolExecutor(args.workers) as pool:
        for k,score in pool.map(run,((a,b) for a in ("pulsed","limited") for b in range(8))):
            group=doc.setdefault(k,{})
            for name,value in score.items():
                group[name]=group.get(name,0)+value
            print(k,group["pairs"],flush=True)
    for k in ("pulsed","limited"):
        assert doc[k]["differences"]==0 and doc[k]["distinctAnswersAfterDispatch"]==64
    path=base.ROOT/"reports/economy-boundary.json"
    content=(json.dumps(doc,indent=2)+"\n").encode()
    if args.write:
        path.write_bytes(content)
    assert path.read_bytes()==content
    print(doc)
