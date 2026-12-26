"""The supply service accepts mixed sizes and never sends them to a policy."""
from __future__ import annotations
from unittest.mock import patch
import numpy as np
import pytest

from harbour import hydraulics as h
from harbour.supply import SupplyJob, Instruments
from harbour.supply_zones import (HEAD, RESISTANCE, SIGMA, SURVEY, CENTRE, PRIOR_COUNT,
                                    SiteCase, measure, district_flow, candidates, PAIRS)
from harbour.supply_inference import SupplyObserver
from harbour.channel import Channel
from harbour.decision import SupplyProgram
from harbour.operations import inspect, repair, phase
from harbour.session import Settings
from harbour.server import create_app
from test_protocol import running

TARGETS={"J11":2,"J03":0,"J07":1}


def make(levels=TARGETS,load=1.12):
    return Settings(mode="map",site="+".join(reversed(levels)),levels=levels,load=load)


def solved(levels,load=1.12):
    return SiteCase(tuple(levels.get(k,-1)+1 for k in h.SITES[:h.N]),load)


def test_station_settings_apply_to_the_correct_physical_nodes_independent_of_order():
    sim=solved(TARGETS)
    state=h.solve((sim,))
    assert abs(float(state.flow[0,0])-h.DEMAND.sum()*1.12-state.leaks.sum())<1e-7
    assert sim.public()["level"]==-1
    assert sim.sites==[2,6,10]
    assert 0<state.leaks[0,2]<state.leaks[0,6]<state.leaks[0,10]
    for k,size in TARGETS.items():
        i=h.SITES.index(k)
        assert state.leaks[0,i]==pytest.approx(h.EMITTERS[size]*np.sqrt(state.pressure[0,i]/h.G))
    original,new,check=Instruments(sim,525).verify((1<<6)|(1<<4),1.12)
    assert original["levels"]==TARGETS
    assert new["levels"]=={"J03":0,"J11":2} and new["sites"]==[2,10]
    assert check["fixed"]==[6] and check["requested"]==[4,6]
    assert not check["restored"] and check["remaining"]==[2,10]
    assert check["residualFlow"]==pytest.approx(sum(new["leaks"]))
    assert not np.allclose(original["pressure"],new["pressure"])
    assert original["leaks"][2]!=new["leaks"][2]


def test_shared_meter_equation_and_ambiguity_for_every_pair():
    for i,j in PAIRS:
        left,right=h.SITES[i],h.SITES[j]
        for a in range(3):
            for b in range(3):
                src=solved({left:a,right:b})
                reverse=solved({left:b,right:a})
                actual=measure(src)
                np.testing.assert_array_equal(actual,measure(reverse))
                D=h.DEMAND.reshape(-1,2).sum(1)*src.load
                C=src.coeffs().reshape(-1,2).sum(1)
                head=HEAD-RESISTANCE*actual**2
                assert (head>0).all()
                np.testing.assert_allclose(actual,D+C*np.sqrt(head),atol=1.e-10)
                possible,w=candidates(actual)
                assert src in possible and reverse in possible
                assert w[possible.index(src)]==pytest.approx(w[possible.index(reverse)])
    assert PRIOR_COUNT==3*4**14
    assert candidates([0.]*7) is None
    with pytest.raises(ValueError):
        candidates([0.]*6)


def test_quay_swap_unidentifiable_until_paid_portable_meter():
    a,b=[solved(d) for d in ({"QA":0,"QB":2},{"QB":0,"QA":2})]
    p,q=Instruments(a,92),Instruments(b,92)
    for k in (CENTRE,*h.STANDARD):
        np.testing.assert_allclose(p.observe(k),q.observe(k),atol=1.e-8)
    assert not np.allclose(p.observe(12),q.observe(12))
    for levels in (a.public()["levels"],b.public()["levels"]):
        j=SupplyJob(make(levels),seed=26,isolated=False)
        while j.available:
            inspect(j)
        assert phase(j)=="located" and j.stats["stop"]
        assert sum(r["probe"] in h.EXTRA for r in j.records)==1
        for k,l in levels.items():
            assert j.stats["siteGrades"][h.SITES.index(k)][l+1]>.95
        repair(j)
        assert j.result["correct"] and j.result["truth"]["levels"]==levels


def test_legacy_equal_size_and_explicit_levels_are_indistinguishable():
    old=Settings(mode="map",site="J11+J07+J03",severity=1,load=1.)
    new=make(dict.fromkeys(TARGETS,1),load=1.)
    a,b=[SupplyJob(s,seed=305,isolated=False) for s in (old,new)]
    while True:
        assert {**a.snapshot(),"episode":b.episode}==b.snapshot()
        if phase(a)!="checking":
            break
        inspect(a);inspect(b)
    repair(a);repair(b)
    assert a.result==b.result
    assert a.result["truth"]["level"]==1


def test_only_ten_then_three_finite_numbers_cross_the_worker_boundary():
    packets=[]
    send=Channel.send
    def watch(channel,data):
        packets.append(data.copy())
        return send(channel,data)
    with patch.object(Channel,"send",watch):
        job=SupplyJob(make(),seed=26)
        assert not packets
        first=job.snapshot()
        assert first["summary"]["worlds"]==PRIOR_COUNT and first["recommended"]["probe"]==CENTRE
        assert "levels" not in first["config"]
        while job.available:
            inspect(job)
        assert job.channel.closed
        assert len(job.records)==len(packets)>=2
        for i,(row,packet) in enumerate(zip(job.records,packets,strict=True)):
            assert row["reading"]==packet[:3]
            assert all(type(x) is float for x in packet)
            if i==0:
                assert len(packet)==10 and packet[3:]==row["district"]
                assert row["cost"]==pytest.approx(h.PROBES[5].cost+SURVEY)
            else:
                assert len(packet)==3 and "district" not in row
        assert job.stats["choice"]=="J03+J07+J11" and job.result is None
        assert all(job.stats["siteGrades"][h.SITES.index(s)][v+1]>.95 for s,v in TARGETS.items())
        sent=len(packets)
        repair(job)
        assert len(packets)==sent
        assert job.result["truth"]["levels"]==TARGETS
        assert job.result["repair"]["levels"]=={}
        assert job.result["verification"]["restored"] and job.result["replay"]


def test_no_answers_or_call_skips_and_bad_district_measurement_abstains():
    agent=SupplyProgram()
    start=agent.status()
    for bad in ([0]*3,[0]*11,[True]*10,[0]*9+[float("nan")],{"levels":TARGETS}):
        with pytest.raises(ValueError):
            agent.step(bad)
    assert start==agent.status()
    sim=Instruments(solved(TARGETS),31)
    x=sim.observe(5).tolist()
    agent.step(x)
    with pytest.raises(ValueError):
        agent.step(x)
    j=SupplyJob(make(),seed=26,isolated=False)
    with patch.object(Instruments,"observe",return_value=np.zeros(10)):
        inspect(j)
        assert j.stats["conflict"] and not j.stats["stop"] and j.channel.closed
        repair(j)
        assert j.result["verification"]["requested"]==[]
        assert j.result["verification"]["remaining"]==[2,6,10]
        assert not j.result["saved"]


def test_http_rejects_misaligned_or_invalid_levels_transactionally():
    with running(create_app()) as request:
        state=request("/api/state")[1]
        def call(**args):
            return request("/api/op",{"expected":state["revision"],"op":"supply",**args})
        fixed=dict(mode="map",site="J03+J07+J11",load=1.12)
        for bad in (None,{},[2,1,0],{"J03":1},{"J03":1,"J07":0,"QB":1},
                    TARGETS|{"J05":1},TARGETS|{"J11":-1},TARGETS|{"J11":3},
                    TARGETS|{"J11":True},TARGETS|{"J11":1.4},TARGETS|{"J11":"1"}):
            assert call(settings=fixed|{"levels":bad})[0]==422
        assert call(settings=fixed|{"levels":TARGETS,"severity":1})[0]==422
        assert call(settings=fixed|{"levels":TARGETS},op="map")[0]==422
        assert request("/api/state")[1]==state
        code,s=call(settings=fixed|{"levels":TARGETS})
        assert code==200 and "levels" not in s["config"] and s["phase"]=="checking"
        state=s
        assert call(op="inspect",settings={"levels":TARGETS})[0]==422
        assert request("/api/state")[1]==s
        while state["phase"]=="checking":
            code,state=call(op="inspect")
            assert code==200 and state["result"] is None
        assert call(op="repair",settings={"levels":TARGETS})[0]==422
        code,verified=call(op="repair")
        assert code==200 and verified["result"]["truth"]["levels"]==TARGETS
