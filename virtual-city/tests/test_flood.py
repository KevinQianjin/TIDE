"""Drainage physics, information boundaries, active sensing and intervention."""
from __future__ import annotations
import base64
from dataclasses import replace
import json
import math

import numpy as np
import pytest

from bbx.belief import ExactBelief
from harbour.active import Predictive
from harbour.agent import Observer
from harbour.flood import hydro as h, terrain as g
from harbour.flood.forecast import Action, Forecast, WAIT, event_cube, joint_error
from harbour.flood.inference import (Agent, CREDITS, MAX_VISITS, PASSIVE, PRIOR, SENSORS,
                                     SDS, THRESHOLD, catalog)
from harbour.flood.judge import Run, Instruments
from harbour.flood.session import FloodSession


def resolve(s):
    while s.pending:
        s.inspect()
    return s


def check_mass(run):
    p, grid = run.pipes, run.surface
    assert np.min(p.volume) >= 0 and np.min(grid.depth) >= 0
    assert p.budget_error()[1] < 1e-10
    assert grid.relative < 1e-10
    assert joint_error(p,grid)[1] < 1e-10


def test_district_graph_and_surface():
    assert len(h.CASES)==145 and len(set(h.CASES))==145
    assert np.all(np.diff(h.VOL)>0) and (h.SLOPE>0).all()
    assert np.allclose(h.head(h.MAXIMUM),h.Z[:h.N])
    assert np.allclose(np.interp(h.MAXIMUM+h.OFF,h.VOL,h.RATE),h.FULL)
    assert len(g.INDEX)==1840 and g.SOURCES.shape==(12,4)
    assert np.unique(g.SOURCES).size==48
    assert np.allclose(g.X[g.SOURCES].mean(1),h.XZ[:12,0])
    assert np.allclose(g.Z[g.SOURCES].mean(1),h.XZ[:12,1])
    assert all(len(c)>0 for c in g.ROAD_CELLS)
    assert all(np.unique(left).size==len(left) and np.unique(right).size==len(right)
               for left,right,_ in g.FACES)
    assert len(g.ROAD_CELLS)==7
    for site in range(h.N):
        k=site
        for _ in range(h.N):
            k=h.DEST[k]
            if k==h.CLEAR:break
        assert k==h.CLEAR


@pytest.mark.parametrize("profile",range(len(h.RAIN)))
def test_full_rain_profiles_and_conservation(profile):
    cases=(h.CASES[0],h.Case(4,73.7),h.Case(9,88.2),h.Case(10,100))
    rain=h.rain_line(profile)
    run=h.route(cases,rain)
    water=g.streets(run,sample=30)
    assert np.all(run.flow>=0)
    assert np.all(run.flow<=run.capacity+1e-12)
    assert np.all(run.flow[:,3,10]==0)
    assert np.all(run.volume<=h.MAXIMUM+1e-12)
    assert not np.any(run.spill[0])
    assert np.all(water.peak>=water.depth.max(axis=(0,2)))
    assert (water.series.max(0)==water.peak).all()
    assert water.peak[3]>water.peak[0]
    assert water.pumped.max()==0
    assert np.all(water.depth>=0)
    assert np.all(water.closed<=water.roads)
    assert run.budget_error()[1]<1e-10
    assert water.relative<1e-10 and joint_error(run,water)[1]<1e-10


def test_no_duplicate_rain_and_no_pumping_from_dry_cells():
    p=h.route((h.CASES[0],),np.full(301,12.))
    assert p.volume.max()>0 and not p.spill.any()
    dry=g.streets(p,pump=0)
    assert not dry.depth.any() and not dry.pumped.any()
    assert not dry.seep.any() and not dry.shore.any()


@pytest.mark.parametrize("node,direction",[(8,1),(9,-1),(10,1),(11,1)])
def test_pulse_spreads_downhill_and_conserves(node,direction):
    p=h.route((h.CASES[0],),np.zeros(301))
    p.spill[1,0,node]=15.
    ground=g.streets(p)
    assert 8<np.count_nonzero(ground.depth[-1,0]>1e-5)<len(g.INDEX)
    assert ground.depth[1,0].max()>ground.depth[-1,0].max()
    # D10 has a depression to its north at z=54. The other three southern
    # inlets drain south. Both directions must emerge from one identical pulse.
    centre = np.average(g.Z,weights=ground.depth[-1,0])
    assert (centre-64.)*direction>.5
    initial = np.zeros_like(g.BED)
    initial[g.SOURCES[node]]=15./(4*g.CELL)
    energy = lambda d: np.sum(d*(g.BED+.5*d))*g.CELL
    assert energy(ground.depth[-1,0])<energy(initial)
    assert ground.relative<1e-10
    residual=ground.depth[-1,0].sum()*g.CELL+ground.shore[-1,0]+ground.seep[-1,0]
    assert residual==pytest.approx(15.)


def test_wet_lip_first_spill_matches_lab():
    line=np.zeros(901)
    line[1:481]=70
    p=h.route((h.Case(10,75),),line)
    assert np.flatnonzero(p.spill[:,0].sum(1))[0]==153
    assert p.spill[:361].sum()==pytest.approx(88.13889,abs=.0001)
    assert p.flow[360,0,10]*1000==pytest.approx(308.17,abs=.1)
    assert p.spill[360,0,10]*1000==pytest.approx(464.31,abs=.1)


def test_causal_intervals_and_known_boundaries():
    x=np.zeros((1801,1,h.N))
    x[0,0,4]=2 # past event
    x[300,0,2]=.01
    x[301,0,2]=.006
    x[600,0,2]=.005
    x[601,0,1]=.009
    x[1800,0,7]=.02
    result=event_cube(x)
    assert result.shape==(4,1,12)
    assert result.sum()==3 and result[0,0,2] and result[1,0,2] and result[3,0,7]
    line=h.rain_line(0)
    changed=line.copy()
    changed[301:]=0
    cases=(h.Case(7,48.3),)
    assert np.array_equal(h.route(cases,line).volume[:301],h.route(cases,changed).volume[:301])


def test_both_domains_share_predictive_belief():
    s=FloodSession(0,h.Case(9,71.4),26)
    a=s.agent
    assert isinstance(a.belief,ExactBelief) and isinstance(Observer().belief,ExactBelief)
    assert len(SENSORS)==49 and len(set(k.kind for k in SENSORS))==5
    assert np.isclose(a.mass.sum(),1.)
    p=s.pending
    expected=Predictive(a.weights,a.bank.signals.read(p.key,p.at),a.scale[p.key])
    mean,sigma=expected.moments()
    assert np.array_equal(p.prediction,mean)
    assert np.array_equal(p.sd,sigma)
    assert all(lo<hi for lo,hi in expected.central90())
    plan=p.public()
    s.inspect()
    assert all(a.log[0][k]==v for k,v in plan.items())
    assert a.at==p.at and a.log[0]["at"]==p.at
    assert np.isclose(a.mass.sum(),1.)
    assert a.belief.entropy()<math.log2(len(h.CASES))


def test_noise_is_paired_by_instrument_and_budget_checked_both_sides():
    private=Run.build((h.Case(4,37.33),),0)
    sensors=[Instruments(private,0,4298,"weak") for _ in range(2)]
    a=Agent(catalog(0),sensors[0].detect(),"weak")
    assert tuple(a.passive)==sensors[1].detect()
    with pytest.raises(ValueError):sensors[0].measure(replace(a.choose(),at=h.FINAL))
    seen=[]
    while (plan:=a.choose()):
        values=sensors[0].measure(plan)
        assert values==sensors[1].measure(plan)
        assert plan.key not in seen
        seen.append(plan.key)
        with pytest.raises(ValueError):sensors[0].measure(plan)
        with pytest.raises(ValueError):sensors[0].detect()
        a.accept(plan,values)
        with pytest.raises(ValueError):a.accept(plan,values)
    assert len(a.log)<=MAX_VISITS and a.at<=h.START+h.LIMIT and a.spent<=CREDITS
    assert a.status=="uncertain" and not a.resolved and a.confidence<THRESHOLD
    assert not a.available()
    assert a.public()["status"]=="uncertain"


def test_abstain_when_no_candidate_fits():
    agent=Agent(catalog(0),[44000.,30000.,63000.])
    while (probe:=agent.choose()):
        agent.accept(probe,probe.prediction)
    assert not agent.consistent and agent.status=="conflict"
    assert agent.confidence>.99 and not agent.resolved
    assert Forecast(agent).choice==WAIT.key


def test_posterior_equals_direct_likelihood():
    s=resolve(FloodSession(0,h.Case(7,71.4),2))
    a=s.agent
    logp=np.log(PRIOR)
    rows=[(PASSIVE,h.START,a.passive)]
    for visit in a.log:
        key=next(i for i,k in enumerate(SENSORS) if k.kind==visit["kind"] and k.site==visit["site"])
        rows.append((key,visit["at"],visit["reading"]))
    for key,at,reading in rows:
        diff=(np.array(reading)-a.bank.signals.read(key,at))/SDS[key]
        logp-=.5*(diff**2).sum(1)
    p=np.exp(logp-logp.max())
    assert np.allclose(a.weights,p/p.sum(),rtol=1e-10,atol=1e-13)
    assert a.best==7 and len(a.log)>=2
    assert all(math.isclose(sum(r["posterior"]),1.) for r in a.log)


def test_known_clear_world_is_allowed():
    s=resolve(FloodSession(0,h.Case(h.CLEAR,0),4298))
    assert s.agent.status=="clear"
    s.predict()
    assert list(s.forecast.options)==["wait"]
    s.preview("wait")
    s.execute("wait")
    assert s.validation["matched"] and not s.validation["cleared"]
    assert s.validation["site"]==h.CLEAR and s.validation["loss"]==0


def test_counterfactuals_share_initial_conditions_and_dispatch_delay():
    s=resolve(FloodSession(0,h.Case(9,71.4),26))
    assert s.agent.best==9 and s.agent.status=="located"
    s.predict()
    f=s.forecast
    assert f.choice==min(f.options,key=lambda k:f.options[k]["score"])
    assert len(f.options)==4
    wait=f.runs["wait"]
    for run in f.runs.values():
        a=run.action
        check_mass(run)
        assert np.array_equal(run.pipes.volume[:a.delay+1],wait.pipes.volume[:a.delay+1])
        delay=a.pump_delay if a.kind=="pump" else a.delay
        assert np.array_equal(run.surface.depth[:delay//30+1],wait.surface.depth[:delay//30+1])
        assert np.all(run.surface.pumped[-1]<=g.PUMP_RATE*max(0,h.HORIZON-a.pump_delay)+1e-9)
        assert not np.shares_memory(run.pipes.volume,s.agent.bank.pipes.volume)
    assert f.options["clear-10"]["peak"]<f.options["wait"]["peak"]
    assert f.options["pump-10"]["pumped"]>0
    a=f.options["pump-10"]
    assert a["pumpDelay"]<a["delay"] and a["cost"]>f.options["clear-10"]["cost"]
    assert len(f.public()["options"])==4
    assert any(p["band"] is None for p in f.public()["options"] if p["id"]!=f.choice)
    assert f.public()["options"][0]["band"]
    before=json.dumps(f.public(),sort_keys=True)
    s.preview("pump-10")
    s.preview("clear-10")
    assert s.validation is None
    assert before==json.dumps(f.public(),sort_keys=True)
    with pytest.raises(ValueError):s.execute("pump-10")
    s.execute("clear-10")
    v=s.validation
    assert v["matched"] and v["cleared"] and v["budget"]<1e-10
    assert 0<v["error"]<.05
    assert v["untreated"]["peak"]>v["actual"]["peak"]
    assert json.dumps(f.public(),sort_keys=True)==before
    with pytest.raises(ValueError):s.execute("clear-10")
    with pytest.raises(ValueError):s.inspect()
    with pytest.raises(ValueError):s.preview("wait")


def test_decoded_surface_and_forecast_match_private_independent_rerun():
    case=h.Case(9,71.4)
    s=resolve(FloodSession(0,case,26))
    at=s.agent.at
    s.predict()
    action=Action("pump",9)
    s.preview(action.key)
    s.execute(action.key)
    full=h.route((case,),h.rain_line(0,at+h.HORIZON),clear=9,delay=at+action.delay)
    water=g.streets(full,pump=9,delay=at+action.pump_delay)
    frames=s.scene["frames"]
    assert len(frames)==61 and frames[0]["second"]==0 and frames[-1]["second"]==1800
    decoded=np.frombuffer(base64.b64decode(s.scene["depths"]),dtype="<u2").reshape(61,-1)*.001
    assert np.allclose(decoded,water.depth[at//5::6,0],atol=.000501)
    for f in frames:
        i=at+f["second"]
        assert f["outflow"]==pytest.approx(full.flow[i,0,10])
        assert f["maxDepth"]==pytest.approx(water.depth[i//5].max())
    assert s.validation["actual"]["peak"]==pytest.approx(water.series[at//5:].max())


def test_invalid_observations_and_parameters_rejected():
    a=Agent(catalog(0),[0.,0.,0.])
    p=a.choose()
    for readings in ((1.,2.),(1.,2.,np.nan),(1e8,2.,3.)):
        with pytest.raises(ValueError):a.accept(p,readings)
        assert a.spent==0
    for sample in ([120,np.inf],[-1.],[181.]):
        with pytest.raises(ValueError):h.route((h.CASES[0],),sample)
    for site,loss in ((-1,25),(12,25),(1,0),(3,101)):
        with pytest.raises(ValueError):h.Case(site,loss)
    for key,at in ((-2,180),(-1,185),(0,181),(0,1900),(50,200)):
        with pytest.raises(ValueError):a.bank.signals.read(key,at)
    with pytest.raises(ValueError):Action("clear",12)
    with pytest.raises(ValueError):Action("wait",1)
    with pytest.raises(ValueError):Action("pump",-1)
    with pytest.raises(ValueError):h.rain_line(-1)
    with pytest.raises(ValueError):g.streets(h.route((h.CASES[0],),np.zeros(10)))
    with pytest.raises(ValueError):Forecast(a)


def test_operator_map_visit_uses_same_ledger_and_sensor_port():
    session = FloodSession(0, h.Case(9,71.4), 26)
    before = session.snapshot()
    assert len(before["instruments"]) == 49
    scan = next(i for i in before["instruments"] if i["kind"]=="scan" and i["site"]==9)
    assert scan == dict(key=45, kind="scan", site=9, cost=3.4, seconds=25)
    for bad in [False, -1, 49, 100, "45"]:
        with pytest.raises(ValueError):
            session.inspect(bad)
    assert before == session.snapshot()
    plan = session.agent.choose(instrument=45)
    session.inspect(45)
    after = session.snapshot()
    log = after["agent"]["history"]
    assert len(log)==1 and log[0]["manual"] is True
    assert all(log[0][k] == v for k,v in plan.public().items())
    assert after["agent"]["spent"]==3.4 and after["agent"]["elapsed"]==25
    assert scan not in after["instruments"]
    with pytest.raises(ValueError):
        session.inspect(45)
    assert session.snapshot() == after
    resolve(session).predict()
    assert all(o["band"] is None for o in session.snapshot()["forecast"]["options"])
    assert session.snapshot()["instruments"] == []


def test_map_visit_can_abstain_and_cannot_exceed_time_or_money():
    s = FloodSession(0, h.Case(9,71.4), 26, "weak")
    while s.pending is not None:
        options = s.snapshot()["instruments"]
        selected = max(options, key=lambda o: o["cost"])
        s.inspect(selected["key"])
        p = s.snapshot()["agent"]
        assert p["elapsed"] <= p["limit"] and p["spent"] <= p["budget"]
        assert p["count"] <= p["maxVisits"]
    assert s.agent.status in ("uncertain","conflict")
    assert s.snapshot()["validation"] is None
    with pytest.raises(ValueError):
        s.inspect(48)


@pytest.mark.parametrize("rain,site,clog", [(70,10,75),(0,12,0),(180,0,100)])
def test_live_manual_exercise_is_recomputed_under_the_public_pulse(rain,site,clog):
    storm = h.Pulse(rain)
    forcing=h.rain_line(storm)
    assert forcing[0]==0 and np.all(forcing[1:481]==rain) and not forcing[481:].any()
    s=resolve(FloodSession(storm,h.Case(site,clog),234))
    assert s.snapshot()["validation"] is None
    assert not hasattr(s.agent.bank.profile,"site")
    s.predict()
    assert all(o["band"] is None for o in s.snapshot()["forecast"]["options"])
    s.preview("wait")
    s.execute("wait")
    result=s.snapshot()["validation"]
    assert result["site"]==site and result["loss"]==clog
    assert result["budget"]<1e-9
    if rain==0:
        assert result["actual"]["peak"]==0
