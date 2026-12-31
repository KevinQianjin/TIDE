"""Public controlled excitation and response operators for HK v6.

No device state, secret settings or labels. Timing, actuation and storage are
part of a synthetic commissioning rig. They are not observed street floods.
"""

from functools import lru_cache
import struct
import numpy as np

from common import DATA
from city_map import arrays
from graph_ops import solve
from model_field import public_data, response, DRIVE, MAGIC, MAX_FIELD

ACTIVE = -7
VERSION = "active-response-1"
# Same three supply set points and quadratic drive budget, reordered so
# delayed stations can still return the highest-pressure pulse.
HEAD = DRIVE[[2, 0, 1]]


@lru_cache(1)
def wet():
    with np.load(DATA / "autonomy/drain-test.npz", allow_pickle=False) as data:
        p = dict(data)
    base = public_data("drain")
    p.update({k: base[k] for k in ("a", "b", "noise")})
    p["component"] = arrays("drain")["component"].astype("i4")
    p["datum"] = public_data("drain")["discharge"] / p["conduct"][:, None]
    for value in p.values():
        value.flags.writeable = False
    return p


def calibration(mode):
    """A public little-endian table. Private observations never enter it."""
    if mode == "supply":
        table = dict(public_data(mode), drive=HEAD)
    elif mode == "drain":
        table = {k: v for k, v in wet().items() if k not in ("order", "reserve")}
    else:
        raise ValueError("Unknown network")
    parts = [struct.pack("<IIII", MAGIC, int(mode == "drain"), len(table["a"]), len(table))]
    for key, value in table.items():
        size = 4 if value.dtype.kind in "iu" else 8
        parts.append(struct.pack("<16sII", key.encode("ascii"), size, value.size))
        parts.append(np.ascontiguousarray(value, dtype="<i4" if size == 4 else "<f8").tobytes())
        if value.size * size % 8:
            parts.append(bytes(4))
    return b"".join(parts)


def polarities(rows, p):
    """Use opposite signs across unselected links, then across sensor clusters.

    Input is the selected panel alone. Each co-located actuator has the same
    public pressure limit, independent of the field being investigated. A
    signed spanning forest keeps the result deterministic even on loops.
    """
    a, b = p["a"], p["b"]
    n = len(p["drive"])
    parent = list(range(n))
    bit = [1] * n
    size = [1] * n

    def find(i):
        sign = 1
        while parent[i] != i:
            sign *= bit[i]
            i = parent[i]
        return i, sign

    def join(k, t):
        i, u = find(int(a[k]))
        j, v = find(int(b[k]))
        if i == j:
            return
        if size[i] < size[j]:
            i, j = j, i
        parent[j] = i
        size[i] += size[j]
        bit[j] = u * v * t

    live = np.zeros(n, bool)
    live[a[rows]] = live[b[rows]] = True
    near = live[a] & live[b]
    near[rows] = False
    for i in np.flatnonzero(near).tolist():
        join(i, -1)
    for i in rows.tolist():
        join(i, 1)
    endpoints = np.flatnonzero(live)

    def sign(i):
        leader, colour = find(i)
        return colour * (1 - 2 * (((leader * 48271 + 13291) % 104729) & 1))

    return endpoints, np.fromiter((sign(i) for i in endpoints.tolist()), float, count=len(endpoints))


def clean(rows):
    """Bounded polarity reversal within the original time and drive envelope.

    Each epoch includes 60 s stimulation and 60 s return to the datum.
    Passive links have no independent actuators. The wet reference flow
    is the original public commissioning hydrograph, independent of rain.
    """
    p = wet()
    endpoints, sign = polarities(np.asarray(rows, dtype="i4"), p)
    rhs = np.zeros((len(p["drive"]), 3))
    x = p["drive"][endpoints] * sign
    rhs[endpoints] = np.column_stack((x, -x, x))
    # The nominal head ceiling is evaluated on the public, healthy
    # operator before any restriction is applied. Scale all commands within
    # one connected component together. No control observes the actual loss.
    head = solve(rhs, p)
    group = p["component"]
    limit = np.ones(int(group.max()) + 1)
    np.maximum.at(limit, group, np.abs(head[:, 0]) / 1.2)
    return head / limit[group, None]


def gradient(h, sites, p):
    return h[p["a"][sites]] - h[p["b"][sites]] + p["datum"][sites]


def restrictions(h, sites, levels, rows):
    """Solve the simultaneous conductance change, including interactions.

    For incidence B and public A = storage + B' G B the restricted
    matrix is A - B_S' G_S F B_S. The low-rank solve below is exact
    at the requested sensor nodes, including a sensed restriction's own
    discharge change. No sensing at an unselected or unavailable station.
    """
    p = wet()
    a, b, g = p["a"], p["b"], p["conduct"]
    sites = np.asarray(sites, dtype="i4")
    rows = np.asarray(rows, dtype="i4")
    f = np.asarray(levels, dtype=float) / 100.0
    m = len(sites)
    if m > 96 or len(set(sites.tolist())) != m or f.shape != (m,) or not np.all((f > 0) & (f <= 1)):
        raise ValueError("Invalid restriction hypothesis")
    if m == 0:
        return np.zeros((len(rows), 3, 2))
    cols = np.arange(m)
    rhs = np.zeros((len(h), m))
    left, right = a[sites], b[sites]
    rhs[left, cols] += g[sites]
    rhs[right, cols] -= g[sites]
    dipoles = solve(rhs, p)
    drop = gradient(h, sites, p)
    interaction = dipoles[left] - dipoles[right]
    amp = np.linalg.solve(np.eye(m) - f[:, None] * interaction, f[:, None] * drop)
    u, v = a[rows], b[rows]
    du = dipoles[u] @ amp
    dv = dipoles[v] @ amp
    flow = du - dv
    _, k, j = np.intersect1d(rows, sites, assume_unique=True, return_indices=True)
    flow[k] -= amp[j]
    return np.stack([0.5 * (du + dv), 1000.0 * g[rows, None] * flow], axis=2)


def excite(mode, sites, levels, rows, *, reference=None):
    if mode == "supply":
        return response(mode, sites, levels, rows) * (HEAD / DRIVE)[None, :, None]
    if mode != "drain":
        raise ValueError("Unknown network")
    ids = np.asarray(rows, dtype="i4")
    if not len(sites):
        return np.zeros((len(ids), 3, 2))
    return restrictions(clean(ids) if reference is None else reference, sites, levels, ids)


@lru_cache(1)
def witness():
    with np.load(DATA / "autonomy/drain-witness.npz", allow_pickle=False) as d:
        ptr, idx, data, lever = d["ptr"], d["idx"], d["data"], d["lever"]
    n = len(wet()["a"])
    if (
        ptr.shape != (n + 1,)
        or ptr[0] != 0
        or ptr[-1] != len(idx)
        or np.any(np.diff(ptr) < 0)
        or data.shape != (len(idx), 2)
        or idx.max() >= n
        or idx.min() < 0
        or not np.isfinite(data).all()
        or not np.all((lever >= -1e-8) & (lever < 1))
    ):
        raise ValueError("Invalid response map")
    for value in (ptr, idx, data, lever):
        value.flags.writeable = False
    return ptr, idx, data, lever


@lru_cache(1)
def support():
    ptr, source, values, lever = witness()
    p = wet()
    a, b, g = p["a"], p["b"], p["conduct"]
    n = len(p["drive"])
    total = np.bincount(a, g, minlength=n) + np.bincount(b, g, minlength=n) + p["reserve"]
    delta = p["drive"] / total
    pulse = np.hypot(delta[a], delta[b])
    discharge = np.mean(p["datum"] ** 2, axis=1)
    signal = np.sqrt(pulse**2 + discharge) * 0.60 / (1.0 - 0.60 * lever)
    power = np.sum(values**2, axis=1) * signal[source] ** 2
    meter = np.repeat(np.arange(len(a), dtype="i4"), np.diff(ptr))
    take = power > 0.1
    return meter[take], source[take], power[take]


def panel(live, z, limit):
    """Maximise the combined coverage of potentially informative witnesses."""
    n = len(live)
    ids = np.flatnonzero(live)
    if not 0 < limit <= min(len(ids), MAX_FIELD):
        raise ValueError("Invalid panel budget")
    if len(ids) == limit:
        return ids.tolist()
    sensor, site, power = support()
    good = live[sensor] & ~live[site]
    u, v, s = sensor[good], site[good], power[good]
    bonus = np.zeros(n)
    bonus[ids] = ((ids.astype("i8") * 48271 + 73) % 8191) / 8191 * 1e-7
    bonus[z > 4.8] += 0.018
    used = np.zeros(n, bool)
    block = max(64, (limit + 11) // 12)
    for offset in range(0, limit, block):
        info = np.bincount(v, weights=s * used[u], minlength=n)
        den = 36.0 + info[v]
        value = np.bincount(u, weights=36.0 * s / (den * (den + s)), minlength=n) + bonus
        value[~live | used] = -1.0
        value = value.round(11)
        take = min(limit - offset, block)
        cut = np.partition(value, n - take)[n - take]
        above = value > cut
        used[above] = True
        used[np.flatnonzero(value == cut)[: take - int(above.sum())]] = True
    return np.flatnonzero(used).tolist()
