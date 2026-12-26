"""Black-box noninterference checks across different hidden drainage worlds.

Each pair receives identical allowed transcripts. Compare every decision, live
mesh, option and preview byte for byte. The private response must diverge only
after an explicit dispatch. This finite regression check is not a security proof.
"""
from __future__ import annotations
import argparse
import inspect
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app"))
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key]="1"
from harbour.flood.hydro import CASES, RAIN, Case, CLEAR
from harbour.flood.inference import Agent, catalog
from harbour.flood.judge import Instruments, Run
from harbour.flood.session import FloodSession


def serialise(s):
    snapshot=s.snapshot()
    assert snapshot.pop("episode")  # unrelated random concurrency token
    assert snapshot["validation"] is None
    out=json.dumps(snapshot,allow_nan=False,separators=(",",":"),sort_keys=True)
    for forbidden in ("seed","actual","case","judge","answer","private","loss","truth","row"):
        if '"'+forbidden+'":' in out:
            raise AssertionError("Private field escaped before intervention")
    return out


def transcript(profile, case, seed):
    private=Run.build((case,),profile)
    port=Instruments(private,0,seed)
    passive=port.detect()
    a=Agent(catalog(profile),passive)
    sequence=[]
    while (plan:=a.choose()) is not None:
        value=port.measure(plan)
        sequence.append((plan.key,plan.at,value))
        a.accept(plan,value)
    return passive,sequence


def replay(profile, case, seed, passive, sequence, full):
    entries=iter(sequence)
    def detect(port):
        return passive
    def measure(port,plan):
        k,t,x=next(entries)
        assert plan.key==k and plan.at==t
        return x
    tape=[]
    with patch.object(Instruments,"detect",detect),patch.object(Instruments,"measure",measure):
        session=FloodSession(profile,case,seed)
        tape.append(serialise(session))
        while session.pending is not None:
            session.inspect()
            tape.append(serialise(session))
        assert len(tape)==1+len(sequence)
        if full:
            session.predict()
            tape.append(serialise(session))
            for key in session.forecast.options:
                session.preview(key)
                tape.append(serialise(session))
            key=session.forecast.choice
            session.preview(key)
            tape.append(serialise(session))
            session.execute(key)
            assert session.validation["site"]==case.site
            assert session.validation["loss"]==case.loss
    return tape


def run(small=False):
    assert set(inspect.signature(Agent).parameters)=={"public","passive","quality"}
    report=dict(schema=1, profiles=0, paired=0, fullPairs=0, publicSnapshots=0,
                mismatchedSnapshots=0, ignoredField="episode", violations=0)
    for profile in range(1 if small else len(RAIN)):
        case=Case((9+profile)%12,71.4)
        passive,sequence=transcript(profile,case,26+profile)
        reference=replay(profile,case,1,passive,sequence,True)
        for i,other in enumerate(CASES[:3] if small else CASES):
            full=i==0 or not small and i==1+12*((profile+5)%12)
            actual=replay(profile,other,10097+i,passive,sequence,full)
            expected=reference if full else reference[:len(sequence)+1]
            report["paired"]+=1
            report["publicSnapshots"]+=len(actual)
            report["fullPairs"]+=int(full)
            report["mismatchedSnapshots"]+=sum(a!=b for a,b in zip(actual,expected,strict=True))
            report["violations"]+=int(actual!=expected)
        catalog.cache_clear()
        report["profiles"]+=1
        print(f"Profile {profile+1}: {report['paired']} alternate hidden worlds",flush=True)
    if report["violations"]:
        raise AssertionError(report)
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--release",action="store_true")
    args=parser.parse_args()
    result=run()
    print(result)
    data=json.dumps(result,indent=2)+"\n"
    ref=ROOT/"reports"/"flood-boundary.json"
    if args.release:ref.write_text(data,encoding="utf8",newline="\n")
    else:
        if ref.read_bytes()!=data.encode("utf8"):raise SystemExit("Boundary evidence differs")
        print("PASS  No public-state differences before verification.")
