"""District observer. This process may access public instrument geometry and
numeric observation packets only. No service, weather, plant or plan imports.
"""

import sys
import json
import math
import numpy as np
from bbx.belief import ExactBelief
from bbx.contracts import Observation
from observer import AXIS, WIDTH, ROWS, LOCAL, GLOBAL, entropy, distribution
from protocol import height, unpack, MAXIMUM_VISITS, PAIRED_SIGMA, LOCAL_SIGMA
from city_meter import design, direct, locate, COST_STATION, COST_VISIT, COST_TRACE
from city_map import mode_name, MAX_SITES, degrees, east
from city_field import estimate

# Sparse independent public prior per reach, invariant to all case settings.
RATE = 0.001
PRIOR = np.r_[1.0 - RATE, np.full(100, RATE / 100)]
LOG = np.log(np.outer(PRIOR, PRIOR)).ravel()
DUMMY = LOG.copy()
DUMMY[np.arange(WIDTH * WIDTH) % WIDTH != 0] = -np.inf
PROTECT = 2e-7


def screen(coeff, obs):
    """Upper-bound total alternative/healthy odds per station. Enumerate the
    low states exactly, bound the high tail by the minimum physically possible
    column in each channel. Monotonicity is sufficient. No top-k truncation.
    """
    y = obs.reshape(len(obs), -1)
    x = coeff.reshape(len(coeff), 2, -1)
    inv = 0.5 / PAIRED_SIGMA**2
    base = inv * (y**2).sum(1)
    odds = np.zeros(len(y))
    unit = PRIOR[1] / PRIOR[0]
    for i, j in ((1, 0), (0, 1), (1, 1), (2, 0), (0, 2), (2, 1), (1, 2), (2, 2)):
        p = (unit * (99 if i == 2 else 1) if i else 1.0) * (unit * (99 if j == 2 else 1) if j else 1.0)
        residual = height(i * x[:, 0] + j * x[:, 1], 1.0) - y
        if i == 2 or j == 2:
            np.maximum(residual, 0, out=residual)
        bound = p * np.exp(np.minimum(90, base - inv * (residual * residual).sum(1)))
        if j:
            bound[x[:, 1, 0] == 0] = 0.0
        odds += bound
    return odds / (1.0 + odds), base * 2


class Cell:
    """Exact joint posterior of both branches, using the original BLACK BOX kernel."""

    def __init__(self, idx, pair, scale, coeff, y):
        self.idx = idx
        self.pair = tuple(int(i) for i in pair if i >= 0)
        self.b = ExactBelief(ROWS, self.predict, LOG if len(self.pair) == 2 else DUMMY)
        self.scale = scale
        self.rss = np.zeros(WIDTH * WIDTH)
        for s in range(2):
            t = AXIS[:, None, None] * coeff[0, s] + AXIS[None, :, None] * coeff[1, s]
            self.consume(-1 - s, y[s], GLOBAL, height(t, 1.0).reshape(-1, 3))
        self.revise()

    def predict(self, rows, probes):
        if rows is not ROWS or probes != [self.probe]:
            raise ValueError("Unknown measurement")
        return self.expected[:, None, :]

    def consume(self, i, y, sensor, t):
        self.probe = i
        self.expected = t
        self.b = self.b.update(i, Observation(*y), sensor)
        self.rss += np.square((t - y) / sensor.sigma()).sum(1)
        self.expected = None

    def visit(self, i, reading):
        t = direct(self.scale[i], AXIS)
        table = np.repeat(t, WIDTH, axis=0) if self.pair[0] == i else np.tile(t, (WIDTH, 1))
        self.consume(i, reading, LOCAL, table)
        self.revise()

    def revise(self):
        w = self.b.posterior().reshape(WIDTH, WIDTH)
        mass = distribution(w)
        k = int(mass.argmax())
        self.chosen = set(i for j, i in enumerate(self.pair) if k & (1 << j))
        self.mass = float(mass[k])
        self.incl = float(sum(p for j, p in enumerate(mass) if j | k == k))
        self.ent = entropy(mass)
        self.fit = float(self.rss.min())
        self.info = {}
        self.bad = self.fit > 87  # additional test against local sensor disagreement
        for j, i in enumerate(self.pair):
            m = w.sum(axis=1 - j)
            pos = float(m[1:].sum())
            cond = m[1:] / max(pos, 1e-250)
            cdf = np.cumsum(cond)
            mu = float(cond @ AXIS[1:])
            t = direct(self.scale[i], AXIS)
            cov = (t * m[:, None]).T @ t - np.outer(m @ t, m @ t)
            gain = min(
                entropy(m), 0.5 * math.log2(max(1.0, np.linalg.det(np.eye(3) + cov / LOCAL_SIGMA**2)))
            )
            self.info[i] = dict(
                i=i,
                p=min(1.0, pos),
                mu=round(mu, 2),
                lo=int(min(100, np.searchsorted(cdf, 0.05) + 1)),
                hi=int(min(100, np.searchsorted(cdf, 0.95) + 1)),
                gain=round(gain, 4),
            )


class Analyst:
    def __init__(self, mode):
        self.mode = mode_name(mode)
        self.drain = mode == "drain"
        self.pairs, self.coeff, self.scale, self.mid = design(mode)
        self.n = len(self.mid)
        self.k = len(self.pairs)
        self.envsize = self.n * 3 if self.drain else 3
        self.limit = 2 * MAX_SITES + 12
        self.status = "survey"
        self.pending = dict(site=-1, purpose="survey", gain=0.0)
        self.history = []
        self.conf = 0.0
        self.missed = 1.0
        self.points = []
        self.hot = []
        self.cells = {}
        self.visits = {}
        self.station = np.empty(self.n, int)
        for branch in self.pairs.T:
            mask = branch >= 0
            self.station[branch[mask]] = np.flatnonzero(mask)
        self.signal = np.zeros((self.k, 2, 3))
        self.trace = {}
        self.check_sum = {}
        self.local = {}
        self.env = None
        self.pruned = 1.0

    def open_pair(self, k):
        if k not in self.cells:
            self.cells[k] = Cell(k, self.pairs[k], self.scale, self.coeff[k], self.signal[k])

    def accept(self, raw):
        if not self.pending:
            raise ValueError("Completed")
        i = self.pending["site"]
        item = self.pending.copy()
        if i < 0:
            nenv = self.envsize if i == -1 else 0
            a = unpack(raw, nenv + 3 * self.k)
            y = a[nenv:].reshape(-1, 3)
            self.signal[:, -1 - i] = y
            if i == -1:
                if self.drain:
                    # Average three censored gauge samples and suppress near-zero
                    # noise without any knowledge of the rain-cell settings.
                    env = a[:nenv].reshape(3, -1).mean(0).clip(0, 220)
                    env[env < 3.3] = 0.0
                    self.env = env
                else:
                    v = a[:3].mean()
                    self.env = np.array([min((88, 100, 112), key=lambda x: abs(x - v))], float)
                strength = np.linalg.norm(y.clip(0), axis=1) / PAIRED_SIGMA
                hot = np.flatnonzero(strength > 4.8)
                hot = hot[np.argsort(-strength[hot])][: 2 * MAX_SITES + 12]
                self.hot = [
                    dict(
                        pair=[int(v) for v in self.pairs[j] if v >= 0],
                        signal=round(float(strength[j]), 1),
                        reading=y[j].tolist(),
                    )
                    for j in hot
                ]
                self.pending = dict(site=-2, purpose="reverse", gain=0.0)
            else:
                self.hot = []
                self.bounds, self.null = screen(self.coeff, self.signal)
                # At least two candidates remain addressable for blind negative controls.
                ranking = np.argsort(self.bounds)[::-1]
                keep = np.flatnonzero(self.bounds >= PROTECT)
                if len(keep) > 2 * MAX_SITES + 64:
                    # A saturated or implausibly large response is not a valid sparse experiment.
                    self.history.append(item)
                    self.status = "uncertain"
                    self.pending = None
                    return self.report()
                for k in np.union1d(keep, ranking[: len(keep) + 2]):
                    self.open_pair(int(k))
            item.update(stations=self.k, reading=np.round(y.mean(0), 2).tolist())
        else:
            count = 10 if self.drain else 7
            if (
                not isinstance(raw, list)
                or len(raw) != count
                or any(type(v) is not int or abs(v) > 300000 for v in raw)
            ):
                raise ValueError("Invalid visit")
            y = unpack(raw[:3], 3)
            travel = np.array(raw[3:7], float) * 0.1
            self.cells[int(self.station[i])].visit(i, y)
            self.visits[i] = self.visits.get(i, 0) + 1
            self.trace.setdefault(i, []).append(locate(travel))
            # A masked small neighbour must also pass an independent
            # matched-filter test against the zero response. A fresh visit is
            # triggered by a significant contrast, never by a setup label.
            pattern = direct(self.scale[i], 1.0)
            score = float(y @ pattern / (LOCAL_SIGMA * np.linalg.norm(pattern)))
            self.check_sum[i] = self.check_sum.get(i, 0.0) + score
            if self.drain:
                rain = unpack(raw[7:], 3).mean().clip(0, 220)
                self.local.setdefault(i, []).append(float(rain) if rain >= 3.3 else 0.0)
            item.update(reading=y.tolist())
        self.history.append(item)
        if i != -1:
            self.refresh()
        return self.report()

    def refresh(self):
        chosen = set()
        seen = set(self.visits)
        active = np.fromiter(self.cells, int)
        mask = np.ones(self.k, bool)
        mask[active] = False
        risk = self.bounds[mask].sum()
        self.pruned = float(min(1.0, risk))
        prob = included = 1.0 - self.pruned
        rss = self.null[mask].sum()
        bad = False
        infos = []
        for c in self.cells.values():
            chosen.update(c.chosen)
            prob *= c.mass
            included *= c.incl
            rss += c.fit
            bad |= c.bad
            infos.extend(c.info.values())
        self.conf = float(np.clip(prob, 0, 1))
        self.missed = float(np.clip(1.0 - included, 0, 1))
        self.points = sorted(chosen)
        controls = set()
        groups = [set(c.pair) for c in self.cells.values() if c.chosen and len(c.pair) == 2]
        # A large response can mask its weak neighbour. Confirm *every*
        # positive pair, even when the marginal for the other side is tiny.
        paired = all(p <= seen for p in groups)
        if not paired:
            controls.update(i for p in groups if p & seen for i in p - seen)
        negative = bool(chosen and not seen - chosen)
        discordant = {i for i in seen - chosen if self.check_sum[i] / np.sqrt(self.visits[i]) > 3.0}
        exhausted = any(self.visits[i] >= MAXIMUM_VISITS for i in discordant)
        dof = 6 * self.k + 3 * sum(self.visits.values())
        bad |= rss > dof + 6 * np.sqrt(2 * dof) + 8
        self.pending = None
        self.hot = []
        for row in sorted(infos, key=lambda q: (-q["p"], q["i"])):
            i = row["i"]
            if i not in seen and row["p"] < 0.001:
                continue
            record = dict(row, p=round(row["p"], 7), visits=self.visits.get(i, 0), positive=i in chosen)
            if i in chosen and i in seen:
                # Pulse triangulation is a separate, conditional estimate. It
                # cannot feed back into the likelihood or visit selection.
                delta = np.mean(self.trace[i], axis=0)
                xy = self.mid[i] + delta * (1.0 + 0.015 / max(1.0, row["mu"]))
                record["point"] = np.round(degrees(xy), 7).tolist()
                if self.drain:
                    record["rain"] = round(float(np.mean(self.local[i])), 2)
            self.hot.append(record)
        if (
            not bad
            and self.conf >= 0.95
            and self.missed <= 0.005
            and chosen <= seen
            and len(seen) >= 2
            and paired
            and not negative
            and not discordant
        ):
            self.status = "located" if chosen else "clear"
            return
        if bad or exhausted or len(self.history) >= self.limit or len(chosen) > MAX_SITES:
            self.status = "uncertain"
            return
        candidates = []
        for q in infos:
            i, p, gain = q["i"], q["p"], q["gain"]
            k = self.station[i]
            visits = self.visits.get(i, 0)
            if visits >= MAXIMUM_VISITS:
                continue
            score = (gain + 0.85 * self.cells[k].ent + 2 * min(p, 1.0 - p)) / (1 + 1.45 * visits)
            reason = "resolve" if not visits else "repeat"
            if i in chosen - seen:
                score += 30 + 2 * p
                reason = "confirm"
            elif i in discordant:
                score += 24
                reason = "repeat"
            elif i in controls:
                score += 18
                reason = "control"
            elif negative and not visits and i not in chosen:
                score += 6
                reason = "control"
            elif len(seen) < 2 and not visits:
                score += 3
                reason = "control" if not chosen else reason
            if self.missed > 0.005:
                score += 4.0 * min(1.0, p / 0.005) if i not in chosen else 0.0
            candidates.append((score, -i, reason, gain))
        if candidates:
            _, ni, purpose, gain = max(candidates)
            self.pending = dict(site=-ni, purpose=purpose, gain=gain)
            self.status = "inspecting"
        else:
            self.status = "uncertain"

    def report(self):
        n = len(self.history)
        visits = sum(self.visits.values())
        surveys = min(2, n)
        return dict(
            status=self.status,
            pending=self.pending,
            steps=n,
            visits=visits,
            sweeps=surveys,
            meters=self.k,
            channels=surveys * self.k,
            links=self.n,
            budget=self.limit,
            points=self.points,
            evidence=self.hot,
            history=self.history,
            confidence=round(self.conf, 7),
            omitted=round(self.missed, 7),
            bounded=round(self.pruned, 10),
            evaluated=len(self.cells),
            cost=round(surveys * self.k * COST_STATION + visits * (COST_VISIT + COST_TRACE), 2),
            seconds=surveys * 10 + visits * 12,
            env=self.env.round(2).tolist() if self.env is not None and self.pending is None else None,
        )


def forecast_packet(row, mid):
    """Finish the spatial rainfall field at the observation boundary.

    Only completed drainage measurements enter. No flow from this stage
    back into the fault posterior, visit selection or stopping decision.
    The same raw diagnosis can be graded without running any forecast.
    """
    if row.get("pending") is not None or row.get("env") is None:
        return row
    values = np.asarray(row["env"], float)
    if len(values) != len(mid):
        raise ValueError("Unexpected station count")
    measurements = [q for q in row["evidence"] if q.get("positive") and q.get("point")]
    pins = np.asarray([east(q["point"]) for q in measurements], float).reshape(-1, 2)
    local = np.asarray([q["rain"] for q in measurements], float)
    result = estimate(np.vstack((mid, pins)), np.r_[values, local])
    rovers = {q["i"]: float(z) for q, z in zip(measurements, result[len(mid) :])}
    evidence = [dict(q, rain=rovers[q["i"]]) if q["i"] in rovers else q for q in row["evidence"]]
    return dict(row, env=result[: len(mid)].tolist(), evidence=evidence)


def serve():
    a = Analyst(sys.argv[1])

    def output(row):
        if a.drain and row.get("pending") is None:
            row = forecast_packet(row, a.mid)
        print(json.dumps(row, separators=(",", ":"), allow_nan=False), flush=True)

    output(a.report())
    while a.pending:
        line = sys.stdin.buffer.readline(12 * 1024 * 1024)
        if not line:
            break
        output(a.accept(json.loads(line)))


if __name__ == "__main__":
    serve()
