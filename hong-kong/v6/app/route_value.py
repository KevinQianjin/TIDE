"""Costed local information and rolling assignment in public HK grid metres.
Inspection completion times are scenarios. There is no street routing here.
"""

import math
import numpy as np
from city_meter import direct, COST_VISIT, COST_TRACE
from city_map import degrees, east
from protocol import LOCAL_SIGMA

VISIT = COST_VISIT + COST_TRACE
DEPOTS = np.array(
    [[114.1667, 22.2740], [114.178, 22.322], [114.025, 22.443], [114.188, 22.384], [113.943, 22.291]]
)
TRAVEL = 1000 * 28 / 60 / 1.28
SERVICE = 12 / 60


def phi(z):
    return 0.5 * math.erfc(-z / math.sqrt(2))


def decision_value(m, scale):
    """Expected reduction of binary Bayes risk on a projected new local test.
    A miss carries severity-dependent simulated cost; repair at a healthy
    reach is a false action. Evaluate an independent Gaussian mixture, not a
    second inference update. This monotone scalar experiment lower-bounds
    attainable value with the complete three-channel readout.
    """
    alive = np.flatnonzero(m[1:] > 1e-15) + 1
    fp = 240.0 * m[0]
    if not len(alive) or fp < 1e-12:
        return 0.0
    weights = (1200.0 + 8.0 * alive) * m[alive]
    miss = weights.sum()
    prior = min(miss, fp)
    if prior < 1e-11:
        return 0.0
    unit = direct(scale, 1.0)
    mu = direct(scale, alive) @ unit / (np.linalg.norm(unit) * LOCAL_SIGMA)
    if mu.min() > 20:
        return float(prior)
    # Solve sum(w_s * f_s/f_0) = cost(false action)*P(healthy).
    lo, hi = -12.0, 18.0
    for _ in range(22):
        mid = (lo + hi) / 2
        if weights @ np.exp(np.minimum(85, mu * (mid - 0.5 * mu))) > fp:
            hi = mid
        else:
            lo = mid
    expected = fp * phi(-mid) + sum(w * phi(mid - x) for w, x in zip(weights, mu))
    return float(max(0, prior - expected))


class Fleet:
    """Replan after every returned measurement. A crew already travelling
    keeps the position and the distance accrued en route. The active job
    with the earliest completion supplies the next observation.
    """

    def __init__(self, mid):
        self.mid = mid
        self.home = east(DEPOTS)
        self.at = self.home.copy()
        self.raw = np.zeros(5)
        self.count = np.zeros(5, int)
        self.elapsed = 0.0
        self.dest = np.full(5, -1, int)
        self.service = np.zeros(5)
        self.next = None
        self.rounds = 0
        self.sequence = []

    def schedule(self, options):
        # option tuple (site, purpose, decision value, entropy, exposure)
        ids = np.array([q[0] for q in options], int)
        pos = self.mid[ids]
        priority = np.array([q[2] + q[4] for q in options])
        delta = pos[None, :, :] - self.at[:, None, :]
        dist = np.linalg.norm(delta, axis=2)
        hold = (ids[None, :] == self.dest[:, None]) * self.service[:, None]
        time = dist / TRAVEL + SERVICE - hold
        # Minimise urgency-weighted waiting. Physical confirmation is a hard
        # constraint, so a low value cannot itself eliminate a mandatory job.
        score = (VISIT + priority[None, :]) / (VISIT + time)
        pairs = []
        for _ in range(min(5, len(options))):
            team, k = np.unravel_index(np.argmax(score), score.shape)
            pairs.append((float(time[team, k]), int(team), int(k)))
            score[team, :] = -np.inf
            score[:, k] = -np.inf
        elapsed, first, idx = min(pairs)
        moves = []
        for duration, team, k in pairs:
            length = dist[team, k]
            walk = min(length, elapsed * TRAVEL)
            target = self.at[team] + delta[team, k] * (walk / max(length, 1e-9))
            service = hold[team, k] + max(0.0, elapsed - length / TRAVEL)
            moves.append((team, int(ids[k]), target, walk, service))
        self.next = (elapsed, first, moves)
        i, purpose, voi, gain, _ = options[idx]
        return dict(
            site=i,
            purpose=purpose,
            gain=round(gain, 4),
            value=round(voi, 6),
            team=first + 1,
            eta=round(self.elapsed + elapsed, 3),
        )

    def complete(self, pending):
        elapsed, first, moves = self.next
        self.dest.fill(-1)
        self.service.fill(0.0)
        self.elapsed += elapsed
        self.count[first] += 1
        self.rounds += 1
        for team, i, target, walk, service in moves:
            self.raw[team] += walk
            self.at[team] = target
            if team != first:
                self.dest[team] = i
                self.service[team] = min(SERVICE, service)
        self.sequence.append(pending["site"])
        self.next = None

    def report(self):
        projected = {} if not self.next else {team: (i, target) for team, i, target, _, _ in self.next[2]}
        pts = (
            degrees(np.vstack([self.at, [projected.get(j, (None, self.at[j]))[1] for j in range(5)]]))
            .round(7)
            .tolist()
        )
        return dict(
            elapsed=round(self.elapsed, 3),
            km=round(float(self.raw.sum() * 1.28 * 0.001), 3),
            replans=self.rounds,
            units=[
                dict(
                    team=j + 1,
                    point=pts[j],
                    next=pts[j + 5],
                    site=projected[j][0] if j in projected else None,
                    visits=int(self.count[j]),
                    km=round(float(self.raw[j] * 1.28 * 0.001), 3),
                )
                for j in range(5)
            ],
        )
