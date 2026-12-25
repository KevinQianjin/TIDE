"""Identifiability: which worlds cannot be told apart by any allowed probe. Owner: opencode seat O.

Rungs R-11 (equivalence classes) and R-12 (which extra sensor would resolve a class).
Definition used everywhere in this repo:
  two worlds w, w' are equivalent under ProbeSpace P iff for every p in P the predicted
  observation vectors are equal within `atol` (a noiseless, noise-free notion).
"""

from __future__ import annotations

import math
from typing import Sequence

import numpy as np

from .contracts import Belief, Probe, WorldSpec

_ATOL = 1e-6
_EXTRA_ANGLES = (-45.0, 45.0)
_PROBE_COST = 1.0


def equivalence_classes(worlds: Sequence[WorldSpec], probes: Sequence[Probe], predictor, atol: float = 1e-6) -> list[list[int]]:
    """Partition of world indices into behaviourally identical classes. R-11.

    Two worlds share a class iff for every probe in `probes` their predicted 3-vectors
    agree within `atol` on every channel. Groups and their members are returned in
    ascending index order, groups sorted by their first index.
    """
    n_worlds = len(worlds)
    if n_worlds == 0:
        return []
    probe_list = list(probes)
    if not probe_list:
        return [list(range(n_worlds))]

    raw = np.asarray(predictor(worlds, probe_list), dtype=np.float64)
    expected = (n_worlds, len(probe_list), 3)
    if raw.shape != expected:
        raise ValueError(f"predictor returned shape {raw.shape}, expected {expected}")

    groups: list[list[int]] = []
    representatives: list[int] = []
    for i in range(n_worlds):
        for group_idx, rep in enumerate(representatives):
            if bool(np.all(np.abs(raw[i] - raw[rep]) <= atol)):
                groups[group_idx].append(i)
                break
        else:
            representatives.append(i)
            groups.append([i])
    return groups


def unresolved(belief: Belief, classes: Sequence[Sequence[int]]) -> list[int]:
    """Return the MAP world's class when it is unresolved (size > 1), else an empty list.

    Truthiness tells the UI whether to show the "cannot distinguish" badge; the returned
    indices name the worlds that still fit. R-11 helper.
    """
    idx = belief.map_index()
    for cls in classes:
        if idx in cls:
            return list(cls) if len(cls) > 1 else []
    return []


def _candidate_probes(probes: Sequence[Probe]) -> list[Probe]:
    """Small added-observation set: new angles at existing entries + one added entry.

    The frozen Predictor only maps (worlds, probes) -> (W, P, 3), so a board-slot
    sensor cannot be predicted without a contract change. The candidate set is limited
    to probe-shaped observations that the existing Predictor can simulate immediately:
      * new probe types at existing entries: angles +/-45 deg (when absent) across the
        existing speeds;
      * a new probe entry (max existing entry + 1) across the existing angles/speeds.
    """
    probe_list = list(probes)
    entries = sorted({p.entry for p in probe_list}) or [0]
    angles = sorted({p.angle for p in probe_list}) or [0.0]
    speeds = sorted({p.speed for p in probe_list}) or [2.0]
    existing = set(probe_list)
    candidates: list[Probe] = []

    new_angles = [a for a in _EXTRA_ANGLES if all(abs(a - ang) > 1e-9 for ang in angles)]
    for entry in entries:
        for angle in new_angles:
            for speed in speeds:
                probe = Probe(entry=int(entry), angle=float(angle), speed=float(speed))
                if probe not in existing and probe not in candidates:
                    candidates.append(probe)

    new_entry = max(entries) + 1
    for angle in angles:
        for speed in speeds:
            probe = Probe(entry=int(new_entry), angle=float(angle), speed=float(speed))
            if probe not in existing and probe not in candidates:
                candidates.append(probe)
    return candidates


def _predict_responses(
    class_worlds: Sequence[WorldSpec],
    candidates: Sequence[Probe],
    predictor,
) -> tuple[np.ndarray, np.ndarray]:
    n = len(class_worlds)
    m = len(candidates)
    try:
        raw = np.asarray(predictor(class_worlds, list(candidates)), dtype=np.float64)
        if raw.shape == (n, m, 3):
            return raw, np.ones(m, dtype=bool)
    except (KeyError, IndexError, ValueError):
        pass

    raw = np.full((n, m, 3), np.nan, dtype=np.float64)
    valid = np.zeros(m, dtype=bool)
    for j, probe in enumerate(candidates):
        try:
            one = np.asarray(predictor(class_worlds, [probe]), dtype=np.float64)
        except (KeyError, IndexError, ValueError):
            continue
        if one.shape != (n, 1, 3):
            continue
        raw[:, j, :] = one[:, 0, :]
        valid[j] = True
    return raw, valid


def _noiseless_eig_bits(responses: np.ndarray, atol: float = _ATOL) -> float:
    """EIG about class membership under a uniform prior, in the noiseless limit.

    This is R-05's EIG with y_i the noiseless response of class member i: the
    conditional posterior collapses onto the response-equivalence group containing i.
    With group sizes g (sum g = n), EIG = log2(n) - (1/n) * sum_g g * log2(g).
    """
    n = len(responses)
    if n <= 1:
        return 0.0
    group_sizes: list[int] = []
    representatives: list[int] = []
    for i in range(n):
        for group_idx, rep in enumerate(representatives):
            if bool(np.all(np.abs(responses[i] - responses[rep]) <= atol)):
                group_sizes[group_idx] += 1
                break
        else:
            representatives.append(i)
            group_sizes.append(1)
    if len(group_sizes) <= 1:
        return 0.0
    h_before = math.log2(n)
    expected_after = sum(g * math.log2(g) for g in group_sizes) / n
    return float(max(0.0, h_before - expected_after))


def sensor_advisor(worlds: Sequence[WorldSpec], probes: Sequence[Probe], predictor, cls: list[int]) -> list[dict]:
    """Rank added observations (new probe type / added probe entry) that separate `cls`.

    Candidate set (small, fully simulatable through the frozen Predictor): new probe
    angles +/-45 deg at existing entries and speeds, plus one added entry beyond the
    largest existing entry at the existing angles and speeds. We do not invent a
    board-slot sensor because Predictor only accepts Probe objects and returns
    (W, P, 3) observation vectors; a board-slot reading would need a contract change.
    Each candidate costs one launch (cost = 1.0), so ranking is by info_bits / cost.

    Score: expected information gain about class membership under a uniform prior over
    `cls`, using the R-05 noiseless-limit EIG (see `_noiseless_eig_bits`). Every class
    member's response is predicted with `predictor`; candidates that do not separate
    any members (info_bits == 0) are omitted. Returns dicts best first:
        {"kind": "probe", "where": ..., "info_bits": float, "cost": float}
    R-12.
    """
    member_indices = sorted({int(i) for i in cls})
    if len(member_indices) <= 1:
        return []
    if member_indices[0] < 0 or member_indices[-1] >= len(worlds):
        raise IndexError(f"class indices outside 0..{len(worlds) - 1}: {member_indices}")

    candidates = _candidate_probes(probes)
    if not candidates:
        return []
    class_worlds = [worlds[i] for i in member_indices]
    responses, valid = _predict_responses(class_worlds, candidates, predictor)

    ranked: list[tuple[float, dict]] = []
    for j, probe in enumerate(candidates):
        if not valid[j]:
            continue
        info_bits = _noiseless_eig_bits(responses[:, j, :])
        if info_bits <= 0.0:
            continue
        cost = float(_PROBE_COST)
        entry = {
            "kind": "probe",
            "where": f"probe(entry={probe.entry}, angle={probe.angle:g}, speed={probe.speed:g})",
            "info_bits": float(info_bits),
            "cost": cost,
        }
        ranked.append((info_bits / cost, entry))

    ranked.sort(key=lambda pair: (-pair[0], pair[1]["kind"], pair[1]["where"]))
    return [entry for _, entry in ranked]
