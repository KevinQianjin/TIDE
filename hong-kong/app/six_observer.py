"""Blind v6 control. All settings inferred from observations, never provided."""

import numpy as np
from city_meter import locate
from city_map import MAX_SITES
from observer import AXIS, WIDTH, LOCAL
from protocol import MAXIMUM_VISITS, unpack
from active_observer import MAX_MISS
from adaptive_meter import CERT_Z
from route_value import phi
from precision_gate import PrecisionGate
from autonomous import Autonomous, RoutedFleet, MobileCheck
from model_field import FIELD, unpack_field
from six_field import ACTIVE, panel
from six_priority import SixPriority, MAX_NEW
from selection import Selector
from six_probe import contrast, response, surcharge


class PulseGate(PrecisionGate):
    """Choose timing before dispatch. The legacy nominal protocol stands."""

    def __init__(self, mode, clock=4):
        self.clock = clock
        self.pulses = {}
        self.contrasts = {}
        self.extra_time = 0
        self.extra_cost = 0.0
        self.timed = 0
        super().__init__(mode)

    def choose(self, site):
        if self.clock == 0:
            return 0
        k = int(self.station[site])
        # The original partner exclusion is certified for its exact timing.
        if k in self.challenges and self.challenges[k][0] == site and not self.visits.get(site):
            return 0
        q = self.cells[k].info[site]
        if q["lo"] >= 4 and q["p"] >= 0.99:
            return 0
        if self.clock == 6:
            return 3 if self.visits.get(site) and self.factor == 2 else 2
        return self.clock

    def accept(self, raw):
        if not self.pending or not raw or self.pending["site"] < 0:
            return super().accept(raw)
        item = self.pending.copy()
        i = item["site"]
        code = self.choose(i)
        count = 10 if self.drain else 7
        if (
            not isinstance(raw, list)
            or len(raw) != count
            or any(type(v) is not int or abs(v) > 300000 for v in raw)
        ):
            raise ValueError("Invalid visit")
        y = unpack(raw[:3], 3)
        travel = np.array(raw[3:7], float) * 0.1
        cell = self.cells[int(self.station[i])]
        table = response(self.scale[i], AXIS, code)
        joint = np.repeat(table, WIDTH, axis=0) if cell.pair[0] == i else np.tile(table, (WIDTH, 1))
        cell.consume(i, y, LOCAL, joint)
        cell.revise()
        records = self.pulses.setdefault(i, [])
        records.append((code, y))
        self.contrasts[i] = contrast(
            self.scale[i], self.factor, records, self.scale.min() if self.factor == 1.0 else None
        )
        self.fleet.complete(item)
        self.first.setdefault(i, y)
        self.visits[i] = self.visits.get(i, 0) + 1
        self.trace.setdefault(i, []).append(locate(travel))
        if self.drain:
            rain = unpack(raw[7:], 3).mean().clip(0, 220)
            self.local.setdefault(i, []).append(float(rain) if rain >= 3.3 else 0.0)
        extra, cost = surcharge(code)
        self.extra_time += extra
        self.extra_cost += cost
        self.timed += int(code != 0)
        self.history.append(dict(item, reading=y.tolist(), clock=code))
        self.refresh()
        return self.report()

    def refresh(self):
        if not self.visits:
            return super().refresh()
        # No waivers under stress. Every member of a positive pair is
        # visited, including negative controls. Retain the original joint
        # and local thresholds, applied in estimated standard deviations.
        seen = set(self.visits)
        if seen:
            self.values(self.cells[int(self.station[self.history[-1]["site"]])])
        chosen, required, infos = set(), set(self.guard), {}
        prob = included = 1.0 - self.pruned
        rss, bad = self.rest_fit, False
        spared = set()
        for c in self.cells.values():
            chosen.update(c.chosen)
            infos.update(c.info)
            if c.chosen:
                required.update(c.pair)
                if self.factor == 1.0:
                    spared.update(self.certified(c))
            prob *= c.mass
            included *= c.incl
            rss += c.fit
            bad |= c.bad
        self.gate_ceil = len(self.gates) * 2 * phi(-CERT_Z) if self.factor == 1.0 else 0.0
        self.spared = spared
        required -= spared
        self.conf = float(np.clip(prob - self.gate_ceil, 0.0, 1.0))
        self.missed = float(np.clip(1.0 - included + self.gate_ceil, 0.0, 1.0))
        self.points = sorted(chosen)
        unconfirmed = chosen - seen
        negative = bool(chosen and not (seen - chosen))
        discordant = set()
        for i in seen:
            score, bound = self.contrasts[i]
            # Never resolve a weak positive from the joint pair alone.
            if i in chosen:
                if score < 4.75 or infos[i]["p"] < 0.999:
                    discordant.add(i)
            elif score > bound:
                discordant.add(i)
        dof = 3 * (self.channels + sum(self.visits.values()))
        bad |= rss > dof + 6 * np.sqrt(2 * dof) + 8
        self.pending = None
        ok = (
            self.conf >= 0.95
            and self.missed <= MAX_MISS
            and len(seen) >= self.minimum
            and not unconfirmed
            and not (required - seen)
            and not negative
            and not discordant
        )
        if bad or len(chosen) > MAX_SITES:
            self.status = "uncertain"
        elif ok:
            self.status = "located" if chosen else "clear"
        elif len(self.history) >= self.limit:
            self.status = "uncertain"
        else:
            possible = {i for i in discordant if self.visits[i] < MAXIMUM_VISITS}
            if discordant and not possible and not (required - seen):
                self.status = "uncertain"
            else:
                self.propose(infos, chosen, seen, unconfirmed, possible, required - seen, negative)
        self.present(infos, chosen, seen)

    def present(self, infos, chosen, seen):
        super().present(infos, chosen, seen)
        if self.visits:
            # A tentative posterior is not a positive direct finding.
            for row in self.hot:
                if row.get("positive") and row["visits"]:
                    i = row["i"]
                    if self.contrasts[i][0] < 4.75 or infos[i]["p"] < 0.999:
                        row["positive"] = False
                        row.pop("point", None)
                        row["pendingProof"] = True


class Investigator(Autonomous):
    """A single runtime policy. Only the offline study can pin an ablation."""

    def __init__(self, mode, *, clock=4, strategy="auto", active=True, branch=None):
        self.controlled = active
        self.branch = branch
        self.use_pulse = False
        self.timed_mobile = 0
        self.masses = {}
        self.base = PulseGate(mode, clock)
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
        req = self.pending
        if not raw or not req:
            return super().accept(raw)
        site = req["site"]
        if site == FIELD and self.use_pulse:
            if self.steps >= self.budget or self.fieldSteps:
                raise ValueError("Duplicate or late test")
            obs = unpack_field(self.mode, self.targets, raw)
            self.selector.field(obs)
            self.field = SixPriority(self.selector, obs, self.branch)
            self.base.fleet.field = self.field
            self.steps += 1
            self.fieldSteps += 1
            self.last = dict(req, site=ACTIVE, reading=obs[3].mean((0, 1)).round(3).tolist())
            self.base.limit = self.budget - self.fieldSteps
            self.pending = self.base.pending
            return self.report()
        if self.active is not None and self.use_pulse:
            if site != self.active or self.selector.live[site]:
                raise ValueError("Unexpected mobile station")
            if site not in self.mobile:
                cell = MobileCheck(
                    self.mode, site, self.base.scale[site], self.base.mid[site], self.base.factor
                )
                # All mobile repeats at a site share one clock, so that the
                # original matched-filter and independent veto apply directly.
                cell.predicted = response(self.base.scale[site], AXIS, 4) / self.base.factor
                self.mobile[site] = cell
            self.timed_mobile += 1
        row = super().accept(raw)
        if site == -1 and self.controlled and self.targets and self.selector.masked:
            self.use_pulse = True
            if self.mode == "drain":
                self.targets = panel(self.selector.live, self.selector.z, len(self.targets))
            return self.report()
        return row

    def dispatch(self):
        if self.use_pulse:
            self.field.excluded = set(self.mobile)
            if len(self.mobile) >= MAX_NEW and not any(
                s.verdict == "repeat" for s in self.mobile.values()
            ):
                self.field.listed = np.empty(0, dtype=int)
                self.field.lead = []
                self.active = self.pending = None
                return
        super().dispatch()

    def observed_count(self):
        """Conditional count on retained responding pairs and confirmed mobile sites.

        A pair contributes its joint mass on 0, 1 or 2 faults. The model
        cannot turn lack of telemetry into a negative observation.
        """
        base = self.base
        if not base.cells or base.rounds < 2 or base.pruned > 0.005:
            return None
        dist = np.array([1.0])
        for k, cell in base.cells.items():
            cached = self.masses.get(k)
            if cached is None or cached[0] is not cell.b:
                w = cell.b.posterior().reshape(WIDTH, WIDTH)
                mass = np.array([w[0, 0], w[0, 1:].sum() + w[1:, 0].sum(), w[1:, 1:].sum()])
                self.masses[k] = (cell.b, mass)
            dist = np.convolve(dist, self.masses[k][1])
        if not np.isfinite(dist).all() or dist.sum() <= 0.0:
            return None
        fixed = sum(c.verdict == "confirmed" for c in self.mobile.values())
        cdf = np.cumsum(dist / dist.sum())
        return dict(
            low=int(np.searchsorted(cdf, 0.05)) + fixed,
            high=int(np.searchsorted(cdf, 0.95)) + fixed,
            centre=int(np.argmax(dist)) + fixed,
            excluded=round(float(base.pruned), 9),
            scope="responding-plus-confirmed" if self.selector.masked else "responding",
        )

    def report(self):
        row = super().report()
        if self.pending and self.use_pulse:
            if self.pending["site"] == FIELD:
                row["pending"] = dict(self.pending, site=ACTIVE, purpose="telemetry")
            if self.active is not None:
                row["ask"] = [4]
                row["priority"] = round(float(self.field.prob[self.active]), 6)
        if self.pending and self.pending["site"] >= 0 and self.active is None:
            code = self.base.choose(self.pending["site"])
            if code:
                row["ask"] = [code]
        if row.get("pending") and row["pending"]["site"] >= 0:
            row["pending"] = dict(row["pending"], clock=(row.get("ask") or [0])[0])
        row["seconds"] += self.base.extra_time
        row["cost"] = round(row["cost"] + self.base.extra_cost, 2)
        row["selection"].update(
            generation=6,
            belief=self.observed_count(),
            confirmed=len(self.supported()),
            blindLinks=max(
                0,
                int(row.get("unknown") or 0)
                - sum(c.verdict in ("confirmed", "negative") for c in self.mobile.values()),
            ),
            timed=self.base.timed + self.timed_mobile,
            extraTime=self.base.extra_time,
            extraCost=round(self.base.extra_cost, 2),
        )
        return row
