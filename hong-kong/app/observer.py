"""Isolated TIDE inference process. It knows a public map key plus numeric sensor
packets only. Never import the experiment, weather provider, case or ground truth.
"""

import sys
import json
import math
from functools import lru_cache
import numpy as np
from common import zone, simple
from protocol import (
    partners,
    component,
    equipment,
    onsite,
    pair_height,
    unpack,
    costs,
    LOCAL_SIGMA,
    PAIRED_SIGMA,
    MAXIMUM_VISITS,
    water_load,
)
from bbx.belief import ExactBelief
from bbx.contracts import Observation, SensorConfig, WorldSpec

AXIS = np.arange(101, dtype=float)
WIDTH = len(AXIS)
PRIOR = np.r_[0.82, 0.18 * np.ones(100) / 100]
LOG = np.log(np.outer(PRIOR, PRIOR)).ravel()
ROWS = tuple(WorldSpec(label="h" + str(i)) for i in range(WIDTH**2))


def noise(s):
    return SensorConfig(float(s), float(s), float(s))


GLOBAL = noise(PAIRED_SIGMA)
LOCAL = noise(LOCAL_SIGMA)


@lru_cache(maxsize=6)
def bank(key):
    z = zone(key)
    rig = equipment(z)
    groups = partners(z)
    grid = np.stack([onsite(z, rig, i, AXIS) for i in range(len(z["links"]))])
    pooled = np.stack(
        [
            pair_height(
                component(z, rig, a, AXIS, 0)[:, None, :], component(z, rig, b, AXIS, 1)[None, :, :]
            ).reshape((-1, 3))
            for a, b in groups
        ]
    )
    grid.flags.writeable = False
    pooled.flags.writeable = False
    return groups, pooled, grid


def entropy(q):
    q = q[q > 1e-12]
    return float(-(q * np.log2(q)).sum())


def distribution(b):
    return np.array([b[0, 0], b[1:, 0].sum(), b[0, 1:].sum(), b[1:, 1:].sum()])


class Analyst:
    def __init__(self, key):
        self.z = zone(key)
        self.pairs, self.pooled, self.local = bank(key)
        self.n = len(self.z["links"])
        self.drain = self.z["mode"] == "drain"
        self.cap = self.n + 3
        self.envsize = 3 * self.n if self.drain else 3
        self.pairOf = {i: k for k, pair in enumerate(self.pairs) for i in pair}
        self.beliefs = [ExactBelief(ROWS, self.predict, LOG) for _ in self.pairs]
        self.visits = np.zeros(self.n, dtype=int)
        self.history = []
        self.rss = np.zeros((len(self.pairs), WIDTH * WIDTH))
        self.env = None
        self.signal = None
        self.status = "survey"
        self.p = np.full(self.n, 1.0 - PRIOR[0])
        self.conf = 0
        self.points = []
        self.missed = 1.0
        self.mu = np.zeros(self.n)
        self.qlo = self.mu.copy()
        self.qhi = self.mu.copy()
        self.pending = {"site": -1, "purpose": "survey", "gain": 0.0}

    def predict(self, rows, probes):
        if rows is not ROWS:
            raise ValueError("Unknown hypothesis bank")
        table = []
        for idx in probes:
            if idx < 0:
                table.append(self.pooled[-idx - 1])
                continue
            first = self.pairs[self.pairOf[idx]][0] == idx
            t = self.local[idx]
            table.append(np.repeat(t, WIDTH, axis=0) if first else np.tile(t, (WIDTH, 1)))
        return np.stack(table, axis=1)

    def update(self, k, idx, obs, sensor):
        b = self.beliefs[k]
        self.beliefs[k] = b.update(idx, Observation(*obs), sensor)
        if idx < 0:
            pred = self.pooled[k]
        else:
            pred = self.predict(ROWS, [idx])[:, 0, :]
        self.rss[k] += (((pred - obs) / sensor.sigma()) ** 2).sum(1)

    def accept(self, raw):
        if self.pending is None:
            raise ValueError("Observation received after stopping")
        idx = self.pending["site"]
        if idx < 0:
            a = unpack(raw, self.envsize + 3 * len(self.pairs))
            env = a[: self.envsize]
            obs = a[self.envsize :].reshape(-1, 3)
            if self.drain:
                self.env = env.reshape(3, -1).mean(0).clip(0, 220)
            else:
                ratio = np.mean(env) / water_load(self.z)
                self.env = np.array([min((88, 100, 112), key=lambda x: abs(ratio * 100 - x))], float)
            self.signal = simple(obs, 1)
            for k, t in enumerate(obs):
                self.update(k, -k - 1, t, GLOBAL)
            reading = simple(obs.mean(0), 2)
        else:
            v = unpack(raw, 3)
            self.update(self.pairOf[idx], idx, v, LOCAL)
            self.visits[idx] += 1
            reading = simple(v, 1)
        self.history.append({**self.pending, "reading": reading})
        self.refresh()
        return self.report()

    def refresh(self):
        chosen = set()
        prob = 1.0
        included = 1.0
        marg = np.empty((self.n, WIDTH))
        pair_entropy = []
        for k, (a, b) in enumerate(self.pairs):
            w = self.beliefs[k].posterior().reshape(WIDTH, WIDTH)
            m = distribution(w)
            r = int(np.argmax(m))
            prob *= m[r]
            if r & 1:
                chosen.add(a)
            if r & 2:
                chosen.add(b)
            included *= sum(m[i] for i in range(4) if (i | r) == r)
            marg[a] = w.sum(1)
            marg[b] = w.sum(0)
            pair_entropy.append(entropy(m))
        self.conf = float(np.clip(prob, 0, 1))
        self.p = 1.0 - marg[:, 0]
        self.missed = max(0.0, 1.0 - float(included))
        self.points = sorted(chosen)
        on = marg[:, 1:] / np.maximum(1e-200, marg[:, 1:].sum(1, keepdims=True))
        self.mu = np.where([j in chosen for j in range(self.n)], on @ AXIS[1:], 0)
        cdf = on.cumsum(1)
        self.qlo = np.where(self.mu > 0, (cdf < 0.05).sum(1) + 1, 0).clip(0, 100)
        self.qhi = np.where(self.mu > 0, (cdf < 0.95).sum(1) + 1, 0).clip(0, 100)
        seen = set(np.flatnonzero(self.visits))
        controls = set()
        assoc = [set(p) for p in self.pairs if chosen.intersection(p)]
        if assoc and not any(p <= seen for p in assoc):
            controls.update(i for p in assoc if p & seen for i in p - seen)
        paired = any(set(p) <= seen for p in assoc) if assoc else True
        needs_negative = bool(chosen and len(chosen) < self.n and not seen - chosen)
        dof = 3 * (len(self.pairs) + int(self.visits.sum()))
        inconsistent = bool(self.rss.min(1).sum() > dof + 6 * np.sqrt(2 * dof) + 8)
        self.pending = None
        if (
            not inconsistent
            and self.conf >= 0.95
            and self.missed <= 0.005
            and chosen <= seen
            and len(seen) >= 2
            and paired
            and not needs_negative
        ):
            self.status = "located" if chosen else "clear"
            return
        if inconsistent or len(self.history) >= self.cap:
            self.status = "uncertain"
            return
        # Expected reduction of a Gaussian upper bound on trace entropy, plus
        # the discrete pair uncertainty. A direct positive and a control are mandatory.
        candidates = []
        for i in range(self.n):
            if self.visits[i] >= MAXIMUM_VISITS:
                continue
            k = self.pairOf[i]
            m = marg[i]
            tr = self.local[i]
            cov = (tr * m[:, None]).T @ tr - np.outer(m @ tr, m @ tr)
            approx = 0.5 * math.log2(max(1.0, np.linalg.det(np.eye(3) + cov / LOCAL_SIGMA**2)))
            gain = min(entropy(m), approx)
            score = (gain + 0.85 * pair_entropy[k] + 2 * min(self.p[i], 1.0 - self.p[i])) / (
                1.0 + 1.45 * self.visits[i]
            )
            purpose = "resolve" if i not in seen else "repeat"
            if i in chosen - seen:
                score += 30 + 2 * self.p[i]
                purpose = "confirm"
            elif i in controls:
                score += 18
                purpose = "control"
            elif needs_negative and i not in seen and i not in chosen:
                score += 6
                purpose = "control"
            elif len(seen) < 2 and i not in seen:
                score += 3
                purpose = "control" if not chosen else purpose
            if self.missed > 0.005 and i not in seen:
                score += 0.5
            candidates.append((score, -i, purpose, gain))
        if candidates:
            _, ni, purpose, gain = max(candidates)
            self.pending = dict(site=-ni, purpose=purpose, gain=round(gain, 3))
            self.status = "inspecting"
        else:
            self.status = "uncertain"

    def report(self):
        n = len(self.history)
        return dict(
            status=self.status,
            pending=self.pending,
            points=self.points,
            prob=simple(self.p.clip(0, 1), 5),
            severity=simple(self.mu, 2),
            lo=simple(self.qlo, 1),
            hi=simple(self.qhi, 1),
            confidence=round(self.conf, 6),
            omitted=round(self.missed, 6),
            visits=self.visits.tolist(),
            steps=n,
            budget=self.cap,
            cost=costs(n),
            seconds=n * 10,
            pairs=self.pairs,
            gauges=self.signal,
            env=simple(self.env, 2) if self.env is not None else None,
            history=self.history,
        )


def serve():
    # No filenames, free text or object fields are accepted on stdin. A fresh process
    # gets a public zone key in argv, then only reads the quantized numeric packets.
    analyst = Analyst(sys.argv[1])

    def send(info):
        print(json.dumps(info, separators=(",", ":"), allow_nan=False), flush=True)

    send(analyst.report())
    while analyst.pending:
        line = sys.stdin.buffer.readline(2048)
        if not line:
            break
        send(analyst.accept(json.loads(line)))


if __name__ == "__main__":
    serve()
