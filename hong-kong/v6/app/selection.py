"""Choose an acquisition model from observed channels and public topology.

The input types deliberately contain no judge configuration/world. The
observer can see the actual station mask, never the intended percentage.
Each hydraulic group has <=48 edges. Neighbour support crosses group and
administrative boundaries. Scores must never enter the likelihood.
"""

from functools import lru_cache
import hashlib
import numpy as np
from adaptive_meter import graph
from protocol import PAIRED_SIGMA
from field_design import panel as pick_channels

ADAPTIVE, HYBRID, GRAPH, SEARCH, UNKNOWN = range(5)
NAMES = ("adaptive", "hybrid", "graph", "search", "unknown")
STRATEGIES = ("auto", "adaptive", "graph", "hybrid")
MOBILE_LIMIT = 24


@lru_cache(2)
def topology(mode):
    net = graph(mode)
    groups = net["group"]
    gsize = np.bincount(groups)
    degree = np.diff(net["edgePtr"])
    source = np.repeat(np.arange(len(groups), dtype=np.int32), degree)
    target = net["edgeIdx"]
    return groups, gsize, degree, source, target


def counts(labels, size, weights=None):
    return np.bincount(labels, weights=weights, minlength=size)


def noisiness(x):
    # Positive responses are sparse. The lower tail estimates the nominal
    # background standard deviation without observing a configured tier.
    return float(max(0.0, -np.quantile(x, 0.158655254) / PAIRED_SIGMA))


def identify(visible, field, paired, local_noise, spatial, low_support, strategy):
    """Map supported instruments and observed reliability to local experts."""
    methods = np.full(len(visible), UNKNOWN, dtype="u1")
    observed = visible > 0
    supported = field > 0
    if paired:
        methods[observed] = ADAPTIVE
    if np.any(supported):
        # An area may have indirect coverage across a group boundary.
        effective = 0.76 * visible + 0.24 * spatial
        dense = (effective >= 0.88) & (local_noise < 1.82)
        medium = (effective >= 0.68) & (local_noise < 1.28)
        use_pair = (dense | medium) & ~low_support
        methods[supported & ~use_pair] = HYBRID
        methods[supported & (effective < 0.41)] = GRAPH
        methods[supported & ~observed] = GRAPH
        methods[
            supported
            & ((effective < 0.08) | ((effective < 0.30) & low_support & (local_noise >= 1.8)))
        ] = SEARCH
        if not paired:
            methods[supported] = GRAPH
        if strategy == "graph":
            methods[supported] = GRAPH
        elif strategy == "hybrid":
            methods[supported] = HYBRID if paired else GRAPH
        elif strategy == "adaptive":
            methods[supported] = ADAPTIVE if paired else UNKNOWN
        # An isolated station with no valid neighbouring frame can still
        # use its own paired likelihood but not an unobserved graph signal.
        if paired:
            methods[(methods == ADAPTIVE) & (visible == 0) & ~supported] = UNKNOWN
    return methods


class Selector:
    def __init__(self, mode, station, strategy="auto"):
        if strategy not in STRATEGIES:
            raise ValueError("Unknown benchmark arm")
        self.mode, self.strategy = mode, strategy
        self.station = station
        self.group, self.size, self.degree, self.src, self.dst = topology(mode)
        self.n = len(self.group)
        self.count = len(self.size)
        self.k = int(station.max()) + 1
        self.live = np.zeros(self.n, bool)
        self.methods = np.full(self.count, UNKNOWN, "u1")
        self.z = np.zeros(self.n)
        self.fieldRows = 0
        self.reroutes = 0
        self.revisions = 0
        self.reason = "probe"
        self.attempted = 0
        self.delay = self.drift = self.quality = None
        self.noise = None
        self.reach = 0
        self.replies = 0
        self.fieldEffective = 0
        self.main = "unknown"
        self.unknownGroups = self.count
        self.weak = 0
        self.record("probe")
        self.pendingField = False

    def adjacent(self, mask):
        return np.bincount(self.src, weights=mask[self.dst], minlength=self.n)

    def fold(self, v):
        return counts(self.group, self.count, v) / self.size

    def scan(self, ids, samples):
        self.replies = len(ids)
        responded = np.zeros(self.k, bool)
        responded[ids] = True
        self.live = responded[self.station]
        near = self.adjacent(self.live)
        reached = self.live | (near > 0)
        self.reach = int(reached.sum())
        self.spatial = self.fold(reached)
        self.visible = self.fold(self.live)
        self.noise = noisiness(samples)
        z = np.zeros(self.k)
        z[ids] = np.linalg.norm(samples.clip(0), axis=1) / max(
            PAIRED_SIGMA * 0.75, PAIRED_SIGMA * self.noise
        )
        self.z = z[self.station]
        # Spatially pooled negative half-moment with weak shrinkage.
        lows = np.zeros(self.k)
        lows[ids] = np.mean(np.minimum(0, samples / PAIRED_SIGMA) ** 2, axis=1) * 2
        n = counts(self.group, self.count, self.live)
        self.local_noise = np.sqrt(
            (counts(self.group, self.count, lows[self.station]) + 24 * self.noise**2) / (n + 24)
        )
        self.unknownGroups = int(np.sum(self.spatial == 0))
        self.masked = self.n - int(self.live.sum())
        self.pendingField = bool(self.replies and (self.masked or self.noise >= 1.80))
        self.methods = np.where(self.visible > 0, ADAPTIVE, UNKNOWN).astype("u1")
        self.main = "adaptive"
        self.reason = "supplement" if self.pendingField else "dense"
        self.record("scan")
        if self.pendingField:
            return pick_channels(self.mode, self.live, self.z)
        return []

    def field(self, obs, *, paired=True):
        ids, lag, grade, data, _ = obs
        self.pendingField = False
        if paired and not self.live[ids].all():
            raise ValueError("Non-responding channel in second sweep")
        if not paired:
            self.live[ids] = True
            self.replies = len(ids)
            self.k = self.n
            self.visible = self.fold(self.live)
            reach = self.live | (self.adjacent(self.live) > 0)
            self.reach = int(reach.sum())
            self.spatial = self.fold(reach)
            self.local_noise = np.ones(self.count)
            self.unknownGroups = int(np.sum(self.spatial == 0))
        self.delay = float(np.mean(lag))
        self.quality = float(np.mean(grade))
        independent = (3 - lag).astype(int)
        self.fieldRows = len(ids)
        self.fieldEffective = int(independent.sum())
        # Drift proxy: change between distinct epochs in noise units.
        # It also includes genuine dynamics. Buffered duplicates do not
        # increase the number of independent observations.
        change = np.linalg.norm(data[:, 2] - data[:, 0], axis=1) * grade
        valid = lag < 2
        self.drift = float(np.median(change[valid])) if np.any(valid) else None
        reliability = grade * independent / 3.0
        observed = np.zeros(self.n)
        observed[ids] = reliability
        support = self.fold(observed + self.adjacent(observed) / np.maximum(1, self.degree))
        self.support = support
        stable = counts(self.group[ids], self.count, (lag < 2) * grade)
        cnt = counts(self.group[ids], self.count)
        local_drift = counts(self.group[ids], self.count, np.minimum(change, 6) * valid) / np.maximum(
            1, cnt
        )
        weak = (cnt > 0) & ((stable < 0.48 * cnt) | (local_drift > 3.35))
        self.weak = int(np.sum(weak))
        self.methods = identify(
            self.visible, support, paired, self.local_noise, self.spatial, weak, self.strategy
        )
        self.main = self.majority()
        self.reason = (
            "fieldOnly"
            if not paired
            else "buffered"
            if self.delay > 1.05 or self.quality < 0.55
            else "drift"
            if self.drift is not None and self.drift > 3.3
            else "noise"
            if self.noise >= 1.80
            else "sparse"
            if self.replies < 0.41 * self.k
            else "uneven"
        )
        self.record("field")

    def majority(self):
        freq = counts(self.methods, 5, self.size)
        if freq[:4].sum() == 0:
            return "unknown"
        return NAMES[int(np.argmax(freq[:4]))]

    def record(self, stage):
        self.stage = stage
        now = counts(self.methods, 5)
        self.distribution = {name: int(now[i]) for i, name in enumerate(NAMES)}
        self.mapHash = hashlib.sha256(self.methods.tobytes()).hexdigest()

    def reassign(self, i, verdict, stage):
        # A priority signal disproved by a paid visit triggers re-evaluation
        # in this hydraulic group only. Never convert it to a second reading.
        if self.strategy != "auto" or not self.fieldRows:
            return
        g = int(self.group[i])
        old = int(self.methods[g])
        if verdict == "repeat":
            new = SEARCH
        elif verdict == "confirmed" and self.support[g] > 0:
            new = HYBRID if self.visible[g] > 0 else GRAPH
        elif verdict == "negative" and self.support[g] > 0:
            new = ADAPTIVE if self.visible[g] > 0.8 else SEARCH
        else:
            return
        if new != old:
            self.methods[g] = new
            self.reroutes += 1
            self.reason = verdict
            self.main = self.majority()
            self.record(stage)

    def current(self, i=None):
        if i is not None and i >= 0 and self.fieldRows:
            region = int(self.group[i])
            code = self.methods[region]
            return NAMES[code] if code != UNKNOWN else "search"
        return self.main

    def report(self, site=None):
        region = None
        if site is not None and site >= 0:
            region = int(self.group[site])
        return dict(
            stage=self.stage,
            method=self.current(site),
            reason=self.reason,
            available=self.replies,
            stations=self.k,
            spatial=self.reach,
            links=self.n,
            groups=self.count,
            experts=self.distribution,
            unseenGroups=self.unknownGroups,
            region=region,
            assignment=self.mapHash,
            noise=None if self.noise is None else round(self.noise, 3),
            telemetry=self.fieldRows,
            epochs=self.fieldEffective,
            lag=None if self.delay is None else round(self.delay, 3),
            drift=None if self.drift is None else round(self.drift, 3),
            grade=None if self.quality is None else round(self.quality, 3),
            weakGroups=self.weak,
            reassigned=self.reroutes,
            updates=self.revisions,
            extra=self.attempted,
            limit=MOBILE_LIMIT,
            graphUsed=False,
        )
