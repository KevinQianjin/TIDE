"""Post-opening decision screen. No new active or mobile instrument calls.

1. A capacity calculation for replacing only a mechanically guaranteed final
   paid visit. The hypothetical agent gets perfect information and always
   passes the mobile proof, so this is deliberately generous.
2. A separate ranking diagnostic using the final reports. These posterior
   shortlists have no budget and cannot justify a retrospective substitution.
"""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from collections import Counter
from math import ceil
from nine_score import records
from nine_stages import verify, PUBLIC, export, read
from nine_contract import supplement
from receipts import require
from selection import MOBILE_LIMIT
from blind_engine import LIMIT


def advisory(selection, value):
    """One step value with displacement penalty and a conservative tie rule.

    Existing scores are conditional model estimates, not frequencies. A
    displaced verification cannot produce more than one new confirmation.
    Compare the projected alternative against the incumbent's full fitted
    posterior mass. Every local action has identical time and unit price.
    Never dispatch a second probe; this function issues no commands.
    """
    incumbent=selection["alternatives"]
    ranking=value["priority"]
    if not ranking:
        require(not incumbent)
        return None
    current=incumbent[0]
    challenger=next(t for t in value["contrast"]["candidates"] if t["link"]==ranking[0])
    gain=challenger["projectedYield"]
    displacement=current["physical"]
    if gain-displacement<=1.e-8:
        return current["link"]
    return challenger["link"]


def evaluate(stages):
    stats=Counter()
    for stage in stages:
        for _,block,_ in records(stage,deep=True):
            for w in block:
                arm=w["arms"]["v8"]
                pred=arm["decision"]
                sel=pred["selection"]
                before=sel["reservedVisits"]
                end=arm["mobile"]
                require(end>=before and end<=MOBILE_LIMIT and arm["steps"]<=LIMIT)
                # Evaluate ranking from the locked report BEFORE examining
                # any labels for this record. No answers are model inputs.
                old=sel["hydraulicSearch"]["analysis"]
                v=supplement(arm)
                new=advisory(old,v)
                initial=old["alternatives"][0]["link"] if old["alternatives"] else None
                gold=set(w["missing"])
                known=gold&set(arm["detected"])
                require(known.isdisjoint(v["priority"]))
                missed=gold-known
                last=end>before and (end==MOBILE_LIMIT or arm["steps"]==LIMIT)
                if last:
                    require(arm["mobilePlan"][-1]==arm["plan"][-1])
                sacrificed=int(last and any(when==end for when,_ in arm["foundAt"]))
                possible=int(last and bool(missed) and not sacrificed)
                stats.update(worlds=1,missing=len(gold),confirmed=len(known),allSites=len(w["truth"]),
                            hits=arm["hits"],suffix=int(end>before),terminal=int(last),
                            positiveAtRisk=sacrificed,perfectSubstitutionGain=possible,
                            recommendations=int(new is not None),orderChange=int(new!=initial),
                            inReferenceTop1=int(initial in missed),inProposedTop1=int(new in missed),
                            correctChanges=int(new!=initial and new in missed),
                            harmfulChanges=int(new!=initial and initial in missed),
                            anyTopFive=len(set(v["priority"])&missed))
    return dict(stats)


def main(stage):
    verify()
    names=["screen","development","qualification"] if stage=="qualification" else ["fresh"]
    require(stage==names[-1] and read(PUBLIC/(stage+".json"))["go"] in (True,False))
    data=evaluate(names)
    original=read(PUBLIC/(stage+".json"))["totals"]
    for k,s in (("missing","missing"),("confirmed","recovered"),("worlds","cases"),
                ("inReferenceTop1","formerTop1"),("anyTopFive","uncertifiedTop5")):
        require(data[k]==original[s])
    optimistic=data["confirmed"]+data["perfectSubstitutionGain"]
    first=max(ceil(data["missing"]*.12),ceil(data["allSites"]*.5)-data["hits"]+data["confirmed"])
    out=dict(observed=data,idealForHardLimitOnly=optimistic,neededForJointMinimum=first,
        enoughForJointMinimum=optimistic>=first,awardedAdditionalDiagnoses=0,extraMeasurements=0,
        scope="A switch is constrained to a paid residual visit that must already be the last "
              "by a public hard cap. No upper claim for a different policy. Final suggestions are "
              "scored separately and never fed back into detection or used as evidence.")
    export(PUBLIC/("action-"+stage+".json"),out)
    print(out)


if __name__=="__main__":
    main(sys.argv[1])
