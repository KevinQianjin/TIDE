"""Scientific and information-boundary checks for the local district."""
from __future__ import annotations
import json
import math
import numpy as np
import pytest

from harbour import hydraulics as h
from harbour.agent import Observer, replay, STRATEGIES
from harbour.session import Session, Settings, select_case, phone_catalog


def visit(s, k=None):
    k=s.recommend["probe"] if k is None else k
    s.commit(k)
    before=json.loads(json.dumps(s.snapshot()["pending"]))
    s.run()
    assert all(s.records[-1][k]==v for k,v in before.items())
    return s.records[-1]


def test_topology_is_one_connected_physical_network():
    topology=h.topology()
    assert len(topology["edges"])==20 and len(topology["nodes"])==15
    assert h.B.shape==(14,20) and np.linalg.matrix_rank(h.B)==14
    assert np.allclose(h.INC.sum(0),0)
    assert (len(h.STANDARD),len(h.EXTRA))==(12,2)
    assert topology["worlds"]==141
    for p in h.PROBES:
        assert all(p.site in h.EDGES[m][:2] for m in p.meters)
        assert 0<=p.valve<h.M and p.cost>0


def test_every_solution_preserves_mass_energy_and_emitter_law():
    c=h.catalog()
    expected=np.array([case.load*h.DEMAND for case in h.CASES])
    coeff=np.array([case.coeffs() for case in h.CASES])
    for v,s in [(None,c.normal),*c.valves.items()]:
        assert s.residual<2e-10 and 1<=s.iterations<60
        assert np.isfinite(s.pressure).all() and s.pressure.min()>0
        assert np.allclose(s.pressure,(s.head-h.HEIGHT[:-1])*h.G)
        assert np.allclose(s.leaks,coeff*np.sqrt(s.pressure/h.G))
        assert np.max(abs(s.flow@h.B.T+expected+s.leaks))<2e-10
        assert np.max(abs(s.flow[:,0]-(expected+s.leaks).sum(1)))<2e-9
        head_drop=s.head@h.B+h.HEAD*h.INC[-1]
        assert np.max(abs(head_drop-h.resistance(v)*s.flow*abs(s.flow)))<1e-8
        if v is not None:
            assert np.all(abs(s.flow[:,v])<=abs(c.normal.flow[:,v])+1e-7)


@pytest.mark.parametrize("setting",[dict(head=0),dict(friction_factor=-.5),dict(demand_scale=math.nan)])
def test_reject_invalid_hydraulics(setting):
    with pytest.raises(ValueError):h.solve(**setting)


def test_stronger_leak_reduces_pressure_and_increases_feed():
    t=h.catalog().normal
    for load in h.LOADS:
        for k in range(h.N):
            ix=[select_case('OK',load=load)]+[select_case(h.SITES[k],l,load) for l in range(3)]
            assert np.all(np.diff(t.pressure[ix,k])<0)
            assert np.all(np.diff(t.leaks[ix,k])>0)
            assert np.all(np.diff(t.flow[ix,0])>0)


def test_identifiability_ceiling_and_extra_measurement():
    c=h.catalog()
    assert len(c.members)==132 and sum(len(m)>1 for m in c.members)==9
    assert len(np.unique(c.grid.round(7).reshape(141,-1),axis=0))==141
    for load in h.LOADS:
        for severity in range(3):
            a,b=[select_case(k,severity,load) for k in ("QA","QB")]
            assert sorted(c.members[c.class_of[a]])==[a,b]
            assert np.max(abs(c.grid[a,h.STANDARD]-c.grid[b,h.STANDARD]))<1e-8
            for k in h.EXTRA:
                assert abs(c.grid[a,k,1]-c.grid[b,k,1])>2


def test_no_truth_in_observer_rows_and_weights_match_independent_bayes():
    a=Observer()
    assert not hasattr(a,'hidden') and all(not w.features for w in a.rows)
    k=5
    measured=h.catalog().grid[4,k]+np.array([.08,-.1,.3])
    ll=-.5*np.square((a.public.grid[:,k]-measured)/h.BASE_SIGMA).sum(1)
    expected=np.exp(ll-ll.max())
    a.update(k,measured)
    np.testing.assert_allclose(a.weights,expected/expected.sum(),atol=1e-14,rtol=0)


def test_locked_forecast_mean_exact_marginal_intervals_and_valve_preview():
    a=Observer()
    for k,probe in enumerate(h.PROBES):
        f=a.forecast(k)
        expected=a.weights@h.catalog().grid[:,k]
        np.testing.assert_allclose(expected,f["mean"])
        preview=f['restricted']
        np.testing.assert_allclose(preview['pressure'][probe.site]-expected[0],expected[2],atol=1e-11)
        np.testing.assert_allclose(preview['flow'],a.weights@h.catalog().valves[probe.valve].flow)
        for j,pair in enumerate(f['interval']):
            for bound,q in zip(pair,[.05,.95]):
                z=(bound-h.catalog().grid[:,k,j])/a.sigma[j]
                assert sum(w*.5*math.erfc(-x/math.sqrt(2)) for w,x in zip(a.weights,z))==pytest.approx(q,abs=1.e-8)


@pytest.mark.parametrize('mode',STRATEGIES)
def test_every_policy_ranks_the_same_public_options_and_uses_no_judge(mode):
    s1=Session(Settings(mode="lab",site="QB",strategy=mode,seed=2))
    s2=Session(Settings(mode="lab",site="J09",strategy=mode,seed=2))
    p=s1.snapshot()
    q=s2.snapshot()
    assert {k:v for k,v in p.items() if k!="episode"}=={k:v for k,v in q.items() if k!="episode"}
    assert 'site' not in p['config'] and 'load' not in p['config']
    assert sorted(r["probe"] for r in p["ranking"])==list(h.STANDARD)
    assert len(p["advice"])==2 and p["recommended"]["probe"] in h.STANDARD
    assert all(np.isfinite(r["score"]) and r["bits"]>=0 for r in p["ranking"])
    if mode=="random":
        assert p['recommended']['probe']==int(np.random.default_rng((2,0,710)).integers(12))
    s1.commit(2); s2.commit(2)
    assert s1.pending==s2.pending and 'reading' not in s1.pending and 'truth' not in s1.pending


def test_demo_change_is_private_predictions_replay_and_repair_is_conservative():
    s=Session(Settings())
    for i in range(3):visit(s)
    assert s.stats["ambiguous"] and s.stats["confidence"]==pytest.approx(.5,abs=.001)
    assert s.recommend["probe"] in h.EXTRA
    visit(s)
    assert s.stats["choice"]=="QB" and s.stats["stop"] and s.used==3
    snap=json.dumps(s.snapshot(),sort_keys=True)
    before=s.agent.weights.copy()
    s.change()
    assert snap==json.dumps(s.snapshot(),sort_keys=True)
    np.testing.assert_array_equal(before,s.agent.weights)
    with pytest.raises(ValueError):s.change()
    for i in range(4):visit(s)
    assert [r["step"] for r in s.records if r["alarm"]]==[6]
    assert s.stats["choice"]=="J03" and s.stats["stop"]
    assert replay(s.records).weights==pytest.approx(s.agent.weights,abs=1e-12)
    assert s.result is None and s.snapshot()['pending'] is None
    s.reveal()
    assert s.result["correct"] and s.result["replay"] and not s.result['unresolved']
    assert s.result['changes'][0]['detected']==6
    assert s.result['changes'][0]['recovered']==8
    assert s.result['repair']['key']=='OK'
    assert s.result['saved']==pytest.approx(sum(s.result['truth']['leaks'])*86.4)
    assert s.result['saved']==pytest.approx(371.2127428,abs=1e-5)
    assert not s.snapshot()['allowed']
    for fn in (s.change,s.reveal,s.run,lambda:s.commit(1)):
        with pytest.raises(ValueError):fn()


def test_no_free_lookahead_or_premature_reveal():
    s=Session(Settings(mode="lab",site="OK",budget=1))
    with pytest.raises(ValueError):s.reveal()
    with pytest.raises(ValueError):s.run()
    s.commit(0)
    for fn in (s.change,s.reveal,lambda:s.commit(1)):
        with pytest.raises(ValueError):fn()
    s.run()
    assert s.available==list(h.EXTRA)
    visit(s,h.EXTRA[0])
    assert s.available==[] and s.used==1
    with pytest.raises(ValueError):s.commit(h.EXTRA[1])
    s.reveal()
    assert s.result["saved"]==pytest.approx(0)
    assert s.result['unseen']==2


def test_admit_ambiguity_and_separate_decision_score():
    s=Session(Settings())
    for _ in range(3):visit(s)
    s.reveal()
    assert s.result["unresolved"] and set(s.result["equivalent"])=={'QA','QB'}
    assert s.result["correct"]==(s.stats["choice"]==s.result["truth"]["key"])


def test_repeated_probes_dont_inflate_unseen_forecasts():
    s=Session(Settings(monitor=False))
    for _ in range(2):visit(s,3)
    s.change()
    visit(s,3)
    s.reveal()
    assert s.result["unseen"]==1 and s.used==3
    assert all(not r["alarm"] for r in s.records)
    assert s.result['changes'][0]['detected'] is None


def test_paired_device_change_history_reconciles_only_at_reveal():
    s=Session(Settings(mode="phone"))
    catalogue=phone_catalog()
    indices=[select_case("QB"),select_case("QB"),select_case("J03")]
    for j,k in zip(indices,[11,13,2]):
        s.commit(k);s.run()
        assert s.waiting and s.snapshot()['result'] is None
        with pytest.raises(ValueError):s.respond([1,2,3])
        s.respond(catalogue['grid'][j][k])
        assert not s.waiting
        with pytest.raises(ValueError):s.respond(catalogue['grid'][j][k])
    for invalid in ([],indices[1:],[-1]*3,[indices[0]]*3,[indices[-1]]*3):
        with pytest.raises(ValueError):s.reveal(indices[-1],invalid)
    assert s.result is None
    s.reveal(indices[-1],indices)
    assert s.result["changes"][0]["after"]==2
    assert s.result["truth"]["key"]=="J03" and s.result['initial']['key']=='QB'
    assert s.result["replay"]


@pytest.mark.parametrize("invalid",[[1,2],[np.nan,0,1],[np.inf,2,3],[0,0,1e7]])
def test_bad_sensor_data_does_not_update(invalid):
    a=Observer()
    with pytest.raises(ValueError):a.update(0,invalid)
    assert a.count==0 and not a.recent
