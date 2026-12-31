"""Small masked message pass, portable NumPy runtime. Acquisition only."""
from functools import lru_cache
import numpy as np
from common import DATA
from seven_candidates import WIDTH, DIM, NEIGHBOURS

H, E = 48, 16
BRANCHES = ("integrated", "local", "peers", "ensemble")
ARGS = ("self", "peer", "key", "join", "local", "peer_out")


def layers():
    return dict(self=(WIDTH, H), peer=(DIM, E), key=(E, 1),
                join=(H + 2 * E, H), local=(H, 1), peer_out=(H, 1))


def validate(w):
    for name, (width, depth) in layers().items():
        if w[name+"W"].shape != (width, depth) or w[name+"B"].shape != (depth,):
            raise ValueError("Incompatible graph")
    if (w["mean"].shape != (WIDTH,) or w["inv"].shape != (WIDTH,) or
            w["cal"].shape != (len(BRANCHES), 2) or not 0 <= int(w["choice"]) < len(BRANCHES)):
        raise ValueError("Invalid acquisition calibration")
    for t in w.values():
        if not np.isfinite(t).all():
            raise ValueError("Invalid graph weights")
        t.flags.writeable = False
    return w


@lru_cache(2)
def weights(mode):
    if mode not in ("supply", "drain"):
        raise ValueError("Unknown mode")
    with np.load(DATA / "v7" / (mode + "-graph.npz"), allow_pickle=False) as src:
        return validate(dict(src))


def forward(x, edges, w):
    if x.shape != (len(x), WIDTH) or edges.shape != (len(x), NEIGHBOURS, DIM):
        raise ValueError("Unexpected graph features")

    def layer(name, data):
        return data @ w[name+"W"] + w[name+"B"]

    norm = np.clip((x - w["mean"]) * w["inv"], -7.0, 7.0)
    centre = np.tanh(layer("self", norm))
    msg = np.tanh(layer("peer", edges.astype("f4", copy=False)))
    valid = edges[:, :, -1:] > 0.5
    attention = np.where(valid, layer("key", msg), -10000.0)
    attention = np.exp(attention - attention.max(axis=1, keepdims=True)) * valid
    pooled = (msg * attention).sum(1) / np.maximum(attention.sum(1), 1e-6)
    mean = (msg * valid).sum(1) / np.maximum(valid.sum(1, dtype="f4"), 1.0)
    hidden = np.tanh(layer("join", np.column_stack([centre, pooled, mean])))
    local = layer("local", centre).ravel()
    joint = layer("peer_out", hidden).ravel()
    # Retain a separately calibrated physics-only control in every run.
    physics = np.maximum(-20.0, x[:, 6]) - np.log(-np.expm1(np.minimum(-1e-5, x[:, 6])))
    return np.column_stack([physics, local, joint, (local + 2.0 * joint) / 3.0])


def scores(mode, x, edges, branch=None):
    w = weights(mode)
    k = int(w["choice"]) if branch is None else BRANCHES.index(branch)
    y = forward(x, edges, w)[:, k].astype(float)
    a, b = w["cal"][k]
    prob = 1.0 / (1.0 + np.exp(-np.clip(a * y + b, -35.0, 35.0)))
    return np.round(prob, 9), BRANCHES[k]
