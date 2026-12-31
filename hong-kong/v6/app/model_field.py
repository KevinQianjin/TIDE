"""Public response operators for the additional controlled hydraulic sweep.

No challenge state is stored here. The judge uses the operators with its
private condition. The observer can independently predict the contribution
of a *hypothesised* repair using the same commissioning data. Neither curve
is a field calibration or a replacement for the 30-minute solvers.
"""

from functools import lru_cache
import struct
import numpy as np

from city_map import arrays, mode_name
from graph_ops import factor, solve
from hydraulic_rank import thresholds, decode
from rating_rank import commissioning

FIELD = -6
MAX_FIELD = 16384
EPOCHS = (6, 18, 36)
DRIVE = np.array([0.86, 1.0, 1.14])
MAGIC = 0x35444954
VERSION = "hydraulic-routing-v1"


@lru_cache(2)
def public_data(mode):
    d = arrays(mode_name(mode))
    a, b = d["a"], d["b"]
    result = dict(a=a.astype("i4"), b=b.astype("i4"), noise=thresholds(mode).astype("f8"))
    if mode == "supply":
        f = factor()
        result.update(
            emitter=d["emitter"].astype("f8"),
            conduct=f["conduct"],
            perm=f["perm"],
            ptr=f["ptr"],
            idx=f["idx"],
            value=f["value"],
            diagonal=f["diagonal"],
        )
    else:
        # Linearised head storage at a controlled commissioning pulse.
        # A restriction reduces the transmitted flow, raising upstream head
        # and reducing downstream head. Flow leaving an end enters its peer.
        # The source is not based on the judge's weather setting.
        base = commissioning()[0][:, :, 1].astype("f8") * 0.001
        q = np.minimum(np.maximum(0.0, base), d["cap"][:, None])
        conduct = np.minimum(d["cap"] * 0.65, q.max(1) * 1.25) / np.maximum(d["height"] * 0.45, 0.08)
        n = len(d["node"])

        def lump(y):
            return np.bincount(a, y, minlength=n) + np.bincount(b, y, minlength=n)

        area = lump(0.50 * d["gross"] / np.maximum(d["height"], 0.08))
        # One explicit step (10 seconds). Enforce a non-negative self
        # coefficient even at the most densely incident node. Fixed sinks
        # exchange with the boundary. This small-signal test is independent
        # of inundation and does not claim calibrated absolute depths.
        step = np.where(
            d["sink"],
            0.0,
            10 / np.maximum.reduce((area, np.full(n, 0.32), 10 * lump(conduct) / 0.82)),
        )
        result.update(discharge=q, conduct=conduct, step=step)
    for x in result.values():
        if not np.isfinite(x).all():
            raise ValueError("Uninitialised hydraulic coefficient")
    return result


def binary(mode):
    """Small array directory, followed by aligned little-endian typed arrays."""
    parts = [
        struct.pack(
            "<IIII", MAGIC, int(mode == "drain"), len(arrays(mode)["a"]), len(public_data(mode))
        )
    ]
    for name, x in public_data(mode).items():
        code = 4 if x.dtype.kind in "iu" else 8
        parts.append(struct.pack("<16sII", name.encode("ascii"), code, x.size))
        parts.append(np.ascontiguousarray(x, dtype="<i4" if code == 4 else "<f8").tobytes())
        if x.size * code % 8:
            parts.append(bytes(4))
    return b"".join(parts)


def response(mode, sites, levels, rows):
    """Differential pressure/depth and flow, in metres and L/s."""
    sites = np.asarray(sites, dtype="i4")
    levels = np.asarray(levels, dtype="f8")
    rows = np.asarray(rows, dtype="i4")
    par = public_data(mode)
    a, b = par["a"], par["b"]
    u, v = a[rows], b[rows]
    g = par["conduct"]
    out = np.zeros((len(rows), 3, 2), dtype="f8")
    if not len(sites):
        return out
    if mode == "supply":
        # Midpoint withdrawal at a nominal 25 m head. The public LDL
        # factor includes the reservoir boundary conductances.
        rhs = np.zeros(len(par["perm"]))
        half = np.zeros(len(a))
        half[sites] = levels * par["emitter"][sites] * 2.5
        np.add.at(rhs, a[sites], half[sites])
        np.add.at(rhs, b[sites], half[sites])
        z = solve(rhs)
        out[:, :, 0] = (0.5 * (z[u] + z[v]))[:, None] * DRIVE
        out[:, :, 1] = (g[rows] * (z[v] - z[u]) + half[rows])[:, None] * DRIVE
    else:
        frac = levels / 100.0
        head = np.zeros_like(par["step"])
        conduct = g.copy()
        conduct[sites] *= 1.0 - frac
        x = par["discharge"][sites] * frac[:, None]
        step = 0
        for slot, end in enumerate(EPOCHS):
            while step < end:
                loss = conduct * (head[b] - head[a])
                loss[sites] += x[:, slot]
                mass = np.bincount(a, loss, minlength=len(head)) - np.bincount(
                    b, loss, minlength=len(head)
                )
                head += par["step"] * mass
                step += 1
            out[:, slot, 0] = 0.5 * (head[u] + head[v])
            out[:, slot, 1] = 1000 * loss[rows]
    return out


def check_targets(mode, targets, live=None):
    if (
        type(targets) is not list
        or not 0 < len(targets) <= MAX_FIELD
        or any(type(v) is not int for v in targets)
    ):
        raise ValueError("Unexpected hydraulic request")
    if (
        targets[0] < 0
        or targets[-1] >= len(arrays(mode)["a"])
        or any(b <= a for a, b in zip(targets, targets[1:]))
    ):
        raise ValueError("Unexpected hydraulic station")
    ids = np.asarray(targets, dtype=np.int32)
    if live is not None and not np.all(live[ids]):
        raise ValueError("Unavailable hydraulic channel")
    return ids


def unpack_field(mode, targets, packet):
    ids = check_targets(mode, targets)
    data = decode(packet, mode)
    if not np.array_equal(ids, data[0]):
        raise ValueError("Hydraulic station mismatch")
    # A delayed instrument may reuse an earlier frame. Reject an alleged
    # repeat reporting different first-epoch readings.
    lag = data[1]
    if np.any(data[3][lag >= 1, 0] != data[3][lag >= 1, 1]) or np.any(
        data[3][lag == 2, 0] != data[3][lag == 2, 2]
    ):
        raise ValueError("Inconsistent buffered measurement")
    return data
