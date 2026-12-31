"""Recompute every signed drainage frame from the verified observations.

Use only in the complete offline installation. The portable verifier retains
the previous commitment, signature, packet, decision and frame-hash checks.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import os
import argparse
import json
from nine_desktop import prepare
from nine_default import OBSERVER,USE_PROJECTION
from common import ROOT
import lowbox
from receipts import canonical,digest,require


def recompute(observations,decisions,sites,hardware,previous):
    """No settings, private state, grade, original rain profile or room."""
    from outlook_packet import solve
    plan,receipt=solve("drain",hardware,observations,decisions,sites)
    require(receipt==previous,"Forecast did not reproduce")
    require(digest(canonical(plan.summary()))==previous["summary"])
    require(all(len(series)==31 for series in receipt["frames"].values()))
    return dict(scenarios=len(receipt["frames"]),frames=sum(map(len,receipt["frames"].values())),
                summary=receipt["summary"],recalculated=True,extraReadings=0,
                conditionalProjectionEnabled=USE_PROJECTION)


def check(path,receipt=None):
    from blind_verify import verify_run
    values={}
    row=verify_run(path,True,receipt=receipt,verified_inputs=values)
    require(row["verification"] and row["reproduced"] and not lowbox.LIVE and not lowbox.OWNED)
    values.pop("truth")
    meta=values["meta"]
    require(meta["observer"]==OBSERVER,"Different observer")
    if meta["mode"]=="drain" and row["forecast"]=="ready":
        previous=dict(values["forecast"])
        require(previous.pop("prediction")==row["prediction"])
        row["routing"]=recompute(values["observations"],values["decisions"],values["prediction"]["sites"],
                                 meta["hardware"],previous)
    else:
        row["routing"]=dict(recalculated=False,mode=meta["mode"],status=row["forecast"])
    return row


if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("folder",type=Path)
    a.add_argument("--receipt",type=Path)
    args=a.parse_args()
    path=args.folder.resolve()
    receipt=args.receipt.resolve() if args.receipt else None
    os.chdir(ROOT)
    lowbox.enable_cleanup()
    require(prepare()==OBSERVER)
    print(json.dumps(check(path,receipt),indent=2))
