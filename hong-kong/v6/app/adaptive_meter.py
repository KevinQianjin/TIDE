"""Public layout and likelihood envelopes for the adaptive prototype.

All station counts refer to 3-channel responses. No selected branch can be
identified by a returned tag. A third pulse costs exactly as much as either
of the original challenges and is an explicitly different hardware protocol.
"""

from functools import lru_cache
import numpy as np
from common import DATA
from city_meter import design
from city_map import mode_name
from protocol import PAIRED_SIGMA, TIMES, height

CLOSED = 0.04
OPEN = 0.98
PAIR_UNIT = 0.001 / 0.999 / 100
REMAINDER = (1 + 100 * PAIR_UNIT) ** 2 - 1 - 2 * PAIR_UNIT
SKIP_LIMIT = 0.0004
SCREEN_Z = 4.75
CERT_Z = 4.8


@lru_cache(maxsize=2)
def graph(mode):
    with np.load(DATA / "adaptive" / (mode_name(mode) + "-graph.npz"), allow_pickle=False) as z:
        result = dict(z)
    for a in result.values():
        a.flags.writeable = False
    return result


@lru_cache(maxsize=2)
def norms(mode):
    pairs, c, _, _ = design(mode)
    x = c[:, :, 0]
    h = height(x, 1.0) / PAIRED_SIGMA
    channel = h.sum(1)
    channel /= np.linalg.norm(channel, axis=1, keepdims=True)
    projected = (channel[:, None, :] * h).sum(2)
    projected[pairs < 0] = np.inf
    single = np.linalg.norm(h, axis=2)
    single[pairs < 0] = np.inf
    double = np.linalg.norm(height(2 * x, 1.0) / PAIRED_SIGMA, axis=2)
    double[pairs < 0] = np.inf
    mixed = np.linalg.norm(height(x.sum(1), 1.0) / PAIRED_SIGMA, axis=1)
    mixed[pairs[:, 1] < 0] = np.inf
    return (
        channel,
        projected.min(1) - SCREEN_Z - 0.05 * channel.sum(1) / PAIRED_SIGMA,
        single.min(1),
        np.minimum(double.min(1), mixed),
    )


def challenge(scale, pair, dominant):
    duty = np.array([OPEN, OPEN])
    if dominant != 2:
        duty[dominant] = CLOSED
    return 0.0025 * (scale[np.asarray(pair)] * duty)[:, None] * TIMES


@lru_cache(maxsize=2)
def reverse_filter(mode):
    pairs, c, _, _ = design(mode)
    h = height(c.reshape(len(c), 2, -1), 1.0)
    unit = h.sum(1)
    unit /= np.linalg.norm(unit, axis=1)[:, None]
    minimum = np.einsum("ijk,ik->ij", h, unit)
    minimum[pairs < 0] = np.inf
    return unit, minimum.min(1) - SCREEN_Z * PAIRED_SIGMA - 0.05 * unit.sum(1)


def revisit(mode, ix, values):
    # A fixed projection on both observations. Interpret as a marginal
    # (unconditional) miss bound, never as a conditional p-value after selection.
    unit, threshold = reverse_filter(mode)
    return np.einsum("ij,ij->i", unit[ix], values.reshape(len(ix), 6)) >= threshold[ix]


def rough_scan(mode, raw):
    """Preserve all high positive signals, and explicitly protect 1% anomalies.
    If y is the scaled reading, r=||max(y,0)||. Any nonnegative prediction h
    with ||h||>=s satisfies y.h-||h||²/2 <= (r²-max(0,s-r)²)/2.
    This bounds the posterior under the declared independent Gaussian model.
    The projection guard is independent of the prior. Rounding is adverse.
    """
    pair = design(mode)[0]
    channel, floor, a, b = norms(mode)
    y = raw / PAIRED_SIGMA
    r = np.linalg.norm(y.clip(0), axis=1)
    project = np.einsum("ij,ij->i", channel, y)
    chosen = (r >= 2.03) | (project >= floor)

    def odds(s):
        return np.exp(np.minimum(70, 0.5 * (r * r - np.maximum(0, s - r) ** 2)))

    alt = 2 * PAIR_UNIT * odds(a) + REMAINDER * odds(b)
    prob = alt / (1 + alt)
    layout = graph(mode)
    blocks = layout["group"]
    zone = layout["zone"]
    # Propagate strong responses to their incident *hydraulic* groups.
    # Even the less suspicious member of an elevated group is remeasured.
    high = np.flatnonzero(r > 5.4)
    tags = pair[high].ravel()
    tags = tags[tags >= 0]
    hot_groups = np.unique(blocks[tags])
    hot_zones = np.unique(zone[tags])
    group_extra = 0
    if len(tags):
        flagged = np.zeros(int(blocks.max()) + 1, bool)
        flagged[hot_groups] = True
        neighbours = np.r_[flagged[blocks], False][pair].any(1)
        add = neighbours & ~chosen & (project > 0.95)
        group_extra = int(add.sum())
        chosen |= add
    # Systematic control sample. Rotate using an observation hash, not
    # case IDs, geography, the number of faults, or a hidden simulation seed.
    offset = int(np.rint(raw[:64].sum() * 10)) % 173
    check = np.arange(offset, len(chosen), 173)
    control = int((~chosen[check]).sum())
    chosen[check] = True
    fallback = bool(prob[~chosen].sum() > SKIP_LIMIT)
    if fallback:
        chosen[:] = True
    record = dict(
        zones=int(zone.max()) + 1,
        groups=int(blocks.max()) + 1,
        activeZones=len(hot_zones),
        activeGroups=len(hot_groups),
        neighbours=group_extra,
        controls=control,
        skippedRisk=float(prob[~chosen].sum()),
        fallback=fallback,
    )
    return np.flatnonzero(chosen), prob, (y * y).sum(1), r, record
