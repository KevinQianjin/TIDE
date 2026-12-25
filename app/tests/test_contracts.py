"""Contracts are frozen: these tests are the executable copy of docs/02-CONTRACTS.md."""

from __future__ import annotations

import numpy as np
import pytest

from bbx.contracts import (Board, ChangeEvent, EpisodeTrace, Feature, Observation, Probe,
                           ProbeSpace, Selection, SensorConfig, StepRecord, WorldSpec)


def test_board_grid():
    b = Board()
    assert b.n_slots == b.cols * b.rows
    xs = [b.slot_center(i)[0] for i in range(b.n_slots)]
    assert min(xs) > 0 and max(xs) < b.width
    assert b.slot_of(*b.slot_center(5)) == 5
    assert b.slot_of(-1, 0.5) is None
    assert b.exit_bin(-1.0) == -1
    assert 0 <= b.exit_bin(11.9) < 6


def test_probe_space_and_kinematics():
    sp = ProbeSpace()
    ps = sp.probes()
    assert len(ps) == len(sp) == 27
    assert ps[0] == Probe(entry=0, angle=-30.0, speed=2.0)
    assert sp.index(ps[7]) == 7
    vx, vy = Probe(entry=0, angle=0.0, speed=2.0).launch_velocity()
    assert vx == 0.0 and vy == 2.0  # y grows downward
    vx, vy = Probe(entry=0, angle=30.0, speed=2.0).launch_velocity()
    assert vx > 0 and vy > 0  # positive angle steers right
    b = Board()
    assert sp.entry_x(b, 0) < sp.entry_x(b, 1) < sp.entry_x(b, 2)


def test_observation_encoding():
    o = Observation(exit_x=3.0, exit_speed=1.0, flight_time=2.0)
    assert o.vector().tolist() == [3.0, 1.0, 2.0]
    assert Observation(exit_x=-1.0, exit_speed=0.0, flight_time=4.0, timeout=True).vector().tolist() == [-1.0, 0.0, 4.0]


def test_sensor_noise_is_reproducible_and_masked():
    b, o = Board(), Observation(exit_x=6.0, exit_speed=2.0, flight_time=3.0)
    s = SensorConfig()
    a = s.corrupt(o, b, np.random.default_rng(1))
    b2 = s.corrupt(o, b, np.random.default_rng(1))
    assert a == b2 and a != o
    blind = SensorConfig(observe=(True, False, True))
    c = blind.corrupt(o, b, np.random.default_rng(1))
    assert c.exit_speed == pytest.approx(o.exit_speed)
    t = Observation(exit_x=-1.0, exit_speed=0.0, flight_time=4.0, timeout=True)
    assert s.corrupt(t, b, np.random.default_rng(1)) == t


def test_world_spec_canonical_and_roundtrip():
    w = WorldSpec(features=(Feature("wall", 3, 0.9), Feature("peg", 1, 0.45)), label="W-001")
    c = w.canonical()
    assert [f.slot for f in c.features] == [1, 3]
    assert WorldSpec.from_dict(w.to_dict()) == w
    with pytest.raises(ValueError):
        Feature("lava", 0)
    with pytest.raises(ValueError):
        Feature("peg", -1)


def test_parallel_simulator_is_an_optional_extension():
    from bbx.contracts import ParallelSimulator, Simulator

    board0, obs = Board(), Observation(1.0, 1.0, 1.0)

    class Scalar:
        board = board0

        def run(self, world, probe):
            return obs

        def simulate_grid(self, worlds, probes):
            return np.zeros((0, 0, 3))

    class Paired(Scalar):
        def run_parallel(self, world, probes):
            return (obs, obs)

    assert isinstance(Scalar(), Simulator)
    assert not isinstance(Scalar(), ParallelSimulator)  # still a valid Simulator
    assert isinstance(Paired(), ParallelSimulator) and isinstance(Paired(), Simulator)


def test_parallel_batch_metadata_is_validated():
    from bbx.contracts import check_parallel_batches

    probe, obs = Probe(0, 0.0, 2.0), Observation(5.5, 1.2, 3.1)
    steps = tuple(StepRecord(step=i, probe=probe, observation=obs, selector="eig") for i in (1, 2, 3, 4))

    def trace(batches, posteriors=None, mode="parallel"):
        meta = {"probe_mode": mode, "probe_batches": batches}
        if posteriors is not None:
            meta["posteriors"] = posteriors
        return EpisodeTrace(scenario="parallel", seed=0, steps=steps, meta=meta)

    good = trace([{"steps": [1, 2], "selection_after_step": 0},
                  {"steps": [3, 4], "selection_after_step": 2}], posteriors=[{}, {}, {}, {}])
    check_parallel_batches(good)
    check_parallel_batches(EpisodeTrace.from_json(good.to_json()))  # survives the JSON round-trip
    check_parallel_batches(EpisodeTrace(scenario="mini", seed=0, steps=steps))  # scalar: nothing to check

    for bad in (
        trace([{"steps": [1, 2], "selection_after_step": 1},   # selection_after_step != a - 1
               {"steps": [3, 4], "selection_after_step": 2}]),
        trace([{"steps": [1, 3], "selection_after_step": 0},   # not contiguous
               {"steps": [2, 4], "selection_after_step": 1}]),
        trace([{"steps": [1, 2], "selection_after_step": 0},
               {"steps": [2, 3], "selection_after_step": 1}]),  # a step in two batches / gap
        trace([{"steps": [1, 2], "selection_after_step": 0}]),  # does not cover every step
        trace([{"steps": [1, 2], "selection_after_step": 0},
               {"steps": [3, 4], "selection_after_step": 2}], posteriors=[{}, {}]),
        trace([{"steps": [1, 2], "selection_after_step": 0},
               {"steps": [3, 4], "selection_after_step": 2}], mode="serial"),
    ):
        with pytest.raises(ValueError):
            check_parallel_batches(bad)

    # empty budget: empty steps, posteriors and batches are valid
    check_parallel_batches(EpisodeTrace(scenario="parallel", seed=0, steps=(),
                                        meta={"probe_mode": "parallel", "probe_batches": [],
                                              "posteriors": []}))


def test_trace_json_roundtrip():
    step = StepRecord(step=0, probe=Probe(0, 0.0, 2.0), observation=Observation(5.5, 1.2, 3.1),
                      selector="eig", rationale={"expected_info_bits": 0.4, "pick": "a"}, entropy_after=2.1)
    tr = EpisodeTrace(scenario="mini", seed=0, steps=(step,), truth_label="W-001", meta={"budget": 6})
    assert EpisodeTrace.from_json(tr.to_json()) == tr
    assert ChangeEvent(at_step=4, world_after=WorldSpec(), note="x").world_after.features == ()
    assert Selection(probe=step.probe, rationale={"a": 1}).rationale["a"] == 1
