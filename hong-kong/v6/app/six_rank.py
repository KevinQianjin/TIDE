"""Portable inference for visit priorities, trained offline in tools/train_six.

The acquisition probability is never a leak/blockage posterior. Its sole
purpose is to decide which independent local reading is worth buying next.
"""

from functools import lru_cache
import numpy as np
from common import DATA

PHYSICS = (0, 1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 21, 22, 23, 24, 25)
GRAPH = (6, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25)
HEADS = ("physics", "graph", "temporal", "mixture")
RANKERS = HEADS + ("frozen", "hybrid", "response")
NORM = 1.0 / np.sqrt(8.0)
HIDDEN = 24
TOKEN = 16
LATENT = 8


def layers():
    return {
        "physical": (len(PHYSICS), HIDDEN),
        "graph": (len(GRAPH), HIDDEN),
        "context": (28, HIDDEN),
        "embed": (12, TOKEN),
        "query": (TOKEN, LATENT),
        "key": (TOKEN, LATENT),
        "value": (TOKEN, TOKEN),
        "edge": (TOKEN, LATENT),
        "root": (HIDDEN, LATENT),
        "time": (HIDDEN + 2 * TOKEN, HIDDEN),
        "p": (HIDDEN, 1),
        "g": (HIDDEN, 1),
        "t": (HIDDEN, 1),
        "gate": (HIDDEN, 3),
        "blend": (3 * HIDDEN, HIDDEN),
        "adjust": (HIDDEN, 1),
    }


def softmax(z):
    a = np.exp(z - z.max(axis=-1, keepdims=True))
    return a / a.sum(axis=-1, keepdims=True)


@lru_cache(2)
def weights(mode):
    if mode not in ("supply", "drain"):
        raise ValueError("Unknown graph")
    with np.load(DATA / "autonomy" / (mode + "-attention.npz"), allow_pickle=False) as f:
        w = dict(f)
    for k, (d, m) in layers().items():
        if w[k + "W"].shape != (d, m) or w[k + "B"].shape != (m,):
            raise ValueError("Invalid attention weights")
    if (
        w["mean"].shape != (28,)
        or w["inv"].shape != (28,)
        or w["calibration"].shape != (len(RANKERS), 2)
        or not 0 <= int(w["choice"]) < len(RANKERS)
        or not 0 < float(w["cut"]) < 1
    ):
        raise ValueError("Invalid calibration")
    for v in w.values():
        if not np.isfinite(v).all():
            raise ValueError("Invalid ranking weights")
        v.flags.writeable = False
    return w


def forward(x, nodes, w):
    """Three-time self attention followed by neighbour-to-candidate attention."""
    if x.shape != (len(x), 28) or nodes.shape != (len(x), 4, 3, 12):
        raise ValueError("Unexpected evidence shape")

    def layer(name, value):
        return value @ w[name + "W"] + w[name + "B"]

    features = np.clip((x - w["mean"]) * w["inv"], -8.0, 8.0)
    p = np.tanh(layer("physical", features[:, PHYSICS]))
    g = np.tanh(layer("graph", features[:, GRAPH]))
    c = np.tanh(layer("context", features))
    # Buffered copies never participate in the keys, values or aggregation.
    ok = nodes[..., 11] > 0.5
    token = np.tanh(layer("embed", nodes))
    nq, nk = layer("query", token), layer("key", token)
    energy = (nq @ np.swapaxes(nk, -1, -2)) * float(NORM)
    attn = softmax(np.where(ok[:, :, None, :], energy, -10000.0))
    value = np.tanh(token + attn @ layer("value", token))
    edge = (value * ok[..., None]).sum(2) / np.maximum(1.0, ok.sum(2, keepdims=True).astype("f4"))
    valid = ok.any(2)
    logits = np.sum(layer("edge", edge) * layer("root", c)[:, None, :], axis=-1) * float(NORM)
    vote = softmax(np.where(valid, logits, -10000.0))
    near = (edge * vote[:, :, None]).sum(1)
    centre = edge.sum(1) / np.maximum(1.0, valid.sum(1, keepdims=True).astype("f4"))
    t = np.tanh(layer("time", np.concatenate([c, near, centre], axis=1)))
    ungated = np.column_stack([layer("p", p), layer("g", g), layer("t", t)])
    gates = softmax(layer("gate", c))
    hidden = np.tanh(layer("blend", np.concatenate([p, g, t], axis=1)))
    mixed = np.sum(gates * ungated, axis=1) + layer("adjust", hidden).ravel()
    scores = np.column_stack([ungated, mixed, x[:, 27], x[:, 26], x[:, 0]])
    if not np.isfinite(scores).all():
        raise ValueError("Unstable proposal")
    return scores, gates


def priorities(mode, features, nodes, branch=None):
    w = weights(mode)
    logits, gates = forward(features, nodes, w)
    j = int(w["choice"]) if branch is None else RANKERS.index(branch)
    a, b = w["calibration"][j]
    scaled = np.clip(logits[:, j].astype(float) * a + b, -30.0, 30.0)
    prob = np.round(1.0 / (1.0 + np.exp(-scaled)), 6)
    return prob, gates, RANKERS[j], float(w["cut"])
