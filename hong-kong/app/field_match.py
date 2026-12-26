"""Whiten lagged field readings and rank alternative unobserved sources.

A likelihood *proxy* for scheduling, kept out of the ExactBelief update.
Known calibration jitter and cross-epoch covariance are not extra data.
"""

from functools import lru_cache
import numpy as np
from hydraulic_rank import thresholds
from inverse_flow import Operator
from model_field import DRIVE, public_data


@lru_cache(1)
def innovations():
    """Map received columns to independent residuals and a fitted pulse.

    Delay=1 means [frame 0, frame 0, frame 1]. Delay=2 means [0,0,0].
    Only the last 3-delay received columns carry distinct information.
    """
    transforms = np.zeros((3, 3, 3))
    projection = np.zeros((3, 3))
    precision = np.zeros(3)
    for lag in range(3):
        n = 3 - lag
        t = np.arange(n, dtype=float)
        scale = 1.0 + 0.08 * t
        covariance = (0.42**2 + 0.21**2 * np.outer(t, t) + 0.77**2 * np.eye(n)) * np.outer(
            scale, scale
        )
        w = np.linalg.inv(np.linalg.cholesky(covariance))
        transforms[lag, :n, lag:] = w
        shape = w @ DRIVE[:n]
        precision[lag] = np.linalg.norm(shape)
        projection[lag, lag:] = shape @ w / precision[lag] ** 2
    return transforms, projection, precision


def intensity(obs):
    """Local outlier screen for expensive drainage templates only."""
    _, lag, grade, delta, _ = obs
    lag = lag.astype(int)
    transform, projection, precision = innovations()
    pulse = np.einsum("ij,ijh->ih", projection[lag], delta)
    total = np.einsum("ijk,ikh->ijh", transform[lag], delta)
    mean = np.linalg.norm(pulse, axis=1) * precision[lag]
    # An energy excess is useful for a delayed or non-monotonic pulse.
    power = np.sqrt(np.maximum(0.0, np.sum(total * total, axis=(1, 2)) - 3.0 * (2 - lag)))
    return grade * np.maximum(mean, power)


def metrics(n):
    return np.zeros((n, 6), dtype=float)


def water_match(obs, missing, scale, minimum):
    """Positive pursuit for simultaneous withdrawals with near-tie retention."""
    ids, lag, grade, data, env = obs
    lag = lag.astype(int)
    _, projection, precision = innovations()
    reading = np.einsum("ij,ijh->ih", projection[lag], data)
    averaged = np.broadcast_to(reading[:, None, :], data.shape)
    normal = (ids, np.zeros_like(lag), grade * precision[lag], averaged, env)
    op = Operator(normal, rel=0.032, floor=1.0)
    op.maximum = public_data("supply")["emitter"] * 500.0 / scale
    out = metrics(op.m)
    left = op.white.copy()
    used = ~missing
    atoms = []
    amplitude = np.zeros(16)
    aa, ab, bb = op.energy.T
    potential = np.sqrt(np.maximum(0, (aa + 2 * ab + bb) * 0.25)) * op.maximum
    for k in range(len(amplitude)):
        gain, amp, mix = op.score(left, False)
        gain[used] = 0.0
        site = int(np.argmax(gain))
        value = float(gain[site])
        if value < minimum**2:
            break
        # Comparable fits share a competition set. Never let a very
        # strong source inflate the priority of an unrelated pipe.
        loss = value - gain
        penalty = loss / (6.0 + 0.0015 * value)
        nearby = (gain >= minimum**2) & (penalty < 10.0)
        merit = np.sqrt(gain) / (1.0 + penalty)
        update = nearby & (merit > out[:, 0])
        out[update, 0] = merit[update]
        out[update, 1] = np.sqrt(gain[update])
        out[update, 2] = np.sqrt(value)
        out[update, 3] = amp[update] / np.maximum(op.maximum[update], 1.0e-10)
        out[update, 4] = potential[update]
        out[update, 5] = np.sum(penalty <= 1.0)
        used[site] = True
        col = op.columns([site], mix[site])[:, :, 0]
        atoms.append((site, col, np.sum(col * col) + 0.0125))
        amplitude[k] = amp[site]
        left -= col * amp[site]
        for _ in range(3):
            for j, (idx, x, norm) in enumerate(atoms):
                delta = (np.sum(left * x) - 0.0125 * amplitude[j]) / norm
                next_amp = np.clip(amplitude[j] + delta, 0.0, op.maximum[idx])
                left -= x * (next_amp - amplitude[j])
                amplitude[j] = next_amp
    return out


def drainage_projection(obs, indices):
    """Whiten an observed series and prospective outputs using the same transform."""
    ids, lag, quality, y, _ = obs
    lag = lag[indices].astype(int)
    w = innovations()[0][lag] * quality[indices, None, None]
    observed = np.einsum("ijk,ikh->ijh", w, y[indices]).ravel()
    inv = 1.0 / thresholds("drain")[ids[indices]]
    slots = np.maximum(0, np.arange(3)[None, :] - lag[:, None])

    def projected(series):
        x = series[np.arange(len(indices))[:, None], slots]
        x = np.einsum("ijt,ithk->ijhk", w, x) * inv[:, None, :, None]
        return x.reshape((-1, x.shape[-1]))

    return observed, projected
