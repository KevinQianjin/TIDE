"""Acceptance criteria for the alternate physical district protocol."""
import csv
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

from harbour.flood import manifold
from harbour.flood.blind import CAP, COST, CREDITS, FIXED, LIMIT, THRESHOLD
from harbour.flood.dispatch import encode_reading
from harbour.flood.drawdown import PAIRS, PAIR_SD, LOCAL_SD, NORMAL, pooled, TIMES
from harbour.flood.economy import Acquisition, Limited, networks, BLOCKS, continuation_state, limited_features
from harbour.flood.hydro import Case, Pulse, N, START, route
from harbour.flood.metered import PulsedPlant, PulsedJob, LimitedJob
from harbour.flood.plant import ObservationPort
from harbour.flood.precision import LOSS

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"


def test_public_pulse_is_conservative_fixed_and_not_a_capacity_echo():
    captures=[]
    def audit(*args, **kwargs):
        stream = route(*args,**kwargs)
        assert stream.budget_error()[1] < 1e-8
        # Neither the measurement nor posterior can use capacity metadata.
        stream.capacity[:] = -1.e6
        stream.after[:] = np.nan
        captures.append(stream)
        return stream
    cases=(Case.from_points([]), Case(0,1), Case(1,1), Case(9,24),
           Case.from_points((i,100) for i in range(N)))
    with patch.object(manifold,"route",audit):
        y=manifold.sums(cases)
    assert len(captures)==12 and y.shape==(len(cases),6,3)
    assert np.max(np.abs(y)) < 900 and np.isfinite(y).all()
    assert not np.allclose(y[1,0],y[2,0])
    np.testing.assert_allclose(y[1,0,:2],y[2,0,:2],atol=1e-8)
    np.testing.assert_array_equal(y[1,1:],y[0,1:])
    np.testing.assert_array_equal(y[3,:5],y[0,:5])
    for i,p in enumerate(captures):
        assert p.volume.shape[0] == 11 and np.all(p.volume[0] == p.volume[0,0])
        assert p.rain[0]==0. and np.all(p.rain[1:]>=0.)
        assert np.count_nonzero(np.diff(p.rain[1:])) <= 1
    for c,row in zip(cases,y,strict=True):
        values=dict(c.points)
        for j,(a,b) in enumerate(PAIRS):
            u,v=(LOSS.searchsorted(values.get(i,0)) for i in (a,b))
            np.testing.assert_allclose(row[j],manifold.table()[j,u,v],atol=1.e-10)


def test_all_supports_have_exact_probabilities_and_unit_costs():
    assert (CAP, COST, CREDITS, FIXED, LIMIT, THRESHOLD)==(15,34,512,36,150,.95)
    assert TIMES == (3,6,10)
    np.testing.assert_allclose(PAIR_SD, np.maximum(1.35,.015*pooled(NORMAL)[:,2:])*np.ones((1,3)))
    assert len(np.unique(BLOCKS,axis=0)) == 4096
    # An artificial product posterior with known support at every site.
    rng=np.random.default_rng(612048)
    pair=rng.random((6,12,12))
    pair/=pair.sum((1,2),keepdims=True)
    probs=networks(pair)
    assert probs.sum()==pytest.approx(1.)
    for k,(a,b) in enumerate(PAIRS):
        assert probs[BLOCKS[:,a]].sum()==pytest.approx(pair[k,1:,:].sum())
        assert probs[BLOCKS[:,a]&BLOCKS[:,b]].sum()==pytest.approx(pair[k,1:,1:].sum())


def test_district_noise_paid_confirmation_and_observation_width():
    answers=Case.from_points(((0,1),(4,4),(8,9)))
    world=PulsedPlant.build(Pulse(145),answers)
    seed=14057
    a=Acquisition()
    port=ObservationPort(world,seed)
    initial=a.choose()
    y=port.measure(initial)
    rng=np.random.default_rng(np.random.SeedSequence(seed).spawn(5)[1])
    np.testing.assert_array_equal(y.sums,np.round(rng.normal(manifold.sums((answers,))[0],PAIR_SD),1))
    assert len(encode_reading(initial,y))==57
    a.accept(initial,y)
    assert not a.resolved and a.spent==FIXED and a.at==START+10
    with pytest.raises(ValueError):
        port.measure(initial)
    noise=np.random.default_rng(np.random.SeedSequence(seed).spawn(5)[3]).normal(0.,LOCAL_SD,(3,12,3))
    while p:=a.choose():
        i=p.site
        y=port.measure(p)
        assert len(encode_reading(p,y))==3
        np.testing.assert_array_equal(y,np.round(world.pressure_test(i,p.mode)+noise[a.counts[i],i],1))
        a.accept(p,y)
        probs=networks(a.joint)
        np.testing.assert_allclose(probs@BLOCKS,a.mass[:N],atol=1.e-11)
        assert a.confidence==pytest.approx(probs.max())
    assert a.points==[0,4,8] and a.resolved and a.confidence>=THRESHOLD
    assert a.fine.missed(a.points)<=.005
    assert set(a.points)<set(np.flatnonzero(a.counts))
    assert a.spent==FIXED+(len(a.log)-1)*COST
    assert a.at==START+10*len(a.log)


@pytest.mark.parametrize("job_type",[PulsedJob,LimitedJob])
def test_frozen_packets_separate_worker_vs_local(job_type):
    args=(Pulse(120,7),Case.from_points(((1,2),(7,6))))
    a=job_type(*args,seed=842211)
    b=job_type(*args,seed=842211,isolated=False)
    try:
        assert not hasattr(a,"agent") and a.channel.process.pid
        while a.pending:
            assert a.pending==b.pending
            assert a.validation is None and b.validation is None
            assert json.dumps(a.report, allow_nan=False) == json.dumps(b.report, allow_nan=False)
            a.inspect()
            b.inspect()
        assert b.pending is None
        assert json.dumps(a.report, allow_nan=False) == json.dumps(b.report, allow_nan=False)
        assert a.report["points"]==[1,7] and a.report["status"]=="located"
        for job in (a,b):
            job.predict()
            job.preview(job.forecast.choice)
            job.execute(job.selected)
            assert job.validation["matched"] and job.validation["cleared"]
    finally:
        a.channel.close()
        b.channel.close()


def test_limited_early_exit_is_not_a_correct_or_authorized_repair():
    case=Case.from_points((i,8) for i in range(N))
    job=LimitedJob(Pulse(0),case,seed=1432,isolated=False)
    try:
        while job.pending:
            job.inspect()
        assert job.report["count"]==3 and job.report["status"]=="uncertain"
        assert continuation_state(job.agent)[0]>9.
        assert not job.agent.resolved
        job.predict()
        assert list(job.forecast.options)==["wait"]
        job.preview("wait")
        job.execute("wait")
        assert job.validation["matched"] is None and len(job.validation["remaining"])==N
    finally:
        job.channel.close()


def test_complete_policy_never_withdraws_on_density():
    for n in range(1,13):
        case=Case.from_points((j,8) for j in range(n))
        world=PulsedPlant.build(Pulse(0),case)
        port=ObservationPort(world,1432)
        policy=Acquisition()
        while request:=policy.choose():
            policy.accept(request,port.measure(request))
        assert policy.resolved and policy.points==list(range(n))
        assert 1+n+int(n<N) <= len(policy.log) <= 15


def test_original_measurement_results_and_code_are_still_reproducible():
    frozen=json.loads((REPORTS/"precision-blind.json").read_bytes())
    for name,digest in frozen["files"].items():
        assert sha256((ROOT/"app/harbour/flood"/name).read_bytes()).hexdigest()==digest
    assert sha256((ROOT/"experiments/service.py").read_bytes()).hexdigest()=="f4c76ec32de934839cfae14a7cc0b1004a07a3c9b867c20134953c374fa48ff6"


def test_accounting_all_blind_episodes_including_early_referrals():
    folder=ROOT/"reports"
    result=json.loads((folder/"economy-holdout.json").read_bytes())
    fitted=json.loads((folder/"economy-fit.json").read_bytes())
    assert len({result["seed"],result["oldSeed"],fitted["seed"],88432771})==4
    assert list(Limited.coefficients)==fitted["frontier"]["4.96"]["coefficients"]
    for filename,expected in result["files"].items():
        assert sha256((ROOT/filename).read_bytes()).hexdigest()==expected
    values={}
    paired={}
    with (folder/"economy-holdout.csv").open(encoding="utf8",newline="") as source:
        for row in csv.DictReader(source):
            name,kind=row["group"],row["model"]
            items=values.setdefault((name,kind),[])
            assert int(row["i"])==len(items)
            truth={int(p.split("/")[0]) for p in row["truth"].split()}
            proposed=set(map(int,row["estimated"].split()))
            path=[int(p[:-1]) for p in row["path"].split()]
            seen=set(path)
            resolved=row["status"] in ("located","clear")
            assert all(i in range(N) and path.count(i)<=3 for i in path)
            n=1+len(path)
            assert n==int(row["visits"])<=15 and len(seen)==int(row["distinct"])
            assert (3.6+3.4*len(path))==pytest.approx(float(row["credits"]))
            if resolved:
                assert proposed<=seen and (len(proposed)==N or seen-proposed)
                assert any(set(p)<=seen for p in PAIRS)
                assert float(row["confidence"])>=.95
            else:
                assert not int(row["hits"])
            assert int(row["abstain"])==int(not resolved)
            assert int(row["exact"])==int(resolved and truth==proposed)
            if name=="light":
                assert paired.setdefault(row["i"],row["truth"])==row["truth"]
                assert len(truth)==int(row["count"])
            items.append((n,int(row["exact"]),int(row["abstain"]),len(truth)))

    def check_totals(rows,reported):
        visits,correct,uncertain,_=map(sum,zip(*rows))
        assert len(rows)==reported["n"] and correct==reported["exact"]
        assert uncertain==reported["abstain"]
        assert len(rows)-correct-uncertain==reported["wrong"]
        assert visits==reported["visits"] and visits/len(rows)==pytest.approx(reported["mean"])

    for (name,kind),rows in values.items():
        reported=result[name][kind]
        check_totals(rows,reported)
        if name=="light" and kind in ("pulsed","limited","previous"):
            # Check every chart filter, including the overlapping dense group.
            assert len(rows)==len(paired)
            for key,group in reported["count"].items():
                lo,hi=map(int,key.split("-"))
                check_totals([r for r in rows if lo<=r[3]<=hi],group)
    for kind in ("pulsed","limited"):
        assert result["light"][kind]["n"]==20000
        assert result["light"][kind]["wilson95"][0]>.90
        assert result["regular"][kind]["rate"]>=.99
        assert result["clear"][kind]["wrong"]==0
    assert result["light"]["pulsed"]["earlyUnresolved"]==0
    assert result["light"]["limited"]["mean"]<=5
    assert result["light"]["limited"]["mean95"][1]<5
    assert result["light"]["limited"]["abstain"]>0
    assert result["light"]["limited"]["earlyUnresolved"]==result["light"]["limited"]["abstain"]
    # The dense group must remain visible even if the constrained policy
    # performs poorly on it. The operating default must cover that group.
    assert result["light"]["pulsed"]["count"]["4-12"]["rate"]>=.90
    for key,target in (("1-4",.85),("5-9",.95),("10-14",.97),("15-34",.99)):
        for kind in ("pulsed","limited"):
            assert result["light"][kind]["minimum"][key]["rate"]>=target


def test_reserved_water_volume_and_discrimination():
    # The public pulse depends on design flow only. The amount held back
    # preserves a positive response to modest changes on the switched side.
    original=manifold.RESERVE
    assert 0 < original < .01
    for j,(left,right) in enumerate(PAIRS):
        for i in (left,right):
            q=manifold.programme(i)
            with patch.object(manifold,"RESERVE",0.):
                full=manifold.programme(i)
            bound=original*manifold.FULL[i]*manifold.STEPS if i==right else 0.
            assert full.sum()-q.sum()==pytest.approx(bound)
            assert np.all(q>=0.)
            np.testing.assert_array_equal(q[:7],full[:7])
        pair=manifold.table()[j]
        i=LOSS.searchsorted(1.)
        # The trunk pair has different design flows. Compare each side
        # with its own expected response, not a common ordering of losses.
        scale=1000*manifold.STEPS/manifold.SHAFT
        dl=pair[0,0,-1]-pair[i,0,-1]
        dr=pair[0,0,-1]-pair[0,i,-1]
        assert dl==pytest.approx(.01*manifold.FULL[left]*scale)
        assert dr==pytest.approx(original*manifold.FULL[right]*scale)
        assert dl>0 and dr>0 and not np.isclose(dl,dr)


def test_limited_features_use_observation_only_and_do_not_change_billing():
    a=Limited()
    b=Acquisition()
    world=PulsedPlant.build(Pulse(100),Case.from_points((j,7) for j in range(12)))
    port=ObservationPort(world,312452)
    for _ in range(3):
        request=a.choose()
        assert request==b.choose()
        observed=port.measure(request)
        a.accept(request, observed)
        b.accept(request, observed)
    assert limited_features(a)==limited_features(b)
    assert continuation_state(a)[0]>9. and limited_features(a)[0]==8.5
    assert a.spent==b.spent==FIXED+2*COST
    assert a.status=="uncertain" and b.status=="investigating"
    assert not a.resolved and not b.resolved
    assert a.confidence==b.confidence
