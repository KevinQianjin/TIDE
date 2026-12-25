"""Ground-truth physics: a 2D ball on a Board. Owner: codex-b. Rungs R-01, R-04.

Rules that the acceptance tests pin down (docs/03-LADDER.md):
  * start: (entry_x, 0), velocity = probe.launch_velocity(); y grows downward
  * walls at x=0, x=width and y=0 reflect elastically; y=height is the exit line
  * peg at slot centre: circle of radius Feature.param, specular reflection
  * wall feature: square of half-size Feature.param centred on the slot centre, axis-aligned
  * friction feature: inside that slot, speed decays as v *= exp(-mu * ds)
  * give up at t = T_MAX (freeze the constant below) -> Observation(timeout=True)
  * deterministic: same (world, probe) -> same Observation
"""

from __future__ import annotations

import math
from typing import NamedTuple, Sequence

import numpy as np

from .contracts import Board, Observation, Probe, ProbeSpace, WorldSpec

T_MAX = 12.0  # simulated seconds before a probe counts as stuck
_CONTACT_EPS = 1e-10
_PROBE_SPACE = ProbeSpace()


def _axis_crossings(
    position: float, direction: float, low: float, high: float
) -> tuple[float, float]:
    if direction > 0.0:
        return (low - position) / direction, (high - position) / direction
    if direction < 0.0:
        return (high - position) / direction, (low - position) / direction
    # A ray traveling along a face never enters the interior.
    if low < position < high:
        return -math.inf, math.inf
    return math.inf, -math.inf


class _Box(NamedTuple):
    left: float
    right: float
    top: float
    bottom: float

    def crossings(self, x: float, y: float, dx: float, dy: float) -> tuple[float, float, float]:
        """Return the near face on each axis and the first far face along the ray."""
        near_x, far_x = _axis_crossings(x, dx, self.left, self.right)
        near_y, far_y = _axis_crossings(y, dy, self.top, self.bottom)
        return near_x, near_y, min(far_x, far_y)


class _Peg(NamedTuple):
    x: float
    y: float
    radius: float


def _collision(
    board: Board,
    pegs: list[_Peg],
    blocks: list[_Box],
    x: float,
    y: float,
    dx: float,
    dy: float,
) -> tuple[float, tuple[float, float] | None]:
    """Find the first impact or exit, following a unit direction from (x, y)."""
    side = math.inf
    if dx > 0.0:
        side = (board.width - x) / dx
    elif dx < 0.0:
        side = -x / dx

    end = math.inf
    if dy > 0.0:
        end = (board.height - y) / dy
    elif dy < 0.0:
        end = -y / dy

    distance = min(side, end)
    if end <= side and dy > 0.0:
        outgoing = None
    else:
        outgoing = (-dx if side <= end else dx, -dy if end <= side else dy)

    for block in blocks:
        near_x, near_y, far = block.crossings(x, y, dx, dy)
        near = max(near_x, near_y)
        if -_CONTACT_EPS <= near < distance and far > max(near, 0.0):
            distance = max(near, 0.0)
            outgoing = (-dx if near_x >= near_y else dx, -dy if near_y >= near_x else dy)

    for peg in pegs:
        rel_x, rel_y = peg.x - x, peg.y - y
        projection = rel_x * dx + rel_y * dy
        perpendicular = rel_x * dy - rel_y * dx
        chord_squared = peg.radius**2 - perpendicular**2
        if projection < 0.0 or chord_squared <= 0.0:
            continue
        near = projection - math.sqrt(chord_squared)
        if -_CONTACT_EPS <= near < distance:
            distance = max(near, 0.0)
            nx, ny = dx * distance - rel_x, dy * distance - rel_y
            length = math.hypot(nx, ny)
            nx, ny = nx / length, ny / length
            normal_component = dx * nx + dy * ny
            reflected_x = dx - 2.0 * normal_component * nx
            reflected_y = dy - 2.0 * normal_component * ny
            length = math.hypot(reflected_x, reflected_y)
            outgoing = reflected_x / length, reflected_y / length

    return distance, outgoing


class BoardSimulator:
    """BoardSimulator satisfies Simulator and the optional ParallelSimulator."""

    def __init__(self, board: Board | None = None) -> None:
        self.board = board or Board()

    def run_parallel(
        self, world: WorldSpec, probes: tuple[Probe, Probe]
    ) -> tuple[Observation, Observation]:
        """Independent point balls launched at the same simulated instant (ADR-0008).

        Each scalar rollout starts at time zero against the unchanged world.
        Results retain input order and exact scalar timeout encoding; neither
        ball affects the other. This does not promise concurrent CPU execution.
        """
        if len(probes) != 2:
            raise ValueError("parallel launch requires exactly two probes")
        first, second = probes
        return self.run(world, first), self.run(world, second)

    def run(self, world: WorldSpec, probe: Probe) -> Observation:
        """Advance from one collision or friction boundary to the next."""
        board = self.board
        x, y = _PROBE_SPACE.entry_x(board, probe.entry), 0.0
        vx, vy = probe.launch_velocity()
        launch_speed = math.hypot(vx, vy)
        if launch_speed == 0.0:
            return Observation(-1.0, 0.0, T_MAX, timeout=True)
        dx, dy = vx / launch_speed, vy / launch_speed
        speed = abs(probe.speed)

        pegs: list[_Peg] = []
        blocks: list[_Box] = []
        friction: list[tuple[_Box, float]] = []
        slot_width = (board.width - 2 * board.margin) / board.cols
        slot_height = (board.height - 2 * board.margin) / board.rows
        for feature in world.features:
            cx, cy = board.slot_center(feature.slot)
            size = feature.param
            if size <= 0.0:
                continue
            if feature.kind == "peg":
                pegs.append(_Peg(cx, cy, size))
            elif feature.kind == "wall":
                blocks.append(_Box(cx - size, cx + size, cy - size, cy + size))
            else:
                row, col = divmod(feature.slot, board.cols)
                cell = _Box(
                    board.margin + col * slot_width,
                    board.margin + (col + 1) * slot_width,
                    board.margin + row * slot_height,
                    board.margin + (row + 1) * slot_height,
                )
                friction.append((cell, size))

        elapsed = 0.0
        contact_directions: set[tuple[float, float]] = set()
        while elapsed < T_MAX:
            distance, outgoing = _collision(board, pegs, blocks, x, y, dx, dy)
            mu = 0.0
            for cell, coefficient in friction:
                near_x, near_y, far = cell.crossings(x, y, dx, dy)
                near = max(near_x, near_y)
                if far <= max(near, _CONTACT_EPS):
                    continue
                if near <= _CONTACT_EPS:
                    mu += coefficient
                    boundary = far
                else:
                    boundary = near
                if boundary < distance:
                    distance, outgoing = boundary, (dx, dy)

            # In a cell, d(speed)/ds = -mu * speed. Integrate dt = ds / speed(s).
            if mu:
                max_distance = math.log1p(mu * speed * (T_MAX - elapsed)) / mu
                if distance > max_distance:
                    break
                elapsed += math.expm1(mu * distance) / (mu * speed)
                speed *= math.exp(-mu * distance)
            else:
                elapsed += distance / speed
                if elapsed > T_MAX:
                    break

            x = max(0.0, min(board.width, x + dx * distance))
            if outgoing is None:
                return Observation(x, speed, min(elapsed, T_MAX))
            y = max(0.0, min(board.height, y + dy * distance))

            if distance == 0.0:
                # Coincident surfaces can send the ball back into the same contact.
                if outgoing in contact_directions:
                    break
                contact_directions.add(outgoing)
            else:
                contact_directions.clear()
            dx, dy = outgoing

        return Observation(-1.0, 0.0, T_MAX, timeout=True)

    def simulate_grid(self, worlds: Sequence[WorldSpec], probes: Sequence[Probe]) -> np.ndarray:
        """Return noiseless observation vectors in world, probe, channel order."""
        grid = np.empty((len(worlds), len(probes), 3), dtype=np.float64)
        for world_index, world in enumerate(worlds):
            for probe_index, probe in enumerate(probes):
                grid[world_index, probe_index] = self.run(world, probe).vector()
        return grid
