"""Infer rainfall from the public gauge geometry and the observer's readings.

The observer zeros 3-sample means below 3.3 mm/h. Pooling those zeros as
literal measurements biases light-rain forecasts. Invert the expected instrument
response and shrink only where adjacent readings support a smooth field.
"""

from functools import lru_cache
from math import erf, exp, sqrt, pi
import numpy as np
from protocol import RAIN_SIGMA


@lru_cache(maxsize=1)
def response():
    def cdf(z):
        return (1 + erf(z / sqrt(2))) * 0.5

    def upper(y):
        return y * cdf(y / RAIN_SIGMA) + RAIN_SIGMA * exp(-0.5 * (y / RAIN_SIGMA) ** 2) / sqrt(2 * pi)

    def reading(rate):
        value = upper(rate) - upper(rate - 220.0)
        if rate < 14:
            # Three independent readings rounded to tenths. For a censored mean,
            # the sum of integer readings is strictly below 3 x 33.
            C = np.array([cdf((0.1 * j + 0.05 - rate) / RAIN_SIGMA) for j in range(99)])
            P = np.diff(C, prepend=0.0)
            sums = np.convolve(np.convolve(P, P), P)[:99]
            value -= sums @ np.arange(99) / 30.0
        return value

    latent = np.r_[np.arange(0, 16, 0.025), np.arange(16, 204, 1.0), np.linspace(204, 220, 641)]
    means = np.array([reading(y) for y in latent])
    if not np.all(np.diff(means) > 0):
        raise ArithmeticError("Non-monotonic rain response")
    return means, latent


def neighbourhood(xy, values, pitch):
    # Scatter then gather with the same triangular weights. Subtract self
    # exactly so an isolated high reading cannot corroborate itself.
    uv = xy / pitch
    uv -= np.floor(uv.min(axis=0))
    ij = np.floor(uv).astype("i")
    x, y = (uv - ij).T
    width = int(ij[:, 0].max()) + 2
    key = (ij[:, 0] + ij[:, 1] * width)[:, None] + np.array([0, 1, width, width + 1], dtype="i")
    w = np.column_stack(((1 - x) * (1 - y), x * (1 - y), (1 - x) * y, x * y))
    own = (w * w).sum(1)

    def total(z):
        mass = np.bincount(key.ravel(), weights=(w * z[:, None]).ravel())
        return np.maximum(0.0, (w * mass[key]).sum(1) - own * z)

    n = total(np.ones_like(values))
    m = total(values) / np.maximum(n, 1e-10)
    v = np.maximum(0.0, total(values**2) / np.maximum(n, 1e-10) - m * m)
    return n, m, v


def estimate(xy, values):
    """Censored 3-sample field in mm/h. No weather source, mask, fault or seed."""
    x = np.asarray(xy, float)
    y = np.asarray(values, float)
    if (
        y.ndim != 1
        or not len(y)
        or x.shape != (len(y), 2)
        or not np.isfinite(x).all()
        or not np.isfinite(y).all()
        or np.any((y < 0.0) | (y > 220.0))
        or np.ptp(x, axis=0).max() > 150000.0
    ):
        raise ValueError("Expected public rain gauge positions and readings")
    # Estimate a broad background and a separate neighbourhood near each link.
    # The broad field stabilises sparse outskirts. A strong local excursion can
    # override that field without requiring a minimum footprint.
    n, m, v = neighbourhood(x, y, 75.0)
    b, u, t = neighbourhood(x, y, 400.0)
    means, latent = response()
    noise = RAIN_SIGMA**2 / 3.0

    def pool(n, m, v):
        intensity = np.interp(m, means, latent)
        expected = np.where(intensity < 5.0, 2.0 * noise, noise)
        weight = n / (n + 1.0)
        weight *= np.clip((3.5 * expected - v) / (2.0 * expected), 0.0, 1.0)
        weight *= np.clip((6.0 - np.abs(y - intensity)) / 2.0, 0.0, 1.0)
        return weight

    # In a uniform field prefer the larger sample. Else defer to the local one.
    wide = pool(b, u, t)
    near = (1.0 - wide) * pool(n, m, v)
    # Avoid introducing rain into zero stations on a sharp boundary.
    front = (y == 0.0) & ((t > 5.0 * noise) | (np.abs(u - m) > 2.0))
    wide[front] = 0.0
    near[front & ((v > 3.0 * noise) | (m < 0.3))] = 0.0
    mixed = y + wide * (u - y) + near * (m - y)
    recovered = np.interp(mixed, means, latent)
    # On a sharp front a zero is less likely to be an average of both sides.
    result = y + (wide + near) * (recovered - y)
    # Below the dry-weather threshold, insist on a neighbourhood or
    # an approximately five-standard-error single-station response.
    quiet = u * b / (b + 10.0) < np.interp(1.2, latent, means)
    weak = y < 5.2 * RAIN_SIGMA / sqrt(3.0)
    # Preserve modest rain when many nearby readings concur, even on an
    # otherwise dry grid. Sparse isolated signals below this gate remain uncertain.
    result[quiet & weak & (m * n / (n + 6.0) < 1.0)] = 0.0
    result[(y == 0.0) & (wide < 0.5) & (m < np.interp(1.2, latent, means))] = 0.0
    return result.clip(0.0, 220.0)
