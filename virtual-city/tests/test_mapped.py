"""Map editing, multi-site inference, and protection of suspended investigations."""
from __future__ import annotations

import inspect
import json
from unittest.mock import patch

import numpy as np
import pytest

from harbour import hydraulics as h
from harbour import mapped
from harbour.session import Session, Settings
from harbour.flood.forecast import Action, joint_error
from harbour.flood.hydro import A, N, Case, Pulse, CLEAR
from harbour.flood.judge import RemoteScans
from harbour.flood.session import FloodSession
from harbour.flood.survey import Survey
from harbour.flood.terrain import DT


def test_every_subset_in_same_supply_catalog():
    model=mapped.catalog()
    assert model.locations is None
    assert len(model.cases)==16384 and len(model.members)==12288
    assert model.normal.residual<1.e-9
    assert model.normal.pressure.min()>0
    assert np.all(model.impacts==(model.normal.leaks>0))
    assert np.allclose(model.normal.flow[:,0],h.DEMAND.sum()+model.normal.leaks.sum(1),atol=1e-9,rtol=0)
    assert all(mapped.choose(c.key)==i for i,c in enumerate(model.cases))
    with np.load(mapped.TABLE,allow_pickle=False) as packed:
        assert str(packed["signature"])==mapped.signature()
    indices=[0,1,429,1223,8125,16383]
    reference=[model.cases[i] for i in indices]
    for k,p in enumerate(h.PROBES):
        observed=h.solve(reference,p.valve)
        np.testing.assert_allclose(model.normal.pressure[indices,p.site]+model.grid[indices,k,2],
                                   observed.pressure[:,p.site],atol=1.e-7,rtol=0)


def test_supply_map_priors_do_not_depend_on_sites_or_count():
    a=Session(Settings(mode="map",site="J03"))
    b=Session(Settings(mode="map",site="J01+J06+J09+QB"))
    for i in (5,11,10):
        a.commit(i)
        b.commit(i)
        assert {**a.snapshot(),"episode":None}=={**b.snapshot(),"episode":None}
        reading=mapped.catalog().grid[42,i]
        a._ingest(reading)
        b._ingest(reading)
    assert {**a.snapshot(),"episode":None}=={**b.snapshot(),"episode":None}
    assert np.isclose(a.agent.weights.sum(),1.)


@pytest.mark.parametrize("key",["J01+J01","J03+IN","OK+J12","j01","J14","QA+",None])
def test_map_rejects_invalid_selection(key):
    with pytest.raises(ValueError):
        Session(Settings(mode="map",site=key))


def test_twin_leaks_and_single_exclusive_leak():
    # The same known demand does not imply that only one quay can leak.
    s=Session(Settings(mode="map",site="QA+QB"))
    for _ in range(5):
        s.commit(s.recommend["probe"])
        s.run()
        if s.stats["stop"]:break
    assert not s.stats["ambiguous"] and s.stats["choice"]=="QA+QB"
    s.reveal()
    assert s.result["truth"]["sites"]==[12,13]
    assert s.result["saved"]>0 and s.result["correct"]


def test_map_changing_the_hidden_set_is_not_a_sensor():
    s=Session(Settings(mode="map",site="J01+J07",budget=14))
    s.commit(5);s.run()
    before=s.snapshot()
    s.change("J11+J03+J07")
    assert s.snapshot()==before
    for i in (11,10,2):
        s.commit(i);s.run()
    s.reveal()
    assert s.result["truth"]["sites"]==[2,6,10]
    assert s.result["changes"][0]["previous"]["sites"]==[0,6]
    assert s.result["replay"]


def test_rain_cell_sets_peak_and_weights_but_no_fault():
    assert np.all(Pulse(89).weights()==1)
    for k in range(N):
        w=Pulse(89,k).weights()
        assert w[k]==1 and np.count_nonzero(w==1)==1
        assert .12<w.min()<w.mean()<1
        assert 0<w@A<A.sum()
    with pytest.raises(ValueError):
        Pulse(90,13)
    with pytest.raises(ValueError):
        Case.from_points([(2,32),(2,80)])
    with pytest.raises(ValueError):
        Action("clear",1,(2,1))


def test_operator_rainfall_and_blind_sensors_are_separate():
    assert list(inspect.signature(Survey).parameters)==["profile","passive"]
    common=Pulse(101,4)
    s=FloodSession(common,Case.from_points([(1,62),(5,95),(10,84)]),24)
    t=FloodSession(common,Case(CLEAR,0),12)
    assert not hasattr(s.agent,"_trial")
    assert s.agent.available()==t.agent.available()
    plan=s.pending
    observed=s._instruments.measure(plan)
    with pytest.raises(ValueError):
        s._instruments.measure(plan)
    s.agent.accept(plan,observed)
    with pytest.raises(ValueError):
        s.agent.accept(plan,observed)
    with pytest.raises(ValueError):
        s.agent.choose(instrument=plan.key)


def test_expected_public_state_invariant_given_the_same_permitted_tape():
    # Compare every live scene, the decision and a preview. The physical judge
    # and its unobserved post-action result can be completely different.
    profile=Pulse(114,8)
    original=Case.from_points([(1,60),(7,79),(10,90)])
    trial=FloodSession(profile,original,198)
    signals=trial.agent.passive
    tape=[]
    def record(s):
        d=s.snapshot()
        del d["episode"]
        assert d["validation"] is None
        return json.dumps(d,sort_keys=True,allow_nan=False)
    reference=[record(trial)]
    while trial.pending:
        p=trial.pending
        trial.inspect()
        tape.append((p,trial.agent.log[-1]["reading"]))
        reference.append(record(trial))
    trial.predict()
    reference.append(record(trial))
    action=trial.forecast.choice
    trial.preview(action)
    reference.append(record(trial))
    iterator=iter(tape)
    def measure(_port,current):
        k,y=next(iterator)
        assert current==k
        return y
    with patch.object(RemoteScans,"detect",lambda _:signals),patch.object(RemoteScans,"measure",measure):
        alternate=FloodSession(profile,Case(CLEAR,0),548391)
        second=[record(alternate)]
        while alternate.pending:
            alternate.inspect()
            second.append(record(alternate))
        alternate.predict();second.append(record(alternate))
        alternate.preview(action);second.append(record(alternate))
    assert reference==second
    trial.execute(action);alternate.execute(action)
    assert trial.validation["points"]!=alternate.validation["points"]


def test_group_dispatch_and_water_ledger():
    s=FloodSession(Pulse(92,6),Case.from_points([(1,75),(6,100),(10,75)]),26)
    while s.pending:
        s.inspect()
    assert s.agent.points==[1,6,10] and s.agent.resolved
    assert s.agent.at==300 and s.agent.spent==408
    s.predict()
    wait=s.forecast.runs["wait"]
    for name in ("clear-group","pump-group"):
        run=s.forecast.runs[name]
        assert set(run.action.sites)=={1,6,10}
        assert joint_error(run.pipes,run.surface)[1]<1e-10
        at=run.action.delay
        assert at%DT==0
        np.testing.assert_array_equal(wait.pipes.volume[:at+1],run.pipes.volume[:at+1])
        assert not np.shares_memory(wait.pipes.spill,run.pipes.spill)
        assert run.action.cost==(15 if name=="pump-group" else 9)
    s.preview("clear-group")
    assert s.validation is None
    s.execute("clear-group")
    assert s.validation["clearedSites"]==[1,6,10]
    assert s.validation["cleared"] and s.validation["matched"]
    assert s.validation["budget"]<1e-10


def test_centre_order_and_focus_cannot_change_water_or_locate_a_fault():
    cells=((1,124),(6,95),(11,147))
    first=Pulse(124,1,cells)
    last=Pulse(147,11,tuple(reversed(cells)))
    assert first.peak==last.peak==147
    np.testing.assert_array_equal(first.weights(),last.weights())
    target=np.maximum.reduce([Pulse(r,k).weights()*r for k,r in cells])
    np.testing.assert_allclose(first.weights()*first.peak,target,rtol=2e-15)
    a=FloodSession(first,Case.from_points([(0,95),(1,66),(11,84)]),26)
    b=FloodSession(last,Case.from_points([(0,95),(1,66),(11,84)]),26)
    assert a.agent.points==b.agent.points==[]
    assert a.snapshot()["agent"]["cells"]==[dict(site=k,rain=v) for k,v in cells]
    assert a.scene==b.scene
    assert a.scene["frames"][0]["rain"]==147
    while a.pending:
        assert a.pending==b.pending
        a.inspect()
        b.inspect()
        assert a.agent.log==b.agent.log
        assert a.scene==b.scene
    assert a.agent.points==b.agent.points==[0,1,11]
    a.predict()
    b.predict()
    assert a.forecast.public()==b.forecast.public()
    for option in a.forecast.runs.values():
        assert joint_error(option.pipes,option.surface)[1]<1e-10


@pytest.mark.parametrize("cells",[
    ((1,110),(1,110)),((1,110),(12,50)),((1,109),),((1,110),(0,181)),
    ((1,110),(True,30)),((1,110),(2,False)),((1,110),(5,3.5)),((1,110),(-1,3)),
])
def test_invalid_rain_cells(cells):
    with pytest.raises(ValueError):
        Pulse(110,1,cells)


def test_recheck_is_independent_paid_and_limited():
    s=FloodSession(Pulse(145,6),Case.from_points([(6,80),(8,36),(9,41),(10,93)]),2999978907)
    for _ in range(12):
        s.inspect()
    a=s.agent
    assert a.consistent and not a.resolved
    assert len(a.used)==12 and a.spent==408 and a.at==300 and s.pending
    assert len(a.available())==1
    for j in range(2):
        plan=s.pending
        assert plan and plan.key in a.used and plan.key not in a.rechecked
        assert abs(a.mass[plan.key-36]-.5)==min(abs(a.mass[k-36]-.5) for k in a.used-a.rechecked)
        initial=next(r["reading"] for r in a.log if r["site"]==plan.key-36)
        with pytest.raises(ValueError):
            s.inspect(next(k for k in a.used if k!=plan.key))
        s.inspect()
        assert initial!=a.log[-1]["reading"]
        assert len(a.rechecked)==j+1
        assert a.spent==408+34*(j+1) and a.at==310+10*j
        assert plan.key not in a.available()
    assert not s.pending and not a.available() and s.phase=="diagnosed"
    with pytest.raises(ValueError):
        s.inspect()
    assert s._instruments._left==0
    s.predict()
    s.preview("wait")
    s.execute("wait")
    assert s.validation["budget"]<1e-10
    assert len(s.scene["frames"])==61
