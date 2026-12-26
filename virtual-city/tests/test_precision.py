"""Invariants for weak-restriction diagnosis. Original service tests unchanged."""
from dataclasses import replace
import csv
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest

from harbour.flood import drawdown, precision
from harbour.flood.blind import (CAP, COST, CREDITS, DISTRICT, FIXED, LIMIT,
                                 REMOTE, SECONDS, THRESHOLD, DrainObserver, Request)
from harbour.flood.dispatch import DrainJob, encode_reading
from harbour.flood.drawdown import (LOCAL_SD, NORMAL, PAIRS, PAIR_SD, REGULATED,
                                    STANDARD, TIMES, pooled, regulated, response)
from harbour.flood.hydro import (Case, CLEAR, FULL, MAXIMUM, N, Pulse, SHAFT,
                                START, route)
from harbour.flood.plant import ObservationPort, Plant


def test_unchanged_meter_and_budget():
    assert (CAP, LIMIT, CREDITS, FIXED, COST, THRESHOLD) == (15, 150, 512, 36, 34, .95)
    assert TIMES == (3, 6, 10) and SECONDS == 10
    np.testing.assert_array_equal(LOCAL_SD, np.maximum(1., .032*NORMAL[:, 2:]) * np.ones((1, 3)))
    np.testing.assert_array_equal(PAIR_SD, np.maximum(1.35, .015*pooled(NORMAL)[:, 2:]) * np.ones((1, 3)))
    with pytest.raises(ValueError):
        Request(DISTRICT, START + 10, mode=REGULATED)
    with pytest.raises(ValueError):
        Request(REMOTE, START + 20, mode="answer")
    assert Request(REMOTE, START+20, mode=REGULATED).price == COST


def test_active_response_uses_heads_only_and_matches_mass_balance():
    # The preset (including its feed) must be identical for all hypotheses.
    # Collect the solver inputs and corrupt any incidental capacity metadata.
    captured = []
    def audit(*args, **kwargs):
        stream = route(*args, **kwargs)
        assert stream.budget_error()[1] < 1.e-9
        captured.append(stream)
        stream.capacity[:] = np.nan
        stream.after[:] = np.inf
        return stream

    for site in range(N):
        cases = (Case(CLEAR, 0), Case(site, 1), Case(site, 100), Case((site+1) % N, 99))
        with patch.object(drawdown, "route", audit):
            traces = regulated(cases, site)
        flow = captured[-1]
        assert traces.shape == (4, 3)
        assert np.max(np.abs(traces)) <= 420.0001
        np.testing.assert_allclose(traces[0], np.asarray(TIMES)*35., atol=1.e-7)
        np.testing.assert_array_equal(traces[0], traces[-1])
        assert np.all(traces[0] > traces[1]) and np.all(traces[1] > traces[2])
        assert np.count_nonzero(flow.catchment) == 1
        assert flow.catchment[site] == pytest.approx(FULL[site] - SHAFT*.035)
        np.testing.assert_allclose(flow.volume[0, :, site], MAXIMUM[site] - SHAFT*.420)
        assert np.count_nonzero(flow.volume[0]) == len(cases)
        assert np.linalg.norm((traces[0]-traces[1])/LOCAL_SD[site]) > 5.
    assert len(captured) == N


def test_same_noise_schedule_no_free_measurements_and_no_future_water():
    seed = 9081564
    world = Plant.build(Pulse(160, 7), Case.from_points([(3, 1), (4, 22), (10, 75)]))
    district = Request(DISTRICT, START + SECONDS)
    initial = ObservationPort(world, seed).measure(district)
    world.pipes.volume[START+1:] = np.nan
    world.pipes.flow[START+1:] = np.nan
    world.pipes.rain[START+1:] = np.nan
    port = ObservationPort(world, seed)
    assert port.measure(district) == initial
    noise = np.random.default_rng(np.random.SeedSequence(seed).spawn(5)[3]).normal(0., LOCAL_SD, (3, N, 3))
    for n, mode in enumerate((REGULATED, STANDARD, REGULATED)):
        visit = Request(REMOTE+3, START + (2+n)*SECONDS, mode=mode)
        y = port.measure(visit)
        assert len(encode_reading(visit, y)) == 3
        template = regulated(world.cases, 3)[0] if mode == REGULATED else response(world.cases, (3,))[0, 0]
        np.testing.assert_array_equal(y, np.round(template+noise[n, 3], 1))
        with pytest.raises(ValueError):
            port.measure(visit)
    with pytest.raises(ValueError):
        port.measure(replace(visit, at=visit.at + SECONDS))


def test_joint_model_matches_direct_likelihood():
    prior, _ = precision.calibration()
    grid = precision.library()
    sums = pooled(NORMAL).copy()
    sums[0] -= (1., 2., 4.)
    model = precision.PairedModel(sums, prior)
    assert prior[0] == pytest.approx(.82)
    assert set(range(101)).issubset(precision.LOSS) and .5 in precision.LOSS
    np.testing.assert_allclose(model.joint[0], model.joint[0].T, atol=1.e-14)
    chi = (((sums[0] - grid["paired"][0]) / PAIR_SD[0])**2).sum(axis=-1)
    for site, mode, index in ((0, REGULATED, 2), (1, STANDARD, 5), (1, REGULATED, 5)):
        y = grid[mode][site, index] + [.1, -.2, .3]
        model.observe(site, mode, y)
        local = np.square((y - grid[mode][site])/LOCAL_SD[site]).sum(axis=1)
        chi += local[:, None] if site == 0 else local[None, :]
    direct = np.outer(prior, prior) * np.exp(-.5 * chi)
    np.testing.assert_allclose(model.joint[0], direct/direct.sum(), atol=1.e-13)
    np.testing.assert_allclose(model.joint.sum((1, 2)), 1.)
    assert model.missed([]) == pytest.approx(1. - model.joint[:, 0, 0].prod())
    assert model.missed(range(N)) == 0.


def test_inconsistent_regulated_trace_cannot_authorize_service():
    agent = DrainObserver()
    port = ObservationPort(Plant.build(Pulse(70), Case(3, 1)), 772)
    first = agent.choose()
    agent.accept(first, port.measure(first))
    paid = agent.choose()
    assert paid.mode == REGULATED
    agent.accept(paid, (350., -400., 300.))
    assert agent.status == "conflict" and agent.choose() is None


def test_identical_packets_different_answers_in_separate_workers():
    # Keep both workers on exactly the same permitted observations. Only
    # execution can expose different answers. This also covers mode transport.
    reference = DrainJob(Pulse(135, 3), Case.from_points([(3, 1), (8, 6)]), seed=127)
    alternate = DrainJob(Pulse(0), Case(11, 80), seed=991)
    def same():
        a, b = reference.snapshot(), alternate.snapshot()
        a.pop("episode")
        b.pop("episode")
        assert a == b and a["validation"] is None
    try:
        assert reference.channel.process.pid != alternate.channel.process.pid
        same()
        lengths = []
        while reference.pending:
            request = reference.pending
            assert request == alternate.pending
            data = reference._instruments.measure(request)
            lengths.append(len(encode_reading(request, data)))
            with patch.object(ObservationPort, "measure", return_value=data):
                reference.inspect()
                alternate.inspect()
            same()
        assert lengths == [57] + [3] * (len(lengths)-1)
        assert 3 <= len(lengths) <= CAP
        assert any(r.get("mode") == REGULATED for r in reference.report["history"])
        assert reference.report["points"] == [3,8] and reference.report["status"] == "located"
        for job in (reference, alternate):
            job.predict()
            job.preview("mechanical")
        same()
        for job in (reference, alternate):
            assert job.channel.closed
            job.execute("mechanical")
        assert reference.validation["matched"] and reference.validation["cleared"]
        assert not alternate.validation["matched"] and alternate.validation["remaining"] == [11]
    finally:
        reference.channel.close()
        alternate.channel.close()


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"


def test_frozen_holdout_independent_counts_and_budget():
    fit = json.loads((ROOT / "app/harbour/flood/precision.json").read_bytes())
    dev, blind, ref, stress = [json.loads((REPORTS / f"precision-{k}.json").read_bytes())
                               for k in ("dev", "blind", "reference", "stress")]
    assert len({fit["seed"], dev["seed"], blind["seed"], ref["seed"], stress["seed"], 88432771}) == 6
    assert dev["files"] == blind["files"] == stress["files"]
    for name, digest in blind["files"].items():
        assert sha256((ROOT / "app/harbour/flood" / name).read_bytes()).hexdigest() == digest
    with (REPORTS / "precision-blind.csv").open(encoding="utf8", newline="") as source:
        records = list(csv.DictReader(source))
    for group in ("light", "regular", "clear", "mixed", "onePercent"):
        rows = [r for r in records if r["group"] == group]
        summary = blind[group]["V6"]
        assert [int(r["i"]) for r in rows] == list(range(summary["n"]))
        exact = 0
        for r in rows:
            truth = {int(p.split("/")[0]): int(p.split("/")[1]) for p in r["truth"].split()}
            guessed = set(map(int, r["estimated"].split()))
            steps = r["path"].split()
            visits = [int(p[:-1]) for p in steps]
            assert all(0 <= k < N and visits.count(k) <= 3 for k in visits)
            assert int(r["visits"]) == len(steps)+1 <= CAP
            assert int(r["regulated"]) == sum(p.endswith("r") for p in steps)
            assert float(r["cost"])*10 == pytest.approx(FIXED + len(steps)*COST)
            assert min(truth.values(), default=0) == int(r["loss"])
            assert len(truth) == int(r["count"])
            confirmed = r["status"] in ("clear", "located")
            assert bool(int(r["abstain"])) != confirmed
            if confirmed:
                assert float(r["confidence"]) >= .95
                assert guessed <= set(visits)
                assert any(set(pair) <= set(visits) for pair in PAIRS)
            assert int(r["exact"]) == int(confirmed and guessed == set(truth))
            exact += int(r["exact"])
        assert exact == summary["exact"]
        assert summary["rate"] == pytest.approx(exact/len(rows))
        if group == "light":
            assert len(rows) >= 2000 and summary["wilson95"][0] > .90
            for band, goal in zip(("1-4","5-9","10-14","15-34"), (.85,.95,.97,.99), strict=True):
                lo, hi = map(int, band.split("-"))
                subset = [r for r in rows if lo <= int(r["loss"]) <= hi]
                assert summary["minimum"][band]["n"] == len(subset)
                assert sum(int(r["exact"]) for r in subset) / len(subset) >= goal
            for fee in stress["pricing"]:
                eligible = [r for r in rows if float(r["cost"]) +
                            int(r["regulated"])*fee["addPerRegulated"] <= CREDITS/10+1.e-9]
                assert fee["fixedExact"] == sum(int(r["exact"]) for r in eligible)
                assert fee["expandedExact"] == exact
        if group == "regular":
            assert exact/len(rows) >= .99
        if group == "clear":
            assert sum(r["status"] == "located" for r in rows)/len(rows) <= .01


def test_weak_trace_replays_are_separate_from_the_existing_proof():
    proof = json.loads((REPORTS / "precision-boundary.json").read_bytes())
    assert proof["separateProcess"] and proof["synthetic"] and proof["ignored"] == ["episode"]
    assert proof["pairs"] == proof["distinctAnswersAfterDispatch"] == 64
    assert proof["differences"] == 0 and proof["regulatedInputs"] >= 64
    assert proof["preDecisionComparisons"] > proof["identicalInputs"]
    assert proof["files"] == json.loads((REPORTS / "precision-blind.json").read_bytes())["files"]
