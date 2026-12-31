"""Acquisition scores for context-specific experts, separate from belief.

Per method, learn a residual relative to the graph/physics ensemble. A new
order is cheap to compute after a negative, repeat or positive measurement.
The score has no role in accepting an incident or certifying a negative.
"""

from functools import lru_cache
import numpy as np
from common import DATA
from selection import NAMES


def basis(attributes, context, fused):
    """Quantities computed *before* a paid measurement. No identifiers."""
    x = np.asarray(attributes, dtype="f8")
    c = np.asarray(context, dtype="f8")
    f = np.asarray(fused, dtype="f8")
    if (
        x.shape != (len(f), 20)
        or c.shape != (len(f), 6)
        or not np.isfinite(x).all()
        or not np.isfinite(c).all()
        or not np.isfinite(f).all()
    ):
        raise ValueError("Invalid policy design")
    code = c[:, 0].astype(int)
    if (code < 0).any() or (code >= len(NAMES)).any() or np.any(code != c[:, 0]):
        raise ValueError("Unknown regional expert")
    # Base score, matched amplitude and graph output have different units.
    physical = np.clip(x[:, 0] - 2.0, -1.5, 2.5)
    graph = np.clip(x[:, 6] / 3.0, -1.8, 1.8)
    logit = np.clip(f / 4.0, -2.0, 2.0)
    common = np.column_stack(
        [
            np.ones(len(c)),
            logit,
            physical,
            graph,
            np.minimum(graph, physical),
            np.clip(x[:, 7], -2, 2),
            np.clip(x[:, 8], 0, 2),
            np.clip(x[:, 9] - 1.0, -1.0, 1.5),
            x[:, 10] - 0.5,
            x[:, 11] - 0.5,
            (x[:, 12] - 1.5) * 2.0,
            x[:, 13] - 0.5,
            np.log(np.maximum(0.01, 1.0 - c[:, 1])) + 0.75,
            c[:, 2] - 1.5,
            np.clip(c[:, 3] - 2.0, -2.0, 2.0),
            np.clip((c[:, 4] - 0.38) * 5.0, -2.0, 2.0),
            np.clip((c[:, 5] - 0.79) * 8.0, -2.0, 2.0),
        ]
    )
    # Local slopes allow an expert to adapt to different noise, reach and
    # support. All coefficients shrink to a shared policy for rare groups.
    local = np.column_stack(
        [
            np.ones(len(c)),
            logit,
            physical,
            graph,
            x[:, 10] - 0.5,
            x[:, 11] - 0.5,
            x[:, 12] - 1.5,
            np.clip(x[:, 7], -1.5, 1.5),
        ]
    )
    groups = np.eye(len(NAMES))[code]
    return np.column_stack([common, (groups[:, :, None] * local[:, None, :]).reshape(len(c), -1)])


@lru_cache(2)
def parameters(mode):
    if mode not in ("supply", "drain"):
        raise ValueError("Unknown operator")
    with np.load(DATA / ("adaptive/" + mode + "-policy.npz"), allow_pickle=False) as z:
        b = z["weights"]
        cuts = z["cuts"]
        if cuts.shape != (4,) or not np.isfinite(cuts).all():
            raise ValueError("Invalid dispatch policy")
        cuts.flags.writeable = False
        if b.shape != (17 + 8 * len(NAMES),) or not np.isfinite(b).all():
            raise ValueError("Invalid policy parameters")
        b.flags.writeable = False
        return b, cuts


def rank(mode, features, context, fused, weights=None):
    v = parameters(mode)[0] if weights is None else weights
    score = np.asarray(fused, dtype=float)
    return score + np.clip(basis(features, context, score) @ v, -5.0, 5.0)


ARMS = ("adaptive", "graph", "hybrid", "auto")


def acquisition(arm, hydraulic, graph, fused, adjusted):
    """Same rank units and tie rules at calibration and deployment."""
    if arm == "adaptive":
        s = hydraulic
    elif arm == "graph":
        s = graph + 0.005 * hydraulic
    elif arm == "hybrid":
        s = fused
    elif arm == "auto":
        s = adjusted
    else:
        raise ValueError("Unknown ranking")
    return np.round(np.asarray(s, dtype=float), 5)


def context(route, sites):
    return np.column_stack(
        (
            route.methods[route.group[sites]],
            np.full(len(sites), route.replies / route.k),
            np.full(len(sites), route.noise),
            np.full(len(sites), route.drift or 0.0),
            np.full(len(sites), route.delay or 0.0),
            np.full(len(sites), route.quality or 0.0),
        )
    ).astype("f4")
