"""The world grammar: what a hidden world may contain. Owner: codex-b. Rung R-02.

A world is `n_pegs` pegs + `n_walls` walls + `n_friction` friction cells on distinct slots of
the board lattice. That is the whole hypothesis space -- a judge may pick any world from it,
but never one outside it (docs/01-PRINCIPLES.md rule 1).
"""

from __future__ import annotations

import math
import argparse
from dataclasses import dataclass, field
from functools import lru_cache
from itertools import combinations

import numpy as np

from .contracts import Board, Feature, WorldSpec


@dataclass(frozen=True)
class FamilyConfig:
    board: Board = field(default_factory=Board)
    n_pegs: int = 1
    n_walls: int = 1
    n_friction: int = 1
    peg_radius: float = 0.45
    wall_half: float = 0.9
    friction_mu: float = 0.35


def enumerate_family(cfg: FamilyConfig | None = None) -> list[WorldSpec]:
    """Every canonical world in the family (deterministic order). R-02."""
    cfg = cfg if cfg is not None else FamilyConfig()
    if min(cfg.n_pegs, cfg.n_walls, cfg.n_friction) < 0:
        raise ValueError("feature counts must be nonnegative")

    slots = range(cfg.board.n_slots)
    pegs = tuple(Feature("peg", slot, cfg.peg_radius) for slot in slots)
    walls = tuple(Feature("wall", slot, cfg.wall_half) for slot in slots)
    friction = tuple(Feature("friction", slot, cfg.friction_mu) for slot in slots)
    worlds = []

    for peg_slots in combinations(slots, cfg.n_pegs):
        open_after_pegs = tuple(slot for slot in slots if slot not in peg_slots)
        for wall_slots in combinations(open_after_pegs, cfg.n_walls):
            open_after_walls = tuple(slot for slot in open_after_pegs if slot not in wall_slots)
            for friction_slots in combinations(open_after_walls, cfg.n_friction):
                features = tuple(
                    by_slot[slot]
                    for by_slot, chosen in (
                        (pegs, peg_slots),
                        (walls, wall_slots),
                        (friction, friction_slots),
                    )
                    for slot in chosen
                )
                worlds.append(WorldSpec(features=features).canonical())
    return worlds


def sample_family(
    n: int, cfg: FamilyConfig | None = None, rng: np.random.Generator | None = None
) -> list[WorldSpec]:
    """n distinct worlds drawn from the family. R-02."""
    worlds = enumerate_family(cfg)
    if not 0 <= n <= len(worlds):
        raise ValueError(f"sample size {n} is outside 0..{len(worlds)}")
    rng = rng if rng is not None else np.random.default_rng()
    indices = rng.choice(len(worlds), size=n, replace=False)
    return [worlds[index] for index in indices]


def log_prior(worlds: list[WorldSpec]) -> np.ndarray:
    """Uniform prior over the candidate set (log probabilities). R-02."""
    if not worlds:
        raise ValueError("a uniform prior requires at least one world")
    return np.full(len(worlds), -math.log(len(worlds)), dtype=np.float64)


@dataclass(frozen=True)
class OracleGap:
    """Capped probe counts for the same uniform, noiseless candidate set."""

    n_worlds: int
    n_probes: int
    depth: int
    greedy_mean: float
    optimal_mean: float

    @property
    def gap_percent(self) -> float:
        if self.optimal_mean == 0.0:
            return 0.0
        return 100.0 * (self.greedy_mean - self.optimal_mean) / self.optimal_mean


def oracle_gap_from_grid(grid: np.ndarray, depth: int = 3, *, atol: float = 1e-6) -> OracleGap:
    """Exhaust adaptive probe trees and compare with greedy noiseless EIG.

    At each node the policy knows only the candidate set left by earlier outcomes.
    Worlds have a uniform prior. A probe partitions them by its three-channel
    noiseless prediction, using the same representative-and-atol grouping as
    ``identify.equivalence_classes``. Search minimizes the mean first probe that
    identifies the true world *up to full-probe equivalence*. An unresolved leaf
    after ``depth`` probes scores ``depth + 1``, as probes_to_identify does.

    Greedy EIG maximizes the entropy of the same deterministic outcome partition.
    It is an idealized offline comparator, not the deployed Gaussian-noise selector.
    """
    raw = np.asarray(grid, dtype=np.float64)
    if raw.ndim != 3 or raw.shape[2] != 3:
        raise ValueError("grid must have shape (worlds, probes, 3)")
    n_worlds, n_probes, _ = raw.shape
    if not 1 <= n_worlds <= 60 or n_probes < 1:
        raise ValueError("expected 1..60 worlds and at least one probe")
    if not 1 <= depth <= 3 or atol < 0 or not np.isfinite(atol) or not np.isfinite(raw).all():
        raise ValueError("expected depth 1..3, nonnegative atol and finite predictions")

    # Make each probe's outcome labels. As in identify.equivalence_classes,
    # comparisons use representatives and atol rather than rounded values.
    labels = np.empty((n_probes, n_worlds), dtype=np.int16)
    for pi in range(n_probes):
        representatives: list[int] = []
        for wi in range(n_worlds):
            for outcome, rep in enumerate(representatives):
                if bool(np.all(np.abs(raw[wi, pi] - raw[rep, pi]) <= atol)):
                    labels[pi, wi] = outcome
                    break
            else:
                labels[pi, wi] = len(representatives)
                representatives.append(wi)
    # Match the full-grid equivalence definition exactly. Combining separate
    # per-probe labels can over-split a class when atol comparisons are not
    # transitive across each probe's chosen representatives.
    classes = [-1] * n_worlds
    class_representatives: list[int] = []
    for wi in range(n_worlds):
        for cls, rep in enumerate(class_representatives):
            if bool(np.all(np.abs(raw[wi] - raw[rep]) <= atol)):
                classes[wi] = cls
                break
        else:
            classes[wi] = len(class_representatives)
            class_representatives.append(wi)
    full = tuple(range(n_worlds))

    @lru_cache(maxsize=None)
    def split(state: tuple[int, ...], pi: int) -> tuple[tuple[int, ...], ...]:
        groups: dict[int, list[int]] = {}
        for wi in state:
            groups.setdefault(int(labels[pi, wi]), []).append(wi)
        return tuple(tuple(group) for group in groups.values())

    @lru_cache(maxsize=None)
    def solved(state: tuple[int, ...]) -> bool:
        return all(classes[wi] == classes[state[0]] for wi in state)

    @lru_cache(maxsize=None)
    def optimal(state: tuple[int, ...], remaining: int) -> float:
        if solved(state):
            return 0.0
        if remaining == 0:
            return 1.0
        best = float("inf")
        for pi in range(n_probes):
            groups = split(state, pi)
            if len(groups) == 1:
                continue
            after = sum(len(group) * optimal(group, remaining - 1) for group in groups) / len(state)
            best = min(best, 1.0 + after)
        return best if math.isfinite(best) else 1.0 + optimal(state, remaining - 1)

    @lru_cache(maxsize=None)
    def greedy(state: tuple[int, ...], remaining: int) -> float:
        if solved(state):
            return 0.0
        if remaining == 0:
            return 1.0
        # Equal priors imply outcome entropy is exactly noiseless EIG. np.argmax
        # tie behavior matches the public probe order: the first maximum wins.
        scores = []
        for pi in range(n_probes):
            weights = [len(group) / len(state) for group in split(state, pi)]
            scores.append(-sum(p * math.log2(p) for p in weights))
        pi = int(np.argmax(scores))
        groups = split(state, pi)
        return 1.0 + sum(len(group) * greedy(group, remaining - 1)
                         for group in groups) / len(state)

    return OracleGap(n_worlds, n_probes, depth, greedy(full, depth), optimal(full, depth))


def run_oracle(seed: int = 0, n_worlds: int = 60, depth: int = 3) -> OracleGap:
    """Run the offline oracle on a seeded subset of the public board family."""
    if seed < 0:
        raise ValueError("seed must be nonnegative")
    from .contracts import ProbeSpace
    from .sim import BoardSimulator

    worlds = sample_family(n_worlds, rng=np.random.default_rng((seed, 0)))
    probes = ProbeSpace().probes()
    return oracle_gap_from_grid(BoardSimulator().simulate_grid(worlds, probes), depth)


def oracle_results_section() -> str:
    """Reproducible R-46 table for the generated evaluation report."""
    lines = [
        "## optimal-policy oracle", "",
        "Offline, uniform prior over a seeded sample of the public board family. "
        "The search enumerates adaptive probe trees over all 27 public probes; "
        "observations are noiseless and grouped at atol=1e-6. "
        "Success means identifying the full-probe equivalence class. "
        "An unresolved leaf scores B+1 probes. Greedy EIG is exact entropy of "
        "noiseless outcomes, not the deployed Gaussian-noise selector.", "",
        "| seed | N | B | greedy EIG mean probes | optimal mean probes | gap % |",
        "|---|---|---|---|---|---|",
    ]
    for seed in (0, 1):
        result = run_oracle(seed=seed, n_worlds=60, depth=3)
        lines.append(f"| {seed} | {result.n_worlds} | {result.depth} | "
                     f"{result.greedy_mean:.6f} | {result.optimal_mean:.6f} | "
                     f"{result.gap_percent:.4f} |")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="R-46 noiseless adaptive-policy oracle")
    parser.add_argument("--oracle", action="store_true", required=True)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--n-worlds", type=int, default=60)
    parser.add_argument("--depth", type=int, default=3)
    args = parser.parse_args()
    result = run_oracle(args.seed, args.n_worlds, args.depth)
    print(f"seed={args.seed} N={result.n_worlds} B={result.depth} "
          f"probes={result.n_probes} model=noiseless uniform capped_at=B+1")
    print(f"greedy_eig_mean={result.greedy_mean:.6f} "
          f"optimal_mean={result.optimal_mean:.6f} gap_percent={result.gap_percent:.4f}")
