import math

import numpy as np
import pytest

from bbx.contracts import Board, Feature, ParallelSimulator, Probe, ProbeSpace, WorldSpec
from bbx.family import enumerate_family
from bbx.sim import T_MAX, BoardSimulator


def test_empty_board_straight_probe():
    sim = BoardSimulator()
    probe = Probe(entry=1, angle=0.0, speed=3.0)

    obs = sim.run(WorldSpec(), probe)

    assert not obs.timeout
    assert obs.exit_x == pytest.approx(ProbeSpace().entry_x(sim.board, probe.entry), abs=1e-6)
    assert obs.exit_speed == pytest.approx(probe.speed, abs=1e-6)
    assert obs.flight_time == pytest.approx(sim.board.height / probe.speed)


def test_mirrored_world_mirrors_exit():
    sim = BoardSimulator()
    left = WorldSpec((Feature("peg", 0, 0.55), Feature("friction", 10, 0.35)))
    right = WorldSpec((Feature("peg", 3, 0.55), Feature("friction", 9, 0.35)))

    a = sim.run(left, Probe(entry=0, angle=0.0, speed=3.0))
    b = sim.run(right, Probe(entry=2, angle=0.0, speed=3.0))

    assert not a.timeout and not b.timeout
    assert a.exit_speed < 3.0
    assert a.exit_x == pytest.approx(sim.board.width - b.exit_x, abs=1e-6)
    assert a.exit_speed == pytest.approx(b.exit_speed, abs=1e-6)
    assert a.flight_time == pytest.approx(b.flight_time, abs=1e-6)


def test_exit_speed_never_exceeds_launch_speed():
    sim = BoardSimulator()
    worlds = (
        WorldSpec(),
        WorldSpec((Feature("peg", 0, 0.7),)),
        WorldSpec((Feature("wall", 6, 0.9),)),
        WorldSpec((Feature("peg", 0, 0.7), Feature("wall", 6, 0.9), Feature("friction", 9, 0.35))),
    )

    for world in worlds:
        for probe in ProbeSpace().probes():
            obs = sim.run(world, probe)
            assert 0.0 <= obs.exit_speed <= probe.speed


def test_same_input_produces_same_observation():
    sim = BoardSimulator()
    world = WorldSpec((Feature("peg", 0, 0.55), Feature("friction", 10, 0.35)))
    probe = Probe(entry=0, angle=0.0, speed=3.0)

    obs = sim.run(world, probe)
    assert not obs.timeout
    assert obs == sim.run(world, probe)


def test_peg_on_straight_path_deflects_ball():
    sim = BoardSimulator()
    world = WorldSpec((Feature("peg", 0, 0.55),))
    probe = Probe(entry=0, angle=0.0, speed=3.0)

    empty = sim.run(WorldSpec(), probe)
    deflected = sim.run(world, probe)

    assert not deflected.timeout
    assert abs(deflected.exit_x - empty.exit_x) > 0.2


def test_friction_on_path_reduces_speed():
    sim = BoardSimulator()
    world = WorldSpec((Feature("friction", 4, 0.35),))
    probe = Probe(entry=0, angle=0.0, speed=3.0)

    empty = sim.run(WorldSpec(), probe)
    damped = sim.run(world, probe)
    slot_height = sim.board.height / sim.board.rows

    assert not damped.timeout
    assert damped.exit_speed < empty.exit_speed
    assert damped.exit_speed == pytest.approx(probe.speed * math.exp(-0.35 * slot_height))
    assert damped.flight_time > empty.flight_time


def test_path_along_slot_edge_does_not_enter_friction_cell():
    sim = BoardSimulator()
    probe = Probe(entry=1, angle=0.0, speed=3.0)
    empty = sim.run(WorldSpec(), probe)

    for slot in (1, 2):
        world = WorldSpec((Feature("friction", slot, 0.35),))
        assert sim.run(world, probe) == empty


def test_trapped_between_block_and_top_wall_times_out():
    sim = BoardSimulator(Board(cols=3))
    world = WorldSpec((Feature("wall", 4, 0.9),))
    probe = Probe(entry=1, angle=0.0, speed=3.0)

    obs = sim.run(world, probe)

    assert obs.timeout
    assert obs.flight_time == T_MAX
    assert obs.vector().tolist() == [-1.0, 0.0, T_MAX]


def test_side_wall_reflection_preserves_speed_and_flight_time():
    sim = BoardSimulator()
    probe = Probe(entry=2, angle=30.0, speed=4.0)
    vx, vy = probe.launch_velocity()
    entry_x = ProbeSpace().entry_x(sim.board, probe.entry)
    exit_time = sim.board.height / vy
    unconstrained_x = entry_x + vx * exit_time

    obs = sim.run(WorldSpec(), probe)

    assert not obs.timeout
    assert obs.exit_x == pytest.approx(2.0 * sim.board.width - unconstrained_x)
    assert obs.exit_speed == pytest.approx(probe.speed)
    assert obs.flight_time == pytest.approx(exit_time)


def test_grid_matches_scalar_observations_exactly():
    sim = BoardSimulator()
    worlds = enumerate_family()[:100]
    probes = ProbeSpace().probes()

    grid = sim.simulate_grid(worlds, probes)

    assert grid.shape == (100, 27, 3)
    assert grid.dtype == np.float64
    expected = np.array([[sim.run(world, probe).vector() for probe in probes] for world in worlds])
    np.testing.assert_array_equal(grid, expected)


def test_grid_preserves_timeout_encoding():
    sim = BoardSimulator(Board(cols=3))
    world = WorldSpec((Feature("wall", 4, 0.9),))
    probe = Probe(entry=1, angle=0.0, speed=3.0)

    grid = sim.simulate_grid([world], [probe])

    np.testing.assert_array_equal(grid, [[[-1.0, 0.0, T_MAX]]])


def test_grid_preserves_empty_axes():
    sim = BoardSimulator()
    world = WorldSpec()
    probe = Probe(entry=0, angle=0.0, speed=3.0)

    assert sim.simulate_grid([], [probe]).shape == (0, 1, 3)
    assert sim.simulate_grid([world], []).shape == (1, 0, 3)
    assert sim.simulate_grid([], []).shape == (0, 0, 3)


def test_parallel_matches_scalar_and_grid_exactly():
    sim = BoardSimulator()
    assert isinstance(sim, ParallelSimulator)
    probes = ProbeSpace().probes()
    worlds = enumerate_family()[::61]
    grid = sim.simulate_grid(worlds, probes)
    for i, world in enumerate(worlds):
        for j in range(len(probes)):
            k = (j + 1) % len(probes)
            pair = (probes[j], probes[k])
            observed = sim.run_parallel(world, pair)
            assert isinstance(observed, tuple) and len(observed) == 2
            assert observed == (sim.run(world, pair[0]), sim.run(world, pair[1]))
            np.testing.assert_array_equal([obs.vector() for obs in observed], grid[i, [j, k]])


def test_parallel_common_start_and_input_order():
    sim = BoardSimulator()
    world = WorldSpec()
    slow, fast = Probe(0, 0.0, 2.0), Probe(2, 0.0, 4.0)
    first, second = sim.run_parallel(world, (slow, fast))
    assert not first.timeout and not second.timeout
    assert first.flight_time == pytest.approx(sim.board.height / slow.speed)
    assert second.flight_time == pytest.approx(sim.board.height / fast.speed)
    assert first.flight_time > second.flight_time
    assert first.exit_x == pytest.approx(ProbeSpace().entry_x(sim.board, slow.entry))
    assert second.exit_x == pytest.approx(ProbeSpace().entry_x(sim.board, fast.entry))
    assert sim.run_parallel(world, (fast, slow)) == (second, first)


def test_parallel_repetition_duplicates_and_world_immutability():
    sim = BoardSimulator()
    world = enumerate_family()[0]
    before = world.to_dict()
    a, b = ProbeSpace().probes()[0], ProbeSpace().probes()[-1]
    result = sim.run_parallel(world, (a, b))
    assert sim.run_parallel(world, (a, b)) == result
    assert sim.run_parallel(world, (b, a)) == result[::-1]
    assert sim.run_parallel(world, (a, a)) == (result[0], result[0])
    assert world.to_dict() == before


def test_parallel_mixed_timeout_does_not_delay_or_timeout_other_ball():
    sim = BoardSimulator(Board(cols=3))
    world = WorldSpec((Feature('wall', 4, 0.9),))
    trapped, clear = Probe(1, 0.0, 3.0), Probe(0, 0.0, 3.0)
    timeout, exit_obs = sim.run_parallel(world, (trapped, clear))
    assert timeout.timeout and timeout.vector().tolist() == [-1.0, 0.0, T_MAX]
    assert not exit_obs.timeout
    assert exit_obs.flight_time == pytest.approx(sim.board.height / clear.speed)
    assert exit_obs == sim.run(world, clear)
    assert sim.run_parallel(world, (clear, trapped)) == (exit_obs, timeout)
    np.testing.assert_array_equal(sim.simulate_grid([world], [trapped, clear])[0],
                                  [timeout.vector(), exit_obs.vector()])


@pytest.mark.parametrize('arity', [0, 1, 3, 4])
def test_parallel_rejects_invalid_arity_before_any_simulation(monkeypatch, arity):
    sim = BoardSimulator()

    def forbidden(*args):
        pytest.fail('Invalid arity reached scalar simulation')

    monkeypatch.setattr(sim, 'run', forbidden)
    with pytest.raises(ValueError, match='exactly two'):
        sim.run_parallel(WorldSpec(), (Probe(0, 0.0, 2.0),) * arity)
