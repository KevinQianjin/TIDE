"""Reconcile the independent blind-service evaluation against its individual trials."""
from __future__ import annotations
from collections import Counter
import csv
import importlib.util
import json
from pathlib import Path

import pytest
from harbour.hydraulics import PROBES
from harbour.supply_zones import SURVEY
from harbour.flood.drawdown import PAIRS

ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/"reports"
SPEC=importlib.util.spec_from_file_location("service",ROOT/"experiments"/"service.py")
service=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(service)


@pytest.fixture(scope="module")
def results():
    doc=json.loads((REPORT/"service.json").read_bytes())
    with (REPORT/"service.csv").open(encoding="utf-8",newline="") as source:
        rows=list(csv.DictReader(source))
    assert doc["trialID"]=="independent-service-v6" and doc["supplySeed"]==95305781 and doc["synthetic"] and doc["seed"]==88432771
    assert Counter(r["task"] for r in rows)==service.SETS
    return doc,{key:[r for r in rows if r["task"]==key] for key in service.SETS}


def check_totals(group,rows,key):
    n=len(rows)
    def total(column):
        return sum(float(r[column]) for r in rows)
    assert group["n"]==n and group["exact"]==total("exact")
    assert group["abstain"]==total("abstain")
    assert group["wrong"]==n-total("exact")-total("abstain")
    assert group["meanVisits"]==pytest.approx(total("visits")/n)
    assert group["meanCost"]==pytest.approx(total("cost")/n)
    assert group["complete"]==sum(int(r["remaining"])==0 for r in rows)
    assert group["postCheckAgreement"]==sum(bool(int(r["remaining"]))==bool(int(r["flag"])) for r in rows)
    if key=="supply":
        assert group["load"]==sum(r["load"]==r["guessedLoad"] for r in rows)
        assert group["grade"]==total("allGrades")
        assert group["gradeHits"]==total("gradeHits")
        assert group["gradeSites"]==total("count")
        mixed=[r for r in rows if len(set(r["grade"].split()))>1]
        assert group["mixed"]==len(mixed)
        assert group["mixedExact"]==sum(int(r["exact"]) for r in mixed)
        assert group["mixedGrade"]==sum(int(r["allGrades"]) for r in mixed)
        assert group["saved"]==pytest.approx(total("saved")/n)
        return
    assert group["randomExact"]==total("randomExact")
    assert group["randomCost"]==pytest.approx(total("randomCost")/n)
    assert group["saving"]==pytest.approx(1-total("cost")/total("randomCost"))
    assert group["methods"]==Counter(r["option"] for r in rows)
    assert group["maeCm"]==pytest.approx(total("absoluteErrorCm")/n)
    assert group["peakBefore"]==pytest.approx(total("untreatedCm")/n)
    assert group["peakAfter"]==pytest.approx(total("afterCm")/n)
    assert group["maxBalance"]==max(float(r["balance"]) for r in rows)<.001
    assert group["otherAvailable"]==sum(int(r["count"])<12 for r in rows)
    assert group["checkedOther"]==total("checkedOther")
    assert group["paired"]==total("paired")
    assert group["firstMiss"]==sum(r["firstProbe"] not in r["sites"].split("+") for r in rows)
    for prefix,stat in (("","f1"),("base","untreatedF1")):
        tp,fp,fn=(total(prefix+c) for c in ("tp","fp","fn"))
        if tp+fp+fn:
            assert group[stat]==pytest.approx(2*tp/(2*tp+fp+fn))
        else:
            assert group[stat] is None


@pytest.mark.parametrize("key",list(service.SETS))
def test_service_reconciliation_and_independent_costs(results,key):
    report,all_rows=results
    rows=all_rows[key]
    assert list(map(lambda x:int(x["id"]),rows))==list(range(service.SETS[key]))
    check_totals(report[key],rows,key)
    if key!="clear":
        for label,one in (("single",True),("multiple",False)):
            subset=[r for r in rows if (r["count"]=="1")==one]
            check_totals(report[key][label],subset,key)
    for row in rows:
        sites=set(map(int,row["sites"].replace("+"," ").split()))
        n=int(row["count"])
        assert n==len(sites)
        assert 0<=int(row["exact"])+int(row["abstain"])<=1
        if key=="supply":
            probes=list(map(int,row["probes"].split()))
            assert len(probes)==int(row["visits"])<=15
            assert sum(PROBES[k].extra for k in probes)<=1
            assert float(row["cost"])==pytest.approx(sum(PROBES[k].cost for k in probes)+SURVEY,abs=.005)
            assert probes[0]==5 and len(probes)>=2
            ref=dict(zip(sorted(sites),map(int,row["grade"].split()),strict=True))
            predicted=list(map(int,row["bySite"].split()))
            assert len(predicted)==14 and set(predicted)<={-1,0,1,2}
            assert " ".join(str(predicted[i]) for i in sorted(sites))==row["guessedGrade"]
            assert int(row["gradeHits"])==sum(predicted[i]==level for i,level in ref.items())
            assert int(row["allGrades"])==int(predicted==[ref.get(i,-1) for i in range(14)])
            assert int(row["mixed"])==int(len(set(ref.values()))>1)
            continue
        losses=list(map(float,row["loss"].split()))
        assert len(losses)==n
        if key=="light":
            assert all(1<=x<=34 for x in losses)
        else:
            assert all(35<=x<=100 for x in losses)
        if key=="dry":
            assert row["cells"]=="all/0"
        seen=set()
        for prefix,col,visits,cost in (("","scans","visits","cost"),("random","randomScans","randomVisits","randomCost")):
            sequence=list(map(int,row[col].split()))
            assert all(0<=k<12 for k in sequence)
            assert max(Counter(sequence).values(),default=0)<=3
            assert len(sequence)+1==int(row[visits])<=15
            assert float(row[cost])==pytest.approx(3.6+3.4*len(sequence))
            if not prefix:
                seen=set(sequence)
                assert int(row["visitsAfterDistrict"])==len(sequence)
                assert row["firstProbe"]==(str(sequence[0]) if sequence else "")
        assert bool(int(row["paired"]))==any(set(p)<=seen for p in PAIRS)
        assert bool(int(row["checkedOther"]))==bool(seen-sites)
        estimated=set(map(int,row["estimated"].split()))
        if row["abstain"]=="0":
            assert estimated<=seen and int(row["paired"])==1
            assert len(estimated)==12 or seen-estimated
            assert (estimated==sites)==bool(int(row["exact"]))
        else:
            assert row["option"]=="wait"
        action=row["option"]
        targets=set(map(int,row["targets"].split()))
        assert targets==(set() if action=="wait" else estimated)
        assert int(row["methodCost"])=={"wait":0,"jet":2*len(targets),
               "mechanical":5*len(targets),"pump":5*len(targets)+6}[action]
        if action=="jet":
            assert float(row["jetCompletion"])>=.95
        remaining=sum(k not in targets or (action=="jet" and loss>65)
                      for k,loss in zip(sorted(sites),losses,strict=True))
        assert int(row["remaining"])==remaining
        assert float(row["absoluteErrorCm"])==pytest.approx(abs(float(row["forecastCm"])-float(row["afterCm"])),abs=1e-6)
        for prefix in ("","base"):
            assert 0<=sum(int(row[prefix+k]) for k in ("tp","fp","fn"))<=48


def test_drain_repair_study_uses_matched_service_trials(results):
    baseline,groups=results
    original={r["id"]:r for r in groups["light"]}
    doc=json.loads((REPORT/"economy-service.json").read_bytes())
    assert doc["synthetic"] and doc["seed"]==baseline["seed"]
    with (REPORT/"economy-service.csv").open(encoding="utf-8",newline="") as source:
        trials=list(csv.DictReader(source))
    assert Counter(r["policy"] for r in trials)=={"pulsed":len(original),"limited":len(original)}
    for policy in ("pulsed","limited"):
        rows=[row for row in trials if row["policy"]==policy]
        assert {r["id"] for r in rows}==original.keys()
        check_totals(doc[policy],rows,"light")
        for row in rows:
            previous=original[row["id"]]
            assert all(row[k]==previous[k] for k in ("task","sites","count","loss","cells","origins","untreatedCm"))
            # Waiting leaves the clogs in place. A positive recheck in these
            # cases is a correct flag, not evidence of successful clearance.
            wait=row["option"]=="wait"
            assert wait==bool(int(row["abstain"]))==bool(int(row["remaining"]))
            assert int(row["flag"])==int(wait)


def test_controlled_packet_equivalence():
    proof=json.loads((REPORT/"service-boundary.json").read_bytes())
    assert proof["synthetic"] and proof["separateProcess"] and proof["blankOpening"]
    assert proof["ignored"]==["episode"]
    for task,total in (("supply",448),("drains",704)):
        result=proof[task]
        assert result["pairs"]==64==result["distinctAnswersAfterDispatch"]
        assert result["preDecisionComparisons"]==total
        assert result["identicalInputs"]==(192 if task=="supply" else 320)
        assert result["differences"]==0
        assert result["missedSitesNotRepaired"]>0


@pytest.mark.parametrize("key,i",[("supply",3),("supply",19),("drains",53),("drains",1785),
                                 ("light",121),("dry",46),("clear",5)])
def test_deterministic_replays(results,key,i):
    row=results[1][key][i]
    sample=service.trial((key,i))
    for k,v in sample.items():
        if isinstance(v,float):
            assert float(row[k])==pytest.approx(v,abs=1e-9)
        else:
            assert row[k]==("" if v is None else str(v))
