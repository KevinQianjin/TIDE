"""Reconstruct flood and map results directly from the released trial records."""
from __future__ import annotations

from collections import Counter
import csv
import json
import math
from pathlib import Path
from statistics import fmean

import pytest

ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/"reports"


def obj(name):
    return json.loads((REPORT/(name+".json")).read_bytes())


def records(name):
    with (REPORT/(name+".csv")).open(encoding="utf-8",newline="") as f:
        return list(csv.DictReader(f))


def mean(rows,key):
    return fmean(float(r[key]) for r in rows)


@pytest.mark.parametrize("arm,n",[("single",1280),("healthy",160),("weak",160)])
def test_reconcile_blind_arms_and_costs(arm,n):
    metadata=obj("flood")
    group=metadata["groups"][arm]
    rows=[r for r in records("flood-trials") if r["group"]==arm]
    assert len(rows)==group["n"]==n
    assert Counter(int(r["profile"]) for r in rows)=={k:n//8 for k in range(8)}
    assert len({(r["profile"],r["sample"]) for r in rows})==n
    instrument={"flow":(1.3,15),"level":(1,10),"surface":(.9,10),"outlet":(1.1,10),"scan":(3.4,25)}
    for r in rows:
        assert (r["site"]=="OK")==(arm=="healthy")
        assert r["correct"]==str(int(r["site"]==r["choice"]))
        assert r["randomCorrect"]==str(int(r["site"]==r["randomChoice"]))
        for key,visits,cost in (("path","visits","credits"),("randomPath","randomVisits","randomCredits")):
            path=r[key].split()
            assert len(path)==len(set(path))==int(r[visits])<=8
            pairs=[instrument[tag.split("@")[0]] for tag in path]
            assert sum(a for a,_ in pairs)==pytest.approx(float(r[cost]))
            assert float(r[cost])<=12
            elapsed=sum(t for _,t in pairs)
            assert elapsed<=120
            if key=="path":
                assert elapsed==int(r["seconds"])
        assert int(r["tp"])+int(r["fp"])+int(r["fn"])+int(r["tn"])==48
        for k in ("tp","fp","fn","tn"):
            assert int(r[k])==sum(int(r[f"m{end}_{k}"]) for end in (5,10,15,30))
        assert abs(float(r["observed"])-float(r["forecast"]))==pytest.approx(float(r["peakError"]))
        assert (float(r["lower"])<=float(r["observed"])<=float(r["upper"]))==bool(int(r["inside"]))
    for key,column in (("accuracy","correct"),("randomAccuracy","randomCorrect"),("probes","visits"),
                       ("randomProbes","randomVisits"),("cost","credits"),("randomCost","randomCredits"),
                       ("discreteCoverage","covered"),("calibrationCoverage","inside")):
        assert group[key]==pytest.approx(mean(rows,column))
    assert group["peakMaeCm"]==pytest.approx(100*mean(rows,"peakError"))
    assert group["saved"]==pytest.approx(1-mean(rows,"credits")/mean(rows,"randomCredits"))
    assert group["abstained"]==sum(r["choice"]=="?" for r in rows)
    for name,prefix in (("events",""),("persistence","persist_"),("newEvents","new_"),("healthyForecast","intact_")):
        event=group[name]
        tp,fp,fn,tn=[sum(int(r[prefix+k]) for r in rows) for k in ("tp","fp","fn","tn")]
        assert [event[k] for k in ("tp","fp","fn","tn","n")]==[tp,fp,fn,tn,tp+fp+fn+tn]
        if 2*tp+fp+fn:
            assert event["f1"]==pytest.approx(2*tp/(2*tp+fp+fn))


def test_calibration_and_paired_execution():
    report=obj("flood")
    cal=report["calibration"]
    assert cal["seed"]!=report["seed"]!=obj("flood-development")["seed"]
    calibration=records("flood-calibration")
    for key,group in cal["groups"].items():
        values=[max(float(r["lo"])-float(r["actual"]),float(r["actual"])-float(r["hi"]),0)
                for r in calibration if r["group"]==key]
        n=group["n"]
        assert n==len(values)
        assert math.ceil(cal["nominal"]*(n+1))==group["rank"]
        assert sorted(values)[group["rank"]-1]==pytest.approx(group["padding"])
    cases={(int(r["profile"]),int(r["sample"])):r for r in records("flood-trials")}
    runs=records("flood-execution")
    metrics=report["validation"]
    assert len(cases)==report["paired"]==1600
    assert len(runs)==metrics["n"]==64
    assert {(int(r["profile"]),int(r["sample"])) for r in runs}=={(i,j) for i in range(8) for j in range(8)}
    for r in runs:
        ref=cases[int(r["profile"]),int(r["sample"])]
        assert float(r["untreated"])==pytest.approx(float(ref["observed"]),abs=1e-10)
        assert float(r["change"])==pytest.approx(float(r["untreated"])-float(r["actual"]))
        assert float(r["error"])==pytest.approx(abs(float(r["predicted"])-float(r["actual"])))
    assert metrics["covered"]==sum(int(r["inside"]) for r in runs)
    assert metrics["actions"]==Counter(r["pick"].split("-")[0] for r in runs)
    assert metrics["peakMaeCm"]==pytest.approx(100*mean(runs,"error"))
    assert metrics["meanChangeCm"]==pytest.approx(100*mean(runs,"change"))
    isolation=obj("flood-boundary")
    assert isolation["violations"]==isolation["mismatchedSnapshots"]==0
    assert isolation["paired"]>=1000 and isolation["publicSnapshots"]>=isolation["paired"]
    assert 0<=report["mass"]["joint_relative"]<.001


@pytest.mark.parametrize("arm,n",[("supply",1024),("drain",1024),("weak",256)])
def test_map_whole_set_accuracy_and_charged_rechecks(arm,n):
    metadata=obj("map-results")
    assert metadata["seed"]!=obj("development-map-results")["seed"]
    group=metadata[arm]
    rows=[r for r in records("map-trials") if r["domain"]==arm]
    assert len(rows)==n==group["n"]
    assert {int(r["i"]) for r in rows}==set(range(n))
    for r in rows:
        truth=list(map(int,r["truth"].split(",")))
        assert len(set(truth))==len(truth)==int(r["n"])>=2
        assert all(1<=k<=(14 if arm=="supply" else 12) for k in truth)
        assert r["status"] in ("correct","incorrect","abstain")
        if r["status"]!="abstain":
            assert (r["truth"]==r["prediction"])==(r["status"]=="correct")
        sensors=list(map(int,r["order"].split(",")))
        assert len(sensors)==int(r["checks"])
        if arm!="supply":
            assert set(sensors[:12])==set(range(1,13))
            assert 12<=len(sensors)<=14
            assert len(set(sensors[12:]))==len(sensors)-12
            assert float(r["cost"])==pytest.approx(3.4*len(sensors))
            if len(sensors)>12:
                assert r["firstStatus"]=="abstain"
            losses=list(map(int,r["losses"].split(",")))
            assert len(losses)==len(truth)
            assert all((35<=x<=100 if arm=="drain" else 1<=x<=34) for x in losses)
        else:
            assert sum(k>12 for k in sensors)<=1
            assert sum(k<=12 for k in sensors)<=14
    for batch,stats in [(rows,group),*[
            ([r for r in rows if min(int(r["n"]),5)==i],group["byCount"][i-2]) for i in range(2,6)]]:
        assert len(batch)==stats["n"]
        assert stats["exact"]==sum(r["status"]=="correct" for r in batch)
        assert stats["wrong"]==sum(r["status"]=="incorrect" for r in batch)
        assert stats["abstain"]==sum(r["status"]=="abstain" for r in batch)
        assert stats["accuracy"]==pytest.approx(stats["exact"]/len(batch))
        assert stats["visits"]==pytest.approx(mean(batch,"checks"))
        assert stats["cost"]==pytest.approx(mean(batch,"cost"))
    if arm!="supply":
        assert group["fixedSweep"]["exact"]==sum(r["firstStatus"]=="correct" for r in rows)
        assert group["repeatHistogram"]==[sum(int(r["checks"])==k for r in rows) for k in range(12,15)]
    if arm=="drain":
        verified=[r for r in rows if r["action"]]
        stats=metadata["verified"]
        assert len(verified)==stats["n"]==32
        assert stats["peakMaeCm"]==pytest.approx(mean(verified,"mae"))
        assert stats["mass"]==pytest.approx(max(float(r["mass"]) for r in verified))
        assert stats["benefit"]==sum(float(r["change"])>0 for r in verified)
        assert stats["worse"]==sum(float(r["change"])<0 for r in verified)


def test_multiple_rain_centres_are_spatial_inputs():
    rows=records("rain-cell-trials")
    data=obj("rain-cell-results")
    assert len(rows)==256 and data["synthetic"]
    assert data["seed"]!=obj("map-results")["seed"]
    assert {int(r["i"]) for r in rows}==set(range(256))
    assert Counter(int(r["cells"]) for r in rows)=={c:64 for c in (2,3,6,12)}

    def decode(field):
        return {key:int(value) for key,value in (p.split("=") for p in field.split("|"))}

    for r in rows:
        before=decode(r["centres"])
        after=decode(r["swapped"])
        truth=decode(r["truth"])
        assert len(before)==len(after)==int(r["cells"])
        assert before.keys()==after.keys()
        high=max(before,key=before.get)
        low=min(before,key=before.get)
        assert after=={**before,high:before[low],low:before[high]}
        assert all(35<=v<=180 for v in before.values())
        assert len(truth)==int(r["faults"])>=2
        assert all(35<=v<=100 for v in truth.values())
        if r["status"]!="abstain":
            assert (r["status"]=="exact")==(set(r["guess"].split("|"))==truth.keys())
        assert int(r["at"])==180+10*int(r["visits"])
        assert float(r["credits"])==pytest.approx(3.4*int(r["visits"]))
        assert float(r["rainErrorMmH"])<1e-10
        assert float(r["budget"])<1e-8
        assert float(r["restartErrorCm"])<1e-9
        assert float(r["peakShiftCm"])==pytest.approx(abs(float(r["swappedPeakCm"])-float(r["peakCm"])),abs=2e-8)
    for key,stats in [("all",data["all"]),*data["byCells"].items()]:
        group=rows if key=="all" else [r for r in rows if r["cells"]==key]
        assert len(group)==stats["n"]
        for status in ("wrong","abstain","exact"):
            assert stats[status]==sum(r["status"]==status for r in group)
        assert stats["changedByAtLeast1cm"]==sum(float(r["peakShiftCm"])>=1 for r in group)
        assert stats["forecastMaeCm"]==pytest.approx(mean(group,"forecastErrorCm"))
        assert stats["meanAbsolutePeakShiftCm"]==pytest.approx(mean(group,"peakShiftCm"))
        assert stats["maxBudgetFraction"]==max(float(r["budget"]) for r in group)
    assert data["all"]["meanAbsolutePeakShiftCm"]>0


def test_hydraulic_solver_agreement():
    result=obj("drainage")
    assert result["worlds"]==72
    assert result["samples"]==result["worlds"]*901
    assert result["crossCheck"]["values"]==result["samples"]*12*6
    assert max(result["crossCheck"]["maxDelta"].values())<1e-8
    assert result["worst"]<1e-8
    fixed={r["clog"]:r for r in result["table"] if r["rain"]==70}
    assert fixed[0]["lost6"]==0
    assert round(fixed[75]["lost6"],2)==88.14
    assert round(fixed[75]["lost15"],2)==159.46
