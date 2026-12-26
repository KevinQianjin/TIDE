"""Public candidate geometry for live playback. Never accepts a judge layout."""

from math import hypot, isclose
from pathlib import Path

import numpy as np

from ..contracts import ProbeSpace
from ..identify import sensor_advisor
from ..sim import _Box, _Peg, _collision


def candidate(sim, world, probe):
    """Trace by distance using the engine's collision primitive.

    Friction changes timing, not direction. Render only verified complete paths,
    leaving timeouts marked instead of extrapolating through the time limit.
    """
    board = sim.board
    circles, walls, cells = [], [], []
    for f in world.features:
        x, y = board.slot_center(f.slot)
        r = f.param
        if f.kind == "peg":
            circles.append(_Peg(x, y, r))
        elif f.kind == "wall":
            walls.append(_Box(x-r, x+r, y-r, y+r))
        else:
            cells.append([x, y])
    obs = sim.run(world, probe)
    view = dict(circles=circles, rectangles=walls, cells=cells, timeout=obs.timeout, path=[])
    if obs.timeout:
        return view
    x, y = ProbeSpace().entry_x(board, probe.entry), 0.0
    vx, vy = probe.launch_velocity()
    speed = hypot(vx, vy)
    dx, dy = vx/speed, vy/speed
    points = [[x, y]]
    for _ in range(256):
        distance, outgoing = _collision(board, circles, walls, x, y, dx, dy)
        x = min(board.width, max(0., x + dx * distance))
        y = min(board.height, max(0., y + dy * distance))
        if distance > 0:
            points.append([x, y])
        if outgoing is None:
            if isclose(x, obs.exit_x, abs_tol=1e-7):
                view["path"] = points
            break
        dx, dy = outgoing
    return view


def decorate(trace, sim, family, prior, probes):
    """Derive every frame and the final equivalence class from public predictions."""
    meta = trace.meta
    frames = []
    for step, row in zip(trace.steps, meta["posteriors"], strict=True):
        top = sorted(row, key=row.get, reverse=True)[:3]
        frames.append([dict(id=i, **candidate(sim, family[int(i)], step.probe)) for i in top])
    meta["frames"] = frames
    board = sim.board
    meta["board"] = dict(width=board.width, height=board.height, cols=board.cols, rows=board.rows)
    if not frames:
        return
    row = meta["posteriors"][-1]
    grid = prior.predictor(prior.worlds, probes)
    best = int(max(row, key=row.get))
    group = np.flatnonzero(np.all(abs(grid - grid[best]) <= 1e-6, axis=(1, 2))).tolist()
    if len(group) > 1 and sum(row.get(str(i), 0) for i in group) >= .9:
        meta["ambiguity"] = dict(size=len(group), probes=len(probes),
                                 advice=sensor_advisor(family, probes, sim.simulate_grid, group)[:3])


def comparison():
    """Project the generated baseline table without transcribing any scores."""
    path = Path(__file__).resolve().parents[2] / "docs" / "RESULTS.md"
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf8").splitlines():
        if line.startswith("| "):
            cells = [s.strip().split(" [")[0] for s in line.strip("|").split("|")]
            if cells[0] in {"baseline", "random", "fixed", "map_only", "disagreement", "eig"}:
                rows.append([cells[i] for i in (0, 1, 2, 4)])
    return rows
