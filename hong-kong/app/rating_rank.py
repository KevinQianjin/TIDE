"""Re-rank drain candidates using public commissioning curves.

Outside a fixed proposal set no machine classifier is evaluated. Restricted
to public geometry and the same masked set of observed channels. The local
posterior does not consume either of these scores.
"""

from functools import lru_cache
import numpy as np
from common import DATA
from adaptive_meter import graph
from hydraulic_rank import thresholds, static
from city_map import arrays


@lru_cache(maxsize=1)
def commissioning():
    d = arrays("drain")
    with np.load(DATA / "adaptive/drain-reference.npz") as h:
        base = h["samples"].transpose(1, 0, 2).astype("f4")
    base[:, :, 1] *= 1000.0
    section = np.stack([d["height"], d["cap"] * 1000.0], 1).astype("f4")
    return base, section


def top(score, k):
    # Deterministic top-k pool including tied low-information cases.
    return np.argpartition(score, -k)[-k:]


def neighbourhood(nodes, g, key, h):
    ptr, idx = g[key + "Ptr"], g[key + "Idx"]
    count = ptr[nodes + 1] - ptr[nodes]
    send = np.repeat(np.arange(len(nodes)), count)
    order = np.arange(len(send)) + np.repeat(ptr[nodes] - np.cumsum(count) + count, count)
    other = idx[order]
    dist = np.zeros((len(nodes), h.shape[1]), dtype="f4")
    np.maximum.at(dist, send, h[other])
    return dist


def proposals(obs, score):
    ids, lag, grade, diff, _ = obs
    g = graph("drain")
    n = len(score)
    base, size = commissioning()
    scale = thresholds("drain")
    q = np.zeros(n, bool)
    q[ids] = True
    # Index the commissioning reference at the actual observation epoch.
    mask = np.arange(3) >= lag[:, None]
    mean = np.einsum("ijh,ij->ih", diff, mask) / (3.0 - lag[:, None])
    peak = np.linalg.norm(mean, axis=1) * grade
    residual = np.zeros(n, "f4")
    residual[ids] = peak
    # Candidate generation has no callback to the scorer.
    nodes = np.unique(
        np.concatenate([top(score, 640), top(residual, 384), top(np.where(q, -np.inf, score), 256)])
    )
    first = diff[:, 0]
    latest = diff[:, -1]
    metadata = np.zeros((n, 13), "f4")
    metadata[ids] = np.column_stack(
        [grade, lag, peak, mean, first, latest, latest - first, mean * grade[:, None]]
    )
    summary = np.column_stack(
        [
            q,
            residual,
            np.maximum(0.0, score + 8.0),
            np.maximum(0.0, metadata[:, 3:5]),
            np.maximum(0.0, -metadata[:, 3:5]),
        ]
    ).astype("f4")
    # Neighbours provide evidence of both surcharging and starved outflow.
    # Missing neighbours contribute a count flag, never a zero-valued sample.
    m = metadata[nodes]
    avail = m[:, 0] > 0
    b = base[nodes]
    u = size[nodes]
    slots = np.maximum(0, 2 - m[:, 1].astype("i4"))
    end = b[np.arange(len(nodes)), slots]
    true_scale = m[:, 7:9] * scale[nodes]
    physical = true_scale / u
    transported = true_scale / (end + scale[nodes])
    obs_head = (end[:, 0] + true_scale[:, 0]) / u[:, 0]
    obs_flow = (end[:, 1] - true_scale[:, 1]) / u[:, 1]
    rows = [
        score[nodes],
        static("drain")[nodes],
        m,
        (b / u[:, None, :]).reshape(-1, 6),
        physical,
        transported,
        obs_head * avail,
        obs_flow * avail,
        (obs_head - obs_flow) * avail,
    ]
    for key in ("up", "down", "side"):
        v = neighbourhood(nodes, g, key, summary)
        rows.extend([v, score[nodes] - v[:, 2] + 8.0, m[:, 2] - v[:, 1]])
    for label in ("group", "zone"):
        z = g[label]
        h = np.bincount(z)
        count = np.bincount(z[ids], minlength=len(h))
        peaks = np.zeros(len(h), "f4")
        np.maximum.at(peaks, z[ids], peak)
        signal = np.bincount(z[ids], weights=peak > 4.0, minlength=len(h))
        rows.extend([v[z[nodes]] for v in (h, count, peaks, signal)])
    x = np.column_stack(rows).astype("f4")
    if not np.isfinite(x).all():
        raise ValueError("Invalid candidate input")
    return nodes, x


@lru_cache(maxsize=1)
def booster():
    with np.load(DATA / "physics/ratings.npz", allow_pickle=False) as raw:
        return dict(raw)


def predict(x, model):
    # Portable tree inference. All inputs finite, no categorical splits.
    q = np.asarray(x, dtype="f4")
    row = np.arange(len(x))
    leaves = model["left"] == model["right"]
    out = np.full(len(q), float(model["base"].item()))
    if q.shape[1] != model["width"].item():
        raise ValueError("Unexpected feature count")
    for root in model["roots"]:
        state = np.full(len(q), root, dtype="i4")
        for _ in range(9):
            terminal = leaves[state]
            if terminal.all():
                break
            split = q[row, model["feature"][state]] <= model["limit"][state]
            state = np.where(
                terminal, state, np.where(split, model["left"][state], model["right"][state])
            )
        else:
            raise ValueError("Over-deep estimator")
        out += model["value"][state]
    return out


def rerank(obs, base, weight):
    ix, x = proposals(obs, base)
    fitted = predict(x, booster())
    prior = base[ix].astype(float)
    score = weight * fitted + (1.0 - weight) * prior
    g = base.astype(float)
    g -= g.max() - score.min() + 1.0
    g[ix] = score
    return g
