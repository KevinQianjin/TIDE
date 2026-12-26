"""Reconcile release claims against actual histories and the executable model."""
import csv
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pytest

from harbour.agent import Observer, RISK_LIMIT, LOSS
from harbour.hydraulics import CASES, EXTRA, PROBES, STANDARD, catalog
from harbour.session import Settings
from harbour.supply import SupplyJob
from harbour.flood.dispatch import DrainJob
from harbour.flood.hydro import Pulse,Case

ROOT=Path(__file__).resolve().parents[1]
REPORT=ROOT/"reports"
spec=importlib.util.spec_from_file_location("district",ROOT/"experiments/district.py")
district=importlib.util.module_from_spec(spec)
spec.loader.exec_module(district)

@pytest.fixture(scope="module")
def evidence():
    raw=json.loads((REPORT/"district.json").read_text("utf8"))
    with (REPORT/"district.csv").open(encoding="utf8",newline="") as f:
        rows=list(csv.DictReader(f))
    return raw,rows

def grouped(rows):
    result={}
    for r in rows:
        group=r["scenario"],r["mode"],float(r["noise"]),r["shift"]=="True"
        result.setdefault(group,[]).append(r)
    return result

def test_design_pairs_and_visit_budget(evidence):
    raw,rows=evidence
    assert raw["schema"]==2
    assert (raw["worlds"],raw["classes"],raw["budget"],raw["seeds"])==(141,132,8,8)
    assert raw["total"]==len(rows)==18612
    assert raw["threshold"]==RISK_LIMIT and raw["loss"]==LOSS
    g=grouped(rows)
    assert len(g)==24
    for key,group in g.items():
        static,mode,noise,shift=key
        n=8 if noise==1 and not shift else 3
        assert len(group)==n*len(CASES)
        assert {(int(r["seed"]),int(r["world"])) for r in group}=={(s,i) for s in range(n) for i in range(len(CASES))}
        for r in group:
            path=list(map(int,r["path"].split("-")))
            assert len(path)==8
            assert sum(k in EXTRA for k in path)==int(r["portable"])<=1
            assert mode=="portable" or all(k in STANDARD for k in path)
            assert abs(float(r["cost"])-sum(PROBES[k].cost for k in path))<1e-9
            stop=int(r["stop"])
            assert 1<=stop<=8
            assert abs(float(r["stopLoss"])-(sum(PROBES[k].cost for k in path[:stop])+LOSS*(1-int(r["stopCorrect"]))))<1e-9
            if static=="static":
                assert r["world"]==r["final"]
                assert int(r["held"])==min(k for k in STANDARD if k not in path)
                for k in "PQD":
                    pit=float(r["pit"+k])
                    assert 0<=pit<=1.0000000000001
                    assert int(r["cover"+k])==int(.05<=pit<=.95)
            else:
                assert 2<=int(r["changeAt"])<=5
                i,j=int(r["world"]),int(r["final"])
                assert CASES[i].key!=CASES[j].key and CASES[i].load==CASES[j].load
                if int(r["recovered"]):
                    assert int(r["changeAt"])<int(r["detection"])<=int(r["recovery"])<=8

def test_group_and_paired_difference_tables(evidence):
    raw,rows=evidence
    groups=grouped(rows)
    for summary in raw["groups"]:
        table=groups[summary["scenario"],summary["mode"],summary["noise"],summary["shift"]]
        assert len(table)==summary["n"]
        for metric in ["acc2","acc4","acc8","stopCorrect","stop","stopLoss","visits","resolved8","alarm","recovered","detected","seqNLL","coverP","coverQ","coverD","heldNLL"]:
            if metric in summary:
                assert abs(summary[metric]-sum(float(r[metric]) for r in table)/len(table))<.000000051
        for key in ("detected","recovered","alarm","observable","acc8"):
            assert summary[key+"N"]==sum(int(r[key]) for r in table)
        for channel,bins in summary.get("pitBins",{}).items():
            assert sum(bins)==summary["n"]
            assert bins==np.histogram([float(r[channel]) for r in table],bins=np.linspace(0,1,11))[0].tolist()
    assert len(raw["contrast"])==30
    for delta in raw["contrast"]:
        metric=delta["metric"]
        a=groups["static",delta["reference"],1,False]
        b=groups["static",delta["other"],1,False]
        assert len(a)==len(b)==delta["n"]==1128
        match={(r["world"],r["seed"]):float(r[metric]) for r in a}
        assert abs(np.mean([match[r["world"],r["seed"]]-float(r[metric]) for r in b])-delta["mean"])<1e-10
        assert delta["lo"]<=delta["mean"]<=delta["hi"]

@pytest.mark.parametrize("k",[0,10,13])
def test_predictive_log_score_and_held_out_intervals(k):
    a=Observer()
    a.update(3,catalog().grid[12,3])
    prior=a.weights.copy()
    f=a.forecast(k)
    test=np.asarray(f["mean"])+a.sigma*.5
    z=(a.public.grid[:,k]-test)/a.sigma
    density=(prior@np.exp(-.5*(z*z).sum(1)))/(2*math.pi)**1.5
    assert abs(district.joint_nll(a,k,test)+math.log(density))<1e-11
    for q,end in ((.05,0),(.95,1)):
        cdf=district.marginal_pit(prior,a.public.grid[:,k],a.sigma,np.asarray(f["interval"])[:,end])
        assert np.max(np.abs(cdf-q))<1e-7
    assert np.array_equal(a.weights,prior) and a.count==1

@pytest.mark.parametrize("mode,scenario,seed,i,noise,shift",[
    ("adaptive","static",4,13,1.,False),("adaptive","change",7,56,1.,False),
    ("portable","static",1,37,1.,False),("horizon","static",6,18,1.,False),
    ("eig","static",1,54,1.,True),("random","static",2,77,4.,False)])
def test_recompute_matched_cases(evidence,mode,scenario,seed,i,noise,shift):
    _,rows=evidence
    record=next(r for r in rows if r["mode"]==mode and r["scenario"]==scenario and float(r["noise"])==noise and r["shift"]==str(shift) and int(r["world"])==i and int(r["seed"])==seed)
    actual=district.trial((scenario,mode,seed,i,noise,shift))
    for k,v in actual.items():
        if isinstance(v,float):
            assert float(record[k])==pytest.approx(v,rel=1e-8,abs=1e-9)
        else:
            assert record[k]==str(v)


@pytest.mark.parametrize("key",["service","flood"])
def test_both_recordings_trace_the_same_live_model(key):
    cn,en=[json.loads((REPORT/f"{key}-{lang}.json").read_bytes()) for lang in ("zh-Hant","en")]
    for report in (cn,en):
        assert report["delivered"]>100 and not report["errors"] and not report["external"]
    assert cn["trace"]==en["trace"]
    trace=cn["trace"]
    if key=="service":
        s=SupplyJob(Settings(mode="map",site="J03+J07+J11",levels={"J03":0,"J07":1,"J11":2},load=1.12),seed=26)
        w=trace["water"]
        for probe,value in zip(w["probes"],w["readings"],strict=True):
            assert s.result is None and s.recommend["probe"]==probe
            s.commit(probe)
            s.run()
            assert np.allclose(s.records[-1]["reading"],value,atol=1e-10,rtol=0)
        assert s.channel.closed
        assert s.records[0]["district"]==w["district"]
        s.repair()
        assert s.result["correct"] and s.result["replay"]
        assert s.result["truth"]["levels"]==w["levels"]=={"J03":0,"J07":1,"J11":2}
        assert json.loads(json.dumps(s.result["verification"]))==w["check"]
        rain=Pulse(147,11,((1,124),(6,95),(11,147)))
        case=Case.from_points([(1,82),(6,73)])
    else:
        rain,case=Pulse(140),Case(9,82)
    d=DrainJob(rain,case,seed=26)
    row=trace["drain"]
    for visit in row["history"]:
        assert d.pending.site==visit["site"]
        d.inspect()
        assert d.report["history"][-1]["reading"]==visit["reading"]
    assert not d.pending and d.validation is None
    assert json.loads(json.dumps(d.report["paired"]))==row["paired"]
    d.predict()
    assert d.channel.closed and d.forecast.choice==row["choice"]
    d.preview(row["choice"])
    def timeline(scene):
        return [dict(second=r["second"],depth=r["maxDepth"]) for r in scene["frames"]]
    assert timeline(d.scene)==row["preview"] and timeline(d.comparison)==row["baseline"]
    d.execute(row["choice"])
    assert timeline(d.scene)==row["actual"]
    assert json.loads(json.dumps(d.validation))==row["validation"]
