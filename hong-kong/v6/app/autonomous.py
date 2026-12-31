"""One observation-driven policy for the HK challenge. No judge imports."""

import math
import numpy as np
from bbx.belief import ExactBelief
from bbx.contracts import Observation
from city_map import degrees, MAX_SITES
from city_meter import direct, locate, COST_STATION
from city_observer import PRIOR
from field_priority import FieldPriority
from model_field import FIELD, unpack_field
from observer import AXIS, LOCAL
from protocol import LOCAL_SIGMA, MAXIMUM_VISITS, unpack
from route_value import Fleet, VISIT, decision_value
from selection import Selector, MOBILE_LIMIT
from sparse_observer import STATES
from precision_gate import PrecisionGate


class MobileCheck:
    """A previously unsensed location starts with a fixed prior.

    Neither a graph score nor an inverse-model amplitude is a measurement.
    Only independent, paid local tests enter this ExactBelief.
    """

    def __init__(self, mode, i, scale, mid, noise):
        self.i, self.mode, self.mid = i, mode, mid
        self.predicted = direct(scale, AXIS) / noise
        self.posterior = ExactBelief(STATES, self.predict, np.log(PRIOR))
        self.noise = noise
        self.scale = scale
        self.count = 0
        self.total = 0.0
        self.rss = np.zeros(len(STATES))
        self.offsets = []
        self.rain = []
        self.record = {}
        self.verdict = "repeat"

    def predict(self, worlds, probes):
        if worlds is not STATES or probes != [self.i]:
            raise ValueError("Invalid local probe")
        return self.predicted[:, None, :]

    def sample(self, packet):
        if len(packet) != (10 if self.mode == "drain" else 7) or self.count >= MAXIMUM_VISITS:
            raise ValueError("Unexpected mobile packet")
        observed = unpack(packet[:3], 3) / self.noise
        self.posterior = self.posterior.update(self.i, Observation(*observed), LOCAL)
        self.rss += np.sum(((self.predicted - observed) / LOCAL_SIGMA) ** 2, axis=1)
        self.offsets.append(locate(np.asarray(packet[3:7], float) * 0.1))
        if self.mode == "drain":
            self.rain.append(float(np.mean(unpack(packet[7:], 3))))
        self.count += 1
        w = self.posterior.posterior()
        p = float(np.clip(w[1:].sum(), 0, 1))
        cond = w[1:] / max(p, 1e-210)
        mu = float(cond @ AXIS[1:])
        cdf = np.cumsum(cond)
        pattern = self.predicted[1]
        unit = np.linalg.norm(pattern)
        self.total += float(observed @ pattern / (unit * LOCAL_SIGMA))
        z = self.total / math.sqrt(self.count)
        weak = (unit - 0.05 * math.sqrt(3) / self.noise) * math.sqrt(self.count) / LOCAL_SIGMA
        valid = float(self.rss.min()) <= 87
        if valid and p >= 0.999 and z >= 4.75:
            self.verdict = "confirmed"
        elif valid and p < 0.0005 and z <= min(3.0, weak - 4.95):
            self.verdict = "negative"
        elif self.count >= MAXIMUM_VISITS:
            self.verdict = "ambiguous"
        else:
            self.verdict = "repeat"
        yes = self.verdict == "confirmed"
        self.record = dict(
            i=int(self.i),
            p=round(p, 8),
            mu=round(mu, 2),
            lo=int(min(100, np.searchsorted(cdf, 0.05) + 1)),
            hi=int(min(100, np.searchsorted(cdf, 0.95) + 1)),
            positive=yes,
            visits=self.count,
            verdict=self.verdict,
            z=round(z, 5),
            value=round(decision_value(w, self.scale), 6),
            gain=0.0,
            mobile=True,
        )
        if yes:
            xy = self.mid + np.mean(self.offsets, axis=0) * (1.0 + 0.015 / max(1.0, mu))
            self.record["point"] = degrees(xy).round(7).tolist()
            if self.rain:
                self.record["rain"] = round(float(np.mean(self.rain)), 2)
        return self.record


class RoutedFleet(Fleet):
    """The original mandatory checks always go first, with the original vetoes."""

    def __init__(self, mid, selector):
        super().__init__(mid)
        self.selector = selector
        self.field = None

    def schedule(self, options):
        if self.field is not None and len(options) > 1 and options[0][1] != "mobile":
            revised = []
            for i, purpose, voi, gain, exposure in options:
                name = self.selector.current(i)
                weight = {"adaptive": 0.0, "hybrid": 0.55, "graph": 1.0, "search": 0.16}.get(
                    name, 0.0
                )
                # Bounded priority between already eligible jobs only.
                bump = weight * float(np.clip((self.field.raw[i] + 9.0) / 3.0, 0.0, 6.0))
                revised.append((i, purpose, voi, gain, exposure + bump))
            options = revised
        return super().schedule(options)


class Autonomous:
    """The standard paired protocol plus a paid, capability-gated field scan.

    The worker takes one integer packet at a time. The public evaluation
    harness may pin a ranking ablation. No UI or worker argument selects it.
    """

    def __init__(self, mode, strategy="auto"):
        self.base = PrecisionGate(mode)
        self.mode = mode
        self.selector = Selector(mode, self.base.station, strategy)
        self.base.fleet = RoutedFleet(self.base.mid, self.selector)
        self.pending = self.base.pending
        self.field = None
        self.targets = []
        self.mobile = {}
        self.steps = 0
        self.active = None
        self.last = None
        self.row = self.base.report()
        self.status = None
        self.budget = self.base.limit
        self.interrupted = False
        self.mobileCount = 0
        self.fieldSteps = 0
        self.refreshes = 0

    def accept(self, raw):
        if self.pending is None:
            raise ValueError("Observer stopped")
        req = self.pending
        site = req["site"]
        if not raw:
            self.interrupted = True
            self.pending = None
            self.active = None
            self.selector.reason = "interrupted" if self.steps else "empty"
            self.status = "uncertain"
            return self.report()
        if self.steps >= self.budget:
            raise ValueError("Budget exceeded")
        self.steps += 1
        if site == FIELD:
            obs = unpack_field(self.mode, self.targets, raw)
            self.selector.field(obs)
            self.field = FieldPriority(self.selector, obs)
            self.base.fleet.field = self.field
            self.fieldSteps += 1
            self.last = dict(req, reading=obs[3].mean((0, 1)).round(3).tolist())
            self.base.limit = self.budget - self.fieldSteps
            self.pending = self.base.pending
        elif self.active is not None:
            if site != self.active:
                raise ValueError("Unexpected confirmation")
            self.base.fleet.complete(req)
            if site not in self.mobile:
                if self.selector.live[site]:
                    raise ValueError("Existing paired coverage")
                self.mobile[site] = MobileCheck(
                    self.mode, site, self.base.scale[site], self.base.mid[site], self.base.factor
                )
            cell = self.mobile[site]
            cell.sample(raw)
            self.mobileCount += 1
            self.selector.attempted = self.mobileCount
            self.last = dict(req, reading=unpack(raw[:3], 3).tolist())
            self.selector.reassign(site, cell.verdict, "mobile")
            self.active = None
            self.pending = None
            # Re-estimate the residual after new positive evidence only.
            if cell.verdict == "confirmed" and self.refreshes < 6:
                self.recompute()
            self.dispatch()
        else:
            self.row = self.base.accept(raw)
            self.last = self.base.history[-1]
            self.pending = self.base.pending
            if site == -1:
                ids = self.base.online
                if ids is None:
                    ids = np.arange(self.base.k)
                self.targets = self.selector.scan(ids, self.base.signal[ids, 0])
                if self.targets and not self.selector.masked:
                    # With no blind spots, use only observed outliers plus
                    # a short control sample to cross-check a noisy sweep.
                    signals = self.selector.z
                    hot = np.flatnonzero(signals > 4.8)
                    hot = hot[np.lexsort((hot, -signals[hot]))[:96]]
                    control = np.asarray(self.targets)[
                        np.linspace(0, len(self.targets) - 1, 8, dtype=int)
                    ]
                    self.targets = np.union1d(hot, control).tolist()
                if self.targets:
                    self.pending = dict(
                        site=FIELD, purpose="telemetry", gain=0.0, stations=len(self.targets)
                    )
            elif site >= 0 and self.field:
                next_step = self.pending or {}
                if next_step.get("purpose") == "repeat":
                    self.selector.reassign(next_step["site"], "repeat", "confirm")
                elif site in self.row["points"]:
                    self.selector.reassign(site, "confirmed", "confirm")
            if self.pending is None and self.field and self.row.get("unknown"):
                self.recompute()
                self.dispatch()
        if self.steps >= self.budget and self.pending:
            self.pending = None
            self.active = None
            self.status = "uncertain"
        return self.report()

    def supported(self):
        out = {
            r["i"]: r["mu"]
            for r in self.row["evidence"]
            if r.get("visits") and r.get("positive") and r.get("point")
        }
        out.update({i: c.record["mu"] for i, c in self.mobile.items() if c.verdict == "confirmed"})
        return out

    def recompute(self):
        self.field.refresh(self.supported(), set(self.mobile))
        self.refreshes += 1

    def dispatch(self):
        self.pending = None
        self.active = None
        if (
            self.steps >= self.budget
            or self.mobileCount >= MOBILE_LIMIT
            or len(self.supported()) >= MAX_SITES
        ):
            return
        # Repeat ambiguous direct readings before adding another target.
        options = [
            (i, "repeat", c.record["value"], 0.0, 0.0)
            for i, c in self.mobile.items()
            if c.verdict == "repeat" and c.count < MAXIMUM_VISITS
        ]
        if not options:
            self.field.reweight()
            sites = [int(i) for i in self.field.listed if i not in self.mobile]
            if not sites:
                return
            ranked = sorted(sites, key=lambda i: (-self.field.score[i], i))
            peak = self.field.score[ranked[0]]
            for i in ranked[:8]:
                utility = float(self.field.score[i])
                if utility + 0.065 < peak:
                    break
                # Planning value from a new direct test at the common prior.
                # The ranking score only narrows the candidate set.
                voi = decision_value(PRIOR, self.base.scale[i])
                priority = 2.0 * math.exp(utility - peak)
                options.append((i, "mobile", voi, 0.0, priority))
        if not options:
            return
        self.pending = self.base.fleet.schedule(options)
        self.active = self.pending["site"]

    def report(self):
        row = dict(self.row)
        row.pop("env", None)
        row.pop("history", None)
        row.pop("ask", None)
        row.pop("pendingP", None)
        row["last"] = self.last
        row["pending"] = self.pending
        row["steps"] = self.steps
        row["budget"] = self.budget
        row["fleet"] = self.base.fleet.report()
        i = self.pending["site"] if self.pending else None
        if i == FIELD:
            row["ask"] = self.targets
        elif i is not None and i < 0 and "ask" in self.row:
            row["ask"] = self.row["ask"]
        if i is not None and i >= 0:
            if self.active is not None:
                p = self.mobile[i].record["p"] if i in self.mobile else float(PRIOR[1:].sum())
            else:
                p = self.base.cells[int(self.base.station[i])].info[i]["p"]
            row["pendingP"] = round(float(p), 10)
            if self.active is not None and self.pending["purpose"] == "mobile":
                row["priority"] = round(float(self.field.score[i]), 5)
        if self.field:
            row["channels"] += self.selector.fieldRows
            row["sweeps"] += self.fieldSteps
            row["cost"] = round(
                row["cost"] + self.selector.fieldRows * COST_STATION + self.mobileCount * VISIT, 2
            )
            row["seconds"] += self.fieldSteps * 360 + 12 * self.mobileCount
        if self.mobile:
            added = [c.record for c in self.mobile.values()]
            row["visits"] += self.mobileCount
            row["points"] = sorted(row["points"] + [r["i"] for r in added if r["positive"]])
            row["evidence"] = sorted(row["evidence"] + added, key=lambda r: (-r["p"], r["i"]))
            row["ambiguous"] = [
                i for i, c in self.mobile.items() if c.verdict in ("ambiguous", "repeat")
            ]
            if not self.pending:
                row["status"] = "partial" if self.supported() else "uncertain"
        if self.active is not None:
            row["status"] = "inspecting"
        if self.status:
            row["status"] = self.status
        # Retain unknown coverage throughout, even if all sites later match.
        if self.interrupted:
            row.setdefault("available", 0)
            row.setdefault("unknown", self.base.n)
            row.update(confidence=None, omitted=None, interrupted=True, last=None)
        if row.get("unknown"):
            row.update(confidence=None, omitted=None)
        route = i if i is not None and i >= 0 else (self.last or {}).get("site")
        snapshot = self.selector.report(route)
        snapshot.update(repeatBatches=self.base.additional, repeatStations=self.base.retested)
        if self.field:
            snapshot.update(self.field.billing())
            snapshot.update(
                added=sum(c.verdict == "confirmed" for c in self.mobile.values()),
                checked=len(self.mobile),
                refreshes=self.refreshes,
            )
        row["selection"] = snapshot
        row["method"] = snapshot["method"]
        return row
