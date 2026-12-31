"""Isolated sparse-sensor policy. Graph scores choose inspections only.
Only independent mobile readings can substantiate an actionable location.
"""

import sys
import json
import math
import numpy as np
from bbx.belief import ExactBelief
from bbx.contracts import WorldSpec, Observation, SensorConfig
from city_map import arrays, degrees, mode_name
from city_meter import locate, COST_STATION
from route_value import Fleet, VISIT
from adaptive_meter import graph
from hydraulic_rank import decode, rank, rain_surface, WIDTH

AXIS = np.arange(101, dtype=float)
STATES = tuple(WorldSpec(label="level-" + str(i)) for i in range(101))
LOG_PRIOR = np.log(np.r_[0.999, np.full(100, 0.001 / 100)])
UNIT = SensorConfig(1.0, 1.0, 1.0)
W = np.linalg.inv(np.linalg.cholesky(np.eye(3) * 0.012**2 + np.ones((3, 3)) * 0.005**2))
FIELD_LIMIT = 204
VISIT_BASE = 24
CORE = "GraphSAGE + ExactBelief"


class Confirmation:
    def __init__(self, mode, i):
        self.mode = mode
        self.i = i
        d = arrays(mode)
        # A deliberately approximate likelihood: lossless emitter or an
        # analytic exponential tank response, not either measurement solver.
        if mode == "drain":
            tau = max(40.0, 1.35 * d["height"][i] / d["cap"][i])
            times = np.array([3.0, 6.0, 10.0]) / tau
            self.base = 0.8 * d["cap"][i] * 1000 * np.exp(-times)
            a = AXIS[:, None] * 0.01
            predicted = (1.0 - a) * np.exp(a * times)
        else:
            self.base = d["emitter"][i] * 100 * np.array([4.0, 5.0, 6.0])
            predicted = np.broadcast_to(AXIS[:, None] * 0.01, (101, 3))
        self.reference = predicted[0]
        self.prediction = (predicted - self.reference) @ W.T
        self.posterior = ExactBelief(STATES, self.predict, LOG_PRIOR)
        self.n = 0
        self.signal = 0.0
        self.offset = []
        self.rain = []
        self.record = {}
        self.status = "unvisited"
        self.rss = np.zeros(len(STATES))

    def predict(self, worlds, probes):
        if worlds is not STATES or probes != [self.i]:
            raise ValueError("Unknown local observation")
        return self.prediction[:, None, :]

    def update(self, y, echo, weather):
        signal = W @ (y / self.base - self.reference)
        self.n += 1
        self.rss += np.square(signal - self.prediction).sum(1)
        direction = self.prediction[1] / np.linalg.norm(self.prediction[1])
        self.signal += float(direction @ signal)
        self.posterior = self.posterior.update(self.i, Observation(*signal), UNIT)
        p = self.posterior.posterior()
        fault = float(p[1:].sum().clip(0, 1))
        self.offset.append(locate(echo))
        self.rain.append(float(np.mean(weather)))
        self.z = self.signal / np.sqrt(self.n)
        if self.rss.min() > 85:
            self.status = "ambiguous"
        elif fault >= 0.999 and self.z >= 4.75:
            self.status = "positive"
        elif fault < 0.0005 and self.z < 2.65:
            self.status = "negative"
        else:
            self.status = "ambiguous"
        q = p[1:] / max(fault, 1e-210)
        cdf = np.cumsum(q)
        yes = self.status == "positive"
        self.record = dict(
            i=self.i,
            p=round(fault, 8),
            visits=self.n,
            positive=yes,
            mu=round(float(q @ AXIS[1:]), 2) if fault > 1e-14 else 0.0,
            lo=int(min(100, np.searchsorted(cdf, 0.05) + 1)),
            hi=int(min(100, np.searchsorted(cdf, 0.95) + 1)),
            verdict=self.status,
            z=round(float(self.z), 4),
        )
        if yes:
            pos = arrays(self.mode + "_survey")["mid"][self.i] + np.mean(self.offset, axis=0)
            self.record["point"] = degrees(pos).round(7).tolist()
            if self.mode == "drain":
                self.record["rain"] = round(float(np.mean(self.rain)), 2)
        return self.record


def residual_ranking(mode, obs):
    # Matched-sensor control: no learned features, only the observed residual.
    x, lag, grade, diff, _ = obs
    score = np.zeros(len(arrays(mode)["a"]), "f4")
    score[x] = np.linalg.norm(diff.mean(1), axis=1) * grade / np.sqrt(1.0 + lag)
    return np.arcsinh(score)


def project(mode, obs, method="graph"):
    if method == "residual":
        return residual_ranking(mode, obs)
    if method == "random":
        return np.zeros(len(arrays(mode)["a"]), "f4")
    if method not in ("graph", "gnn"):
        raise ValueError("Unsupported ranking method")
    scores = rank(mode, obs)
    if method == "graph" and mode == "supply" and len(obs[0]) < 0.14 * len(scores):
        from pressure_search import probe, fuse

        _, matched, _ = probe(obs)
        if np.any(matched > 0):
            return fuse(scores, matched)
    return scores


class Sparse:
    def __init__(self, mode, method="graph", compact=False):
        self.mode = mode_name(mode)
        self.drain = mode == "drain"
        self.mid = arrays(mode + "_survey")["mid"]
        self.n = len(self.mid)
        self.status = "survey"
        self.pending = dict(site=-4, purpose="hydraulic", gain=0.0)
        self.method = method
        self.compact = compact
        self.history = []
        self.fleet = Fleet(self.mid)
        self.cells = {}
        self.points = []
        self.ambiguous = []
        self.environment = None
        self.layout = graph(mode)
        self.budget = VISIT_BASE
        self.online = 0
        self.audited = set()
        self.updated = 0
        self.scope = {}
        self.first = None
        self.adjoint = False
        self.priority = None
        self.unseenZones = 0

    def init(self, raw):
        data = decode(raw, self.mode)
        ids, lag, quality, signal, gauges = data
        self.online = len(ids)
        self.payload = np.zeros((self.n, WIDTH), dtype=np.int32)
        self.payload[ids] = np.asarray(raw).reshape(-1, WIDTH)
        self.visible = np.zeros(self.n, bool)
        self.visible[ids] = True
        # Tie-breaking & audits use only delivered noise. No case ID, setup,
        # fault count, coverage rate or random seed comes from the simulator.
        observed = np.asarray(raw, dtype=np.int64).reshape(-1, WIDTH)
        seed = int(observed[:64, 3:9].sum()) % 2**32
        self.rng = np.random.default_rng(seed)
        self.tie = self.rng.random(self.n) * 1.0e-6
        self.scope = dict(
            delayed=int((lag > 0).sum()),
            grade=round(float(quality.mean()), 3),
            zones=int(self.layout["zone"].max()) + 1,
            groups=int(self.layout["group"].max()) + 1,
        )
        self.rebuild(data)
        self.initial_top = self.priority[:96].copy()
        self.history.append(
            dict(
                self.pending,
                stations=len(ids),
                reading=np.median(np.linalg.norm(signal, axis=2), axis=0).round(3).tolist(),
            )
        )
        self.status = "inspecting"

    def rebuild(self, data=None):
        if data is None:
            data = decode(self.payload[self.visible], self.mode)
        self.adjoint = self.method == "graph" and self.mode == "supply" and len(data[0]) < 0.14 * self.n
        self.score = project(self.mode, data, self.method)
        self.priority = np.argsort(-self.score + self.tie)
        self.updated += 1
        zone, group = self.layout["zone"], self.layout["group"]
        blind = np.bincount(zone[self.visible], minlength=self.scope["zones"]) == 0
        self.unseenZones = int(blind.sum())
        self.unseen = blind[zone]
        self.zonesSeen = set(np.flatnonzero(~blind))
        self.groupsSeen = set(np.unique(group[self.visible]))
        self.scope.update(activeZones=len(self.zonesSeen), activeGroups=len(self.groupsSeen))

    def visit(self, raw):
        if isinstance(raw, list) and any(type(v) is not int for v in raw):
            raise ValueError("Invalid field reading")
        r = np.asarray(raw)
        if (
            r.shape != (10 + WIDTH - 1,)
            or r.dtype.kind not in "iu"
            or np.max(np.abs(r.astype(float))) > 1e14
        ):
            raise ValueError("Invalid physical measurement")
        i = self.pending["site"]
        if self.pending["purpose"] == "audit":
            self.audited.add(i)
        self.fleet.complete(self.pending)
        if i not in self.cells:
            self.cells[i] = Confirmation(self.mode, i)
        cell = self.cells[i]
        if cell.n >= 3:
            raise RuntimeError("Visit limit exceeded")
        reading = r[:3] * 1.0e-6
        record = cell.update(reading, r[3:7] * 0.1, r[7:10] * 0.1)
        mobile = np.r_[i, r[10:]]
        decode(mobile, self.mode)
        self.payload[i] = mobile
        self.visible[i] = True
        z = self.layout["zone"][i]
        if z not in self.zonesSeen:
            self.zonesSeen.add(z)
            self.unseenZones -= 1
            self.unseen[self.layout["zone"] == z] = False
        self.groupsSeen.add(self.layout["group"][i])
        self.scope.update(activeZones=len(self.zonesSeen), activeGroups=len(self.groupsSeen))
        self.history.append(
            dict(
                self.pending,
                reading=reading.round(5).tolist(),
                probability=record["p"],
                verdict=record["verdict"],
            )
        )
        self.points = sorted(k for k, t in self.cells.items() if t.status == "positive")
        self.ambiguous = sorted(k for k, t in self.cells.items() if t.status == "ambiguous")
        if self.points and self.first is None:
            self.first = len(self.history) - 1
        self.budget = min(FIELD_LIMIT - 1, VISIT_BASE + 2 * len(self.points) + len(self.ambiguous))
        if len(self.history) - 1 in (8, 16, 32, 64, 96, 128, 160) and len(self.history) <= self.budget:
            self.rebuild()

    def propose(self):
        visits = len(self.history) - 1
        recheck = [i for i in self.ambiguous if self.cells[i].n < 3]
        if visits >= FIELD_LIMIT - 1 or (visits >= self.budget and not recheck):
            self.pending = None
            self.status = "partial" if self.points else "uncertain"
            if not self.compact:
                self.environment = rain_surface(self.mode, decode(self.payload[self.visible], self.mode))
            return
        if recheck:
            pool = recheck
            why = "repeat"
        elif visits in (6, 17) or (visits > 24 and visits % 12 == 7):
            # A stratified audit. Include disconnected, unseen networks and
            # low-scoring sites; neither the placement nor a null reading clears a zone.
            region = self.unseen if not self.audited else ~self.visible
            low = np.flatnonzero(region & ~self.visible)
            if not len(low):
                low = np.flatnonzero(~self.visible)
            pool = [int(self.rng.choice(low))]
            why = "audit"
        else:
            pool = []
            for i in self.priority:
                if int(i) not in self.cells:
                    pool.append(int(i))
                    if len(pool) == 5:
                        break
            why = "resolve"
        options = []
        for i in pool:
            value = float(self.score[i])
            # Utility is a ranking score, never a local Bayes factor.
            options.append((i, why, 0.0, 0.0, 0.1 + max(0.0, min(20.0, value))))
        self.pending = self.fleet.schedule(options)
        self.pending["rankScore"] = round(float(self.score[self.pending["site"]]), 5)
        # Repeatedly bypassing the highest-ranked station for cheap travel
        # would bias the policy. Every fifth move admits only the top target.
        if why == "resolve" and visits % 5 == 0:
            self.pending = self.fleet.schedule(options[:1])
            self.pending["rankScore"] = round(float(self.score[self.pending["site"]]), 5)

    def accept(self, raw):
        if not self.pending:
            raise ValueError("Investigation complete")
        if self.pending["site"] == -4:
            self.init(raw)
        else:
            self.visit(raw)
        self.propose()
        if not self.compact or not self.pending:
            return self.report()

    def report(self):
        visits = max(0, len(self.history) - 1)
        records = sorted(
            [c.record for c in self.cells.values()], key=lambda q: (not q["positive"], -q["p"], q["i"])
        )
        checked = len(records) - len(self.ambiguous)
        confidence = math.prod(r["p"] for r in records if r["positive"]) if self.points else 0.0
        return dict(
            status=self.status,
            pending=self.pending,
            steps=len(self.history),
            visits=visits,
            sweeps=int(self.online > 0),
            meters=self.online,
            channels=self.online * 3 + visits * 3,
            links=self.n,
            budget=FIELD_LIMIT,
            points=self.points,
            evidence=records,
            history=self.history,
            confidence=None,
            omitted=None,
            bounded=None,
            localConfidence=round(confidence, 7),
            profile="sparse",
            method=CORE if self.method == "graph" else self.method,
            checked=checked,
            ambiguous=len(self.ambiguous),
            unknown=self.n - checked,
            unvisited=self.n - len(records),
            unseenZones=self.unseenZones,
            audits=len(self.audited),
            evaluated=len(self.cells),
            fleet=self.fleet.report(),
            scope=dict(self.scope),
            visitBudget=self.budget,
            adjoint=self.adjoint,
            rankUpdates=self.updated,
            reverse=0,
            gates=0,
            protected=0,
            cost=round((self.online + visits) * 3 * COST_STATION + VISIT * visits, 2),
            seconds=((360 if self.drain else 1800) if self.online else 0) + visits * 12,
            env=self.environment.round(3).tolist() if self.environment is not None else None,
        )


def serve():
    a = Sparse(sys.argv[1])

    def emit(row):
        print(json.dumps(row, separators=(",", ":"), allow_nan=False), flush=True)

    emit(a.report())
    while a.pending:
        line = sys.stdin.buffer.readline(24 * 1024 * 1024)
        if not line:
            break
        emit(a.accept(json.loads(line)))


if __name__ == "__main__":
    serve()
