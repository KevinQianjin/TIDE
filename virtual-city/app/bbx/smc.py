"""Sequential Monte Carlo (particle) belief for large or uncountable families. Owner: O. R-16."""

from __future__ import annotations

from dataclasses import replace
from typing import Sequence

import numpy as np

from .contracts import Observation, Predictor, Probe, SensorConfig, WorldSpec


def _entropy_bits(probs: np.ndarray) -> float:
    nz = probs > 0.0
    if not np.any(nz):
        return 0.0
    return float(-np.sum(probs[nz] * np.log2(probs[nz])))


def _normalize_log(log_weights: np.ndarray) -> np.ndarray:
    arr = np.asarray(log_weights, dtype=np.float64)
    if arr.ndim != 1 or arr.size == 0:
        raise ValueError("log weights must be a nonempty 1-D array")
    maximum = float(np.max(arr))
    if not np.isfinite(maximum):
        raise ValueError("particle belief requires at least one finite weight")
    total = maximum + float(np.log(np.sum(np.exp(arr - maximum))))
    return arr - total


def _jitter_world(world: WorldSpec, rng: np.random.Generator, jitter: float) -> WorldSpec:
    """Diffuse continuous feature parameters while keeping the kind/slot structure."""
    if jitter <= 0.0:
        return world
    features = []
    for feature in world.features:
        scale = feature.param if feature.param > 0.0 else 1.0
        value = scale * float(np.exp(rng.normal(0.0, jitter)))
        features.append(replace(feature, param=max(1e-9, value)))
    return replace(world, features=tuple(features)).canonical()


class ParticleBelief:
    """SMC belief over a particle cloud, satisfying the contracts.Belief protocol.

    Initial particles come from `worlds` (weighted by `log_prior`). When
    `n_particles` is smaller than the family, particles are drawn from the prior
    with replacement; when it is at least the family size, every candidate is
    kept once so small families keep full support. On each `update` the Gaussian
    log-likelihood on masked channels is added; if the effective sample size
    (ESS = 1 / sum_i w_i^2) falls below `ess_threshold * support`, a systematic
    resampling step refreshes the cloud. With `jitter > 0`, each resampled
    particle's continuous feature parameters are diffused with log-normal noise
    (rejuvenation for uncountable families). `update` returns a new belief and
    never mutates the old one.
    """

    def __init__(
        self,
        worlds: Sequence[WorldSpec],
        predictor: Predictor,
        log_prior: np.ndarray | None = None,
        *,
        n_particles: int | None = None,
        seed: int = 0,
        jitter: float = 0.0,
        ess_threshold: float = 0.5,
        resample: bool = True,
    ) -> None:
        candidates = tuple(worlds)
        n_worlds = len(candidates)
        if n_worlds == 0:
            raise ValueError("ParticleBelief requires at least one candidate world")
        if n_particles is None:
            n_particles = min(n_worlds, 5000)
        if n_particles <= 0:
            raise ValueError("n_particles must be positive")
        if jitter < 0.0:
            raise ValueError("jitter must be nonnegative")
        if not 0.0 <= ess_threshold <= 1.0:
            raise ValueError("ess_threshold must be in [0, 1]")

        if log_prior is None:
            raw_log_prior = np.zeros(n_worlds, dtype=np.float64)
        else:
            raw_log_prior = np.asarray(log_prior, dtype=np.float64).copy()
            if raw_log_prior.shape != (n_worlds,):
                raise ValueError(f"log_prior shape {raw_log_prior.shape} != ({n_worlds},)")
        log_prior_norm = _normalize_log(raw_log_prior)

        if n_particles >= n_worlds:
            particles = list(candidates)
            log_weights = log_prior_norm
        else:
            rng = np.random.default_rng(int(seed))
            counts = rng.multinomial(n_particles, np.exp(log_prior_norm))
            keep = np.flatnonzero(counts > 0)
            particles = [candidates[i] for i in keep]
            weights = counts[keep] / float(n_particles)
            log_weights = np.log(weights)

        self._init_state(
            particles, predictor, log_weights,
            n_particles=n_particles, seed=seed, jitter=jitter,
            ess_threshold=ess_threshold, resample=resample, step=0,
        )

    def _init_state(
        self, worlds, predictor, log_weights, *, n_particles, seed,
        jitter, ess_threshold, resample, step,
    ) -> None:
        self.worlds = tuple(worlds)
        self.predictor = predictor
        self._log_weights = _normalize_log(log_weights)
        self.n_particles = int(n_particles)
        self.seed = int(seed)
        self.jitter = float(jitter)
        self.ess_threshold = float(ess_threshold)
        self._resample_enabled = bool(resample)
        self._step = int(step)

    @classmethod
    def _from_state(cls, worlds, predictor, log_weights, **kwargs) -> "ParticleBelief":
        obj = cls.__new__(cls)
        obj._init_state(worlds, predictor, log_weights, **kwargs)
        return obj

    def posterior(self) -> np.ndarray:
        shifted = self._log_weights - float(np.max(self._log_weights))
        weights = np.exp(shifted)
        return weights / float(np.sum(weights))

    def entropy(self) -> float:
        return _entropy_bits(self.posterior())

    @property
    def ess(self) -> float:
        weights = self.posterior()
        return float(1.0 / np.sum(weights * weights))

    def effective_sample_size(self) -> float:
        return self.ess

    def map_index(self) -> int:
        return int(np.argmax(self._log_weights))

    def update(self, probe: Probe, obs: Observation, sensor: SensorConfig) -> "ParticleBelief":
        n = len(self.worlds)
        raw = np.asarray(self.predictor(self.worlds, [probe]), dtype=np.float64)
        if raw.shape != (n, 1, 3):
            raise ValueError(f"predictor returned shape {raw.shape}, expected {(n, 1, 3)}")
        predicted = raw[:, 0, :]

        mask = sensor.mask()
        sigma = sensor.sigma()[mask]
        residuals = (predicted[:, mask] - obs.vector()[mask][None, :]) / sigma[None, :]
        log_likelihood = -0.5 * np.sum(residuals * residuals, axis=1)
        weights = np.exp(_normalize_log(self._log_weights + log_likelihood))
        ess = float(1.0 / np.sum(weights * weights))
        new_step = self._step + 1

        if self._resample_enabled and ess < self.ess_threshold * n:
            rng = np.random.default_rng((self.seed, new_step, 1))
            draws = self.n_particles
            positions = (float(rng.random()) + np.arange(draws)) / draws
            cumulative = np.cumsum(weights)
            indices = np.searchsorted(cumulative, positions, side="left")
            indices = np.minimum(indices, n - 1)
            if self.jitter > 0.0:
                drawn = [_jitter_world(self.worlds[int(i)], rng, self.jitter) for i in indices]
                counts: dict[WorldSpec, int] = {}
                order: list[WorldSpec] = []
                for world in drawn:
                    if world in counts:
                        counts[world] += 1
                    else:
                        counts[world] = 1
                        order.append(world)
                new_weights = np.log(np.array([counts[w] / draws for w in order], dtype=np.float64))
                return ParticleBelief._from_state(
                    order, self.predictor, new_weights,
                    n_particles=self.n_particles, seed=self.seed, jitter=self.jitter,
                    ess_threshold=self.ess_threshold, resample=self._resample_enabled,
                    step=new_step,
                )
            # Discrete resampling keeps the support/index order stable; zero-count
            # particles remain at zero weight so trace indices stay aligned with family.
            counts_arr = np.bincount(indices, minlength=n).astype(np.float64)
            new_weights = np.full(n, -np.inf, dtype=np.float64)
            positive = counts_arr > 0
            new_weights[positive] = np.log(counts_arr[positive] / draws)
            return ParticleBelief._from_state(
                self.worlds, self.predictor, new_weights,
                n_particles=self.n_particles, seed=self.seed, jitter=self.jitter,
                ess_threshold=self.ess_threshold, resample=self._resample_enabled,
                step=new_step,
            )

        return ParticleBelief._from_state(
            self.worlds, self.predictor, self._log_weights + log_likelihood,
            n_particles=self.n_particles, seed=self.seed, jitter=self.jitter,
            ess_threshold=self.ess_threshold, resample=self._resample_enabled,
            step=new_step,
        )
