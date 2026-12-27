"""Rank *hypotheses* using de-buffered, paid observations. No decisions here."""

from functools import lru_cache
import numpy as np
from field_match import innovations
from model_field import public_data
from inverse_flow import Operator
from hydraulic_rank import thresholds
from six_field import HEAD, clean, excite, wet, witness


@lru_cache(1)
def supply_projection():
    # Generalised least squares for the commanded order of heads.
    transforms = innovations()[0]
    projection = np.zeros((3, 3))
    strength = np.zeros(3)
    for lag in range(3):
        n = 3 - lag
        w = transforms[lag, :n, lag:]
        shape = w @ HEAD[:n]
        strength[lag] = np.linalg.norm(shape)
        projection[lag, lag:] = shape @ w / strength[lag] ** 2
    return projection, strength


def water_match(obs, missing, scale, minimum=3.05):
    """Positive pursuit for simultaneous withdrawals with near-tie retention."""
    ids, lag, grade, data, env = obs
    lag = lag.astype(int)
    projection, precision = supply_projection()
    reading = np.einsum("ij,ijh->ih", projection[lag], data)
    averaged = np.broadcast_to(reading[:, None, :], data.shape)
    normal = (ids, np.zeros_like(lag), grade * precision[lag], averaged, env)
    op = Operator(normal, rel=0.032, floor=1.0)
    op.maximum = public_data("supply")["emitter"] * 500.0 / scale
    out = np.zeros((op.m, 6), float)
    left = op.white.copy()
    used = ~missing
    atoms = []
    amplitude = np.zeros(24)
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


def subtract(mode, obs, confirmed, scale, reference):
    ids, lag, grade, delta, rain = obs
    if confirmed:
        sites = np.asarray(sorted(confirmed), dtype="i4")
        levels = np.asarray([confirmed[i] for i in sites])
        known = excite(mode, sites, levels, ids, reference=reference)
        slots = np.maximum(0, np.arange(3)[None, :] - lag.astype(int)[:, None])
        expected = known[np.arange(len(ids))[:, None], slots] / thresholds(mode)[ids, None, :]
        sigma = np.sqrt(scale**2 + (0.035 * expected) ** 2)
        delta = ((delta - expected) / sigma).astype("f4")
    else:
        delta = (delta / scale).astype("f4")
    return ids, lag, grade, delta, rain


def drain_match(obs, missing, scale, h):
    """Project a single restricted edge through all its responding witnesses.

    Under the public linearised test the signal of a single restriction
    f is proportional to f/(1-f*leverage). This gives a bounded, analytic
    fit including the change of conductance, without a severity grid.
    Simultaneous effects are re-evaluated after direct confirmations.
    """
    ptr, src, transfer, lever = witness()
    ids, lag, grade, delta, _ = obs
    p = wet()
    dh = h[p["a"]] - h[p["b"]] + p["datum"]
    count = ptr[ids + 1] - ptr[ids]
    idx = np.repeat(ptr[ids] - np.cumsum(count) + count, count) + np.arange(count.sum())
    keep = missing[src[idx]]
    r = np.repeat(np.arange(len(ids)), count)[keep]
    idx = idx[keep]
    sites = src[idx]
    n = len(missing)
    if not len(sites):
        return np.zeros((n, 6)), None
    transform = innovations()[0][lag.astype(int)] * grade[:, None, None]
    signal = np.einsum("ijk,ikh->ijh", transform, delta)
    # Template = H(site, epoch) times station-specific dipole response.
    slots = np.maximum(0, np.arange(3)[None, :] - lag[r].astype(int)[:, None])
    dx = dh[sites[:, None], slots]
    pulse = np.einsum("ijk,ik->ij", transform[r], dx)
    weights = transfer[idx] / scale
    each = np.sum(pulse**2, 1) * np.sum(weights**2, 1)
    corr = np.einsum("ijh,ij,ih->i", signal[r], pulse, weights)

    def summed(values):
        return np.bincount(sites, weights=values, minlength=n)

    energy = summed(each)
    total = summed(corr)
    ref = energy + 0.01
    amp = np.clip(total / ref, 0.0, 1.0 / (1.0 - lever))
    f = amp / (1.0 + amp * lever)
    gain = np.sqrt(np.maximum(0.0, amp * (2.0 * total - amp * ref)))
    z = total / np.sqrt(ref)
    residual = np.maximum(
        0.0, np.sum(signal**2, axis=(1, 2))[r] - 2.0 * amp[sites] * corr + amp[sites] ** 2 * each
    )
    variance = summed(each * residual / (2.0 * (3.0 - lag[r]))) / ref
    effective = energy**2 / np.maximum(1.0e-12, summed(each**2))
    fit = np.column_stack([gain, z, np.sqrt(energy) / (1.0 - lever), f, np.sqrt(variance), effective])
    return fit, (sites, r, each, dx, weights, lever)


def reference(mode, obs):
    return clean(obs[0]) if mode == "drain" else None
