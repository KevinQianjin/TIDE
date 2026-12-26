"""Observation models for paid, isolated drawdown tests.

All tables are forward solves on public hypotheses. A paired meter contributes
one joint likelihood, even after one endpoint has been tested repeatedly.
"""
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

from .drawdown import (GROUP, LOCAL_SD, NORMAL, PAIRS, PAIR_SD, REGULATED,
                       STANDARD, pooled, regulated, response)
from .hydro import Case, N

# Retain whole percentage points through the dynamic range of the new
# instrument. Some narrow shafts never clip, even at 100%.
LOSS = np.r_[np.arange(0., 10.5, .5), np.arange(11., 101.)]
SIZE = len(LOSS)
LOSS.flags.writeable = False


@lru_cache(maxsize=1)
def library():
    hypotheses = tuple(Case.from_points((i, float(v)) for i in range(N) if v) for v in LOSS)
    ordinary = response(hypotheses).transpose(1, 0, 2)
    active = np.stack([regulated(hypotheses, i) for i in range(N)])
    paired = np.stack([ordinary[i, :, None] + ordinary[j, None, :] for i, j in PAIRS])
    for array in (ordinary, active, paired):
        array.flags.writeable = False
    return {STANDARD: ordinary, REGULATED: active, "paired": paired}


@lru_cache(maxsize=1)
def calibration():
    raw = json.loads(Path(__file__).with_name("precision.json").read_bytes())
    weights = np.asarray(raw["conditional"], float)
    if (raw["loss"] != LOSS.tolist() or weights.shape != (SIZE - 1,)
            or not np.all(weights > 0) or not np.isclose(weights.sum(), 1.)):
        raise ValueError("Invalid calibration")
    prior = np.r_[.82, .18 * weights]
    prior.flags.writeable = False
    return prior, raw["screen"]


def contrasts(sums):
    """Matched, whitened deficits, one per installed meter."""
    direction = pooled(NORMAL) / PAIR_SD
    direction /= np.linalg.norm(direction, axis=1, keepdims=True)
    return np.sum(direction * ((pooled(NORMAL) - sums) / PAIR_SD), axis=-1)


def needs_precision(sums, trunk_z):
    # Preserve the inexpensive ordinary protocol for very pronounced
    # anomalies, except where a second meter suggests a faint restriction.
    gate = calibration()[1]
    z = contrasts(sums)
    # One strong meter can conceal a mixed event. Require corroboration
    # by another meter or a separate extreme trunk excursion (four times
    # the ordinary alarm threshold). The trunk never updates likelihoods.
    signals = z[z > gate["floor"]]
    if len(signals) == 1:
        return bool(signals[0] < gate["peak"] or np.max(abs(trunk_z)) < 16.)
    return bool(len(signals) < 2 or np.min(signals) < gate["joint"]
                or np.linalg.norm(trunk_z) < 4.)


def binary(p):
    q = np.clip(p, 1.e-15, 1. - 1.e-15)
    return -q * np.log2(q) - (1. - q) * np.log2(1. - q)


@lru_cache(maxsize=2)
def overlap(mode):
    # Bhattacharyya overlap for normals with the original equal covariance.
    # The array is independent of the readings and of the posteriors.
    grid = library()[mode] / LOCAL_SD[:, None, :]
    difference = grid[:, :, None] - grid[:, None, :]
    values = np.exp(-.125 * np.einsum("ijkl,ijkl->ijk", difference, difference))
    values.flags.writeable = False
    return values


class PairedModel:
    def __init__(self, sums, prior):
        self.log_prior = np.log(np.outer(prior, prior))
        diff = (np.asarray(sums)[:, None, None, :] - library()["paired"]) / PAIR_SD[:, None, None, :]
        self.residuals = np.einsum("ijkl,ijkl->ijk", diff, diff)
        self.joint = np.empty_like(self.residuals)
        self.bits = np.empty(len(PAIRS))
        for k in range(len(PAIRS)):
            self._update(k)

    def _update(self, k):
        logp = self.log_prior - .5 * self.residuals[k]
        logp -= logp.max()
        p = self.joint[k]
        np.exp(logp, out=p)
        total = p.sum()
        p /= total
        self.bits[k] = (np.log(total) - np.sum(p * logp)) / np.log(2.)

    def observe(self, i, mode, y):
        delta = (np.asarray(y) - library()[mode][i]) / LOCAL_SD[i]
        chi = np.einsum("ij,ij->i", delta, delta)
        k = GROUP[i]
        self.residuals[k] += chi[:, None] if i == PAIRS[k][0] else chi[None, :]
        self._update(k)

    def missed(self, points):
        """Exact posterior probability of any restriction outside the plan."""
        probability = 1.
        for (a, b), pair in zip(PAIRS, self.joint):
            if a not in points and b not in points:
                probability *= pair[0, 0]
            elif b not in points:
                probability *= pair[:, 0].sum()
            elif a not in points:
                probability *= pair[0, :].sum()
        return max(0., 1. - probability)


def values(marginals, mode):
    """Information about presence and size, discounted for indistinguishable
    outcomes. Capped responses correctly provide zero size discrimination.
    """
    affinity = overlap(mode)
    similar = np.einsum("ijk,ik->ij", affinity, marginals)
    bits = -np.sum(marginals * np.log2(np.maximum(similar, 1.e-300)), axis=1)
    fault = marginals[:, 1:].sum(axis=1)
    same = (affinity[:, 0, 1:] * marginals[:, 1:]).sum(axis=1)
    separation = np.clip(1. - same / np.maximum(fault, 1.e-15), 0., 1.)
    presence = binary(fault) * separation
    return presence, np.maximum(bits, 0.)
