"""Current blind service protocol. No supply or rain settings in policy inputs."""
import dataclasses
import inspect
import json
import runpy
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

from harbour import hydraulics as h
from harbour.session import Settings
from harbour.supply_bank import COUNT, NetworkCase, signature, table, row, build
from harbour.supply_inference import SupplyObserver
from harbour.supply_reference import library
from harbour.supply import Instruments, SupplyJob
from harbour.flood.dispatch import DrainJob, ObservationPort
from harbour.flood.hydro import N, Case, Pulse, START, CLEAR
from harbour.flood.rainfall import RainEstimate
from harbour.flood.blind import DrainObserver,SECONDS,LIMIT,FIXED,COST,PAIRS
from harbour.flood.drawdown import District,TIMES,WEATHER_AT,NORMAL,response,pooled
from harbour.flood.plant import Plant
from harbour.decision import DrainProgram, SupplyProgram
from harbour.channel import Channel
from harbour.flood.maintenance import MIN_CLEAR_PROBABILITY

ROOT=Path(__file__).resolve().parents[1]


def test_full_supply_bank_matches_private_forward_solve():
    # Recreate the optional common-size reference tables on a fresh checkout.
    for load in h.LOADS:
        if not table(load).is_file():
            build(load)
    cat=library()
    assert len(cat.rows)==COUNT*3==147450
    assert not cat.grid.flags.writeable and not cat.log_prior.flags.writeable
    for offset,load in enumerate(h.LOADS):
        with np.load(table(load),allow_pickle=False) as z:
            assert z["signature"]==signature()
            assert z["load"]==load and z["residual"]<1.e-6
        for mask in (0,1,129,(1<<12)+(1<<13),16383):
            for grade in range(3):
                i=offset*COUNT+row(mask,grade)
                case=NetworkCase(mask,load,grade)
                direct=h.solve((case,))
                np.testing.assert_allclose(cat.pressure[i],direct.pressure[0],atol=1.e-6)
                np.testing.assert_allclose(cat.flow[i],direct.flow[0],atol=1.e-6)
                k=(mask+grade+offset)%len(h.PROBES)
                sensor=h.PROBES[k]
                p=direct.pressure[0,sensor.site]
                q=direct.flow[0,list(sensor.meters)].sum()
                valve=h.solve((case,),sensor.valve).pressure[0,sensor.site]
                np.testing.assert_allclose(cat.grid[i,k],[p,q,valve-p],atol=1.e-6)


def test_agent_construction_is_data_limited():
    assert list(inspect.signature(SupplyObserver).parameters)==[]
    assert list(inspect.signature(SupplyObserver.update).parameters)==["self","probe","reading"]
    assert list(inspect.signature(DrainObserver).parameters)==[]
    assert [f.name for f in dataclasses.fields(District)]==["gauges","outlets","sums"]
    a=SupplyObserver()
    assert not set(vars(a)).intersection({"seed","settings","case","truth","site","severity","load","instruments"})
    assert not any(isinstance(x,Instruments) for x in vars(a).values())
    with pytest.raises(ValueError):
        a.update(2,[np.nan,0,0])
    initial=a.assessment()
    np.testing.assert_allclose(initial["loads"],[1/3]*3,atol=1.e-11)
    np.testing.assert_allclose(initial["location"],[.18]*14,atol=1.e-11)
    np.testing.assert_allclose(initial["grades"][1:],[(1-.82**14)/3]*3,atol=1.e-11)


@pytest.mark.parametrize("site",["J01+QA","J11+J12+QB","J01+J02+J03+J04+J05+J06+J07+J08+J09+J10+J11+J12+QA+QB"])
def test_supply_no_initial_hints(site):
    a=SupplyJob(Settings(mode="map",site=site,load=.88,severity=2),seed=4321)
    b=SupplyJob(Settings(mode="map",site="J07",load=1.12,severity=0),seed=88)
    data=a.snapshot()
    assert {**data,"episode":b.episode}==b.snapshot()
    assert data["recommended"]["probe"]==5 and data["result"] is None
    assert not set(data["config"]).intersection({"severity","load","site","seed"})
    with pytest.raises(ValueError):
        a.commit((a.recommend["probe"]+1)%12)
    with pytest.raises(ValueError):
        a.repair()
    assert a.snapshot()==data


def test_missed_repair_recomputes_residual_and_estimated_reference():
    port=Instruments(NetworkCase(3,.88,1),21)
    old,new,v=port.verify(1,1.12)
    assert old["sites"]==[0,1] and new["sites"]==v["remaining"]==[1]
    assert v["fixed"]==[0] and v["estimatedLoad"]==1.12 and v["residualFlow"]>0
    healthy=h.solve((NetworkCase(0,1.12,0),))
    np.testing.assert_allclose(v["reference"],[healthy.pressure[0,5],healthy.flow[0,0]])
    assert v["afterFlow"]<v["beforeFlow"] and len(v["readings"])==3


def test_sealed_replays_unchanged_to_dispatch():
    suite=runpy.run_path(str(ROOT/"experiments/service_boundary.py"))
    for g in ("supply","drains"):
        _,r=suite["cohort"]((g,1,1))
        assert r["differences"]==0 and r["preDecisionComparisons"]>=5
        assert r["distinctAnswersAfterDispatch"]==r["missedSitesNotRepaired"]==1


def test_empty_opening_with_every_weather_and_answer_different():
    base=None
    for weather,case,seed in [(Pulse(0),Case(4,88),213),
                              (Pulse(180),Case.from_points([(3,12),(8,98)]),41),
                              (Pulse(120,7,((7,120),(3,64))),Case(CLEAR,0),17),
                              (Pulse(150),Case.from_points((i,100) for i in range(12)),65)]:
        with patch.object(ObservationPort,"measure",side_effect=AssertionError):
            a=DrainJob(weather,case,seed=seed)
        snap=a.snapshot()
        del snap["episode"]
        if base is None:
            base=snap
        else:
            assert snap==base
        assert a.pending.district and a.pending.at==START+SECONDS
        assert a.channel.process.pid and a.channel.process.poll() is None
        assert not hasattr(a,"agent")
        assert not any(snap["agent"][k] for k in ("points","passive","count","gauges","spent","rainRates","losses"))
        np.testing.assert_allclose(snap["agent"]["posterior"][:12],.18)
        a.channel.close()


def test_no_probe_can_return_a_capacity_or_setup_field():
    program=DrainProgram()
    first=program.status()
    assert first["pending"]["kind"]=="district"
    for bad in ([],[0]*3,{"seed":2},[True]*57,[0]*58,[0.]*57,[np.nan]*57,
                [0]*56+[10000000],["100"]*57,[0]*56+[[]]):
        with pytest.raises(ValueError):
            program.step(bad)
        assert first==program.status()
    for kind in ("supply","drains"):
        channel=Channel(kind,isolated=False)
        channel.opening()
        for invalid in ([True,10,10],{"site":3},[0]*20,[0]*3+["seed"],[0]*58):
            with pytest.raises(ValueError):
                channel.send(invalid)
        channel.close()


def test_shared_meter_genuinely_cannot_identify_either_side():
    # In dry weather there is no upstream hint. Five same-geometry pairs
    # are perfectly exchangeable until an individual probe is purchased.
    for i,j in PAIRS[:5]:
        a,b=[DrainJob(Pulse(0),Case(k,75),seed=26,isolated=False) for k in (i,j)]
        for job in (a,b):
            job.inspect()
            assert not job.agent.resolved
            assert job.agent.mass[i]==pytest.approx(job.agent.mass[j],abs=1e-12)
        assert a.pending==b.pending
        assert a.report==b.report and a.scene==b.scene
        for job,answer in zip((a,b),(i,j)):
            while job.pending:
                job.inspect()
            assert job.agent.points==[answer] and job.agent.resolved
            assert job.agent.counts[i] and job.agent.counts[j]
            assert job.agent.log[0]["site"]==-1
            assert "control" in [r["purpose"] for r in job.agent.log]


def test_no_future_samples_or_selected_weather_inputs():
    assert max(WEATHER_AT)==START and min(WEATHER_AT)>0 and max(TIMES)==SECONDS
    p=Pulse(157,5,((5,157),(9,33)),((5,-27,-7),(9,-41,81)))
    trial=Plant.build(p,Case(5,47))
    agent=DrainObserver()
    first=agent.choose()
    before=ObservationPort(trial,125).measure(first)
    for a in (trial.pipes.volume,trial.pipes.flow,trial.pipes.rain):
        a[START+1:]=9876.
    assert before==ObservationPort(trial,125).measure(first)
    agent.accept(first,before)
    data=agent.public()
    assert not {"clog","centre","cells","origins","truth","seed","settings","levels","flows"}.intersection(data)
    assert not isinstance(agent.profile,Pulse)
    assert agent.profile==RainEstimate.estimate(before.gauges)
    assert not np.allclose(agent.profile.rates,p.weights()*p.peak)
    assert data["count"]==1 and data["fixedCost"]==data["spent"]==FIXED/10
    assert not any(isinstance(x,(ObservationPort,Pulse,Plant,Case)) for x in vars(agent).values())
    with pytest.raises(ValueError):
        dataclasses.replace(before,sums=((1.,)*3,))
    with pytest.raises(ValueError):
        RainEstimate.estimate(np.full((3,12),np.nan))


def test_physical_response_and_locality():
    for i in range(N):
        trial=Plant.build(Pulse(90),Case(i,100))
        assert not trial.pressure_test(i).any()
        np.testing.assert_allclose(trial.pressure_test((i+1)%N),NORMAL[(i+1)%N])
        assert np.all(np.diff(NORMAL[i])>0)
        half=response((Case(i,50),),(i,))[0,0]
        assert (half>0).all() and (half<NORMAL[i]).all()
    # Changes to incidental precomputed capacity or street buffers do not
    # alter the physical response. No direct 'truth + noise' echo is used.
    baseline=trial.pressure_test(i)
    trial.pipes.capacity[:]=647321
    trial.pipes.after[:]=100
    np.testing.assert_array_equal(trial.pressure_test(i),baseline)


def test_no_free_no_duplicate_or_user_directed_scan():
    a=DrainJob(Pulse(90),Case(9,73),seed=211,isolated=False)
    scan=a.pending
    for visit in (lambda:a.inspect(scan.key),a.predict,lambda:a.execute("jet")):
        with pytest.raises(ValueError):
            visit()
    before=a.agent.public()
    with pytest.raises(ValueError):
        a.agent.accept(scan,[np.nan]*3)
    assert before==a.agent.public()
    a.inspect()
    assert a.agent.spent/10==scan.public()["cost"]
    with pytest.raises(ValueError):
        a._instruments.measure(scan)
    with pytest.raises(ValueError):
        a.agent.accept(scan,[5,5,5])
    while a.pending:
        a.inspect()
    assert 3<=len(a.agent.log)<=15 and a.agent.at<=START+LIMIT
    assert a.agent.spent==FIXED+COST*(len(a.agent.log)-1)
    assert 9 in [v["site"] for v in a.agent.log]
    a.predict()
    assert set(a.forecast.runs)=={"wait","jet","mechanical","pump"}
    assert a.forecast.options["jet"]["completion"]<MIN_CLEAR_PROBABILITY
    assert not a.forecast.options["jet"]["eligible"] and a.forecast.choice!="jet"
    a.preview("jet")
    with pytest.raises(ValueError):
        a.execute("mechanical")
    assert a.validation is None and a.phase=="preview"
    a.execute("jet")
    v=a.validation
    assert v["matched"] and not v["cleared"] and v["remaining"]==[9]
    assert v["afterLoss"][9]==pytest.approx(8.)
    assert np.asarray(v["recheck"]).shape==(12,3)
    assert max(v["budget"],v["controlBudget"])<1.e-8
    assert a.forecast.runs=={}
    with pytest.raises(ValueError):
        a.execute("jet")


def test_conflicting_levels_block_dispatch():
    job=DrainJob(Pulse(90),Case(9,84),seed=7)
    job.inspect()
    with patch.object(ObservationPort,"measure",lambda self,plan:(0.,300.,0.)):
        job.inspect()
    assert job.report["status"]=="conflict" and job.pending is None
    job.predict()
    assert job.forecast.choice=="wait" and list(job.forecast.runs)==["wait"]
    job.preview("wait")
    job.execute("wait")
    assert job.validation["matched"] is None and job.validation["remaining"]==[9]


def test_cannot_plan_at_zero_scans_or_without_corroboration():
    job=DrainJob(Pulse(160),Case.from_points(((0,93),(5,99),(9,95))),seed=26,isolated=False)
    assert job.agent.points==[] and not job.agent.resolved
    job.inspect()
    job.inspect()
    assert not job.agent.resolved and job.pending
    while job.pending:
        job.inspect()
    assert job.agent.resolved and all(job.agent.counts[i] for i in (0,5,9))
    job.predict()
    for k,o in job.forecast.options.items():
        if k!="wait":
            assert sorted(o["sites"])==[0,5,9]
    decision=min((k for k,o in job.forecast.options.items() if o["eligible"]),key=lambda k:job.forecast.options[k]["score"])
    assert job.forecast.choice==decision
    job.preview("mechanical")
    job.execute("mechanical")
    assert job.validation["cleared"] and job.validation["clearedSites"]==[0,5,9]
    assert job.validation["remaining"]==[]
    json.dumps(job.snapshot(),allow_nan=False)


def test_corroborating_another_candidate_avoids_a_redundant_stop():
    # D01 + D02 share one meter. Visiting both also supplies the control,
    # so the observer can finish without another trip to D07's neighbour.
    rain=Pulse(147,11,((1,124),(6,95),(11,147)))
    job=DrainJob(rain,Case.from_points(((1,82),(6,73))),seed=26,isolated=False)
    while job.pending:
        job.inspect()
    trail=job.report["history"]
    assert [r["site"] for r in trail]==[-1,6,0,1,11]
    assert trail[3]["purpose"]=="control"
    assert trail[2]["posterior"][1]>trail[1]["posterior"][1]
    assert job.report["confidence"]>=.95 and job.agent.resolved
    assert job.report["points"]==[1,6]
    assert not job.agent.controls()
    assert job.report["spent"]==17.2
