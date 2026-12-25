"""Secret changes to the hidden world. Owner: codex-b. Feeds rung R-13."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from itertools import combinations

import numpy as np

from .contracts import ChangeEvent, WorldSpec
from .family import FamilyConfig


def make_change(world: WorldSpec, at_step: int, rng: np.random.Generator, kind: str = "move") -> ChangeEvent:
    """Produce the hidden world after a change.

    A move relocates a feature to an empty slot. A swap exchanges two unlike
    features, carrying their kind-specific parameters with them. A removal
    is possible only when each default kind retains at least its family count.
    Raise ValueError if the requested change has no valid candidate.
    """
    cfg = FamilyConfig()
    features = list(world.canonical().features)
    occupied = {feature.slot for feature in features}
    if not features:
        raise ValueError("cannot change a world without features")
    if len(occupied) != len(features) or max(occupied) >= cfg.board.n_slots:
        raise ValueError("world features must occupy distinct slots on the default board")

    if kind == "move":
        empty = [slot for slot in range(cfg.board.n_slots) if slot not in occupied]
        if not empty:
            raise ValueError("cannot move a feature without an empty slot")
        index = int(rng.integers(len(features)))
        slot = empty[int(rng.integers(len(empty)))]
        features[index] = replace(features[index], slot=slot)
    elif kind == "swap":
        pairs = [
            (i, j) for i, j in combinations(range(len(features)), 2)
            if features[i].kind != features[j].kind
        ]
        if not pairs:
            raise ValueError("cannot swap without two different feature kinds")
        i, j = pairs[int(rng.integers(len(pairs)))]
        first, second = features[i], features[j]
        features[i] = replace(second, slot=first.slot)
        features[j] = replace(first, slot=second.slot)
    elif kind == "remove":
        minimum = {"peg": cfg.n_pegs, "wall": cfg.n_walls, "friction": cfg.n_friction}
        counts = Counter(feature.kind for feature in features)
        if any(counts[key] < floor for key, floor in minimum.items()):
            raise ValueError("cannot remove a feature from a world below the default family counts")
        surplus = [
            i for i, feature in enumerate(features)
            if counts[feature.kind] > minimum[feature.kind]
        ]
        if not surplus:
            raise ValueError("cannot remove a feature required by the default family")
        del features[surplus[int(rng.integers(len(surplus)))]]
    else:
        raise ValueError(f"unknown change kind {kind!r}")

    world_after = replace(world, features=tuple(features)).canonical()
    return ChangeEvent(at_step, world_after, note=kind)
