"""Measurement-only Adaptive World Model. No plant, case, solver, API or grade imports."""

import sys
import json
import math
import numpy as np
from observer import AXIS, GLOBAL, WIDTH
from protocol import height, unpack, PAIRED_SIGMA, LOCAL_SIGMA, MAXIMUM_VISITS
from city_meter import direct, COST_STATION
from city_map import degrees, MAX_SITES
from city_observer import Analyst, screen, PROTECT, forecast_packet
from adaptive_meter import challenge, rough_scan, CERT_Z
from adaptive_meter import revisit
from route_value import decision_value, Fleet, VISIT, phi

MAX_MISS = 0.005
WEAK_RISK = 0.00012


def exclusion(scale, main, other, reading, coeff, y):
    """Only after observing the suspected branch LOCALLY can a partner be
    certified. Both one-sided tests include worst-direction rounding error.
    Selection of the branch must precede the two independent observations.
    """
    axis = direct(scale[main], 1.0)
    axis /= np.linalg.norm(axis)
    support = direct(scale[main], AXIS) @ axis
    boundary = (reading - 0.05) @ axis - CERT_Z * LOCAL_SIGMA
    low = int(np.searchsorted(support, boundary))
    if low >= WIDTH:
        return False
    least = height(coeff[0] * low + coeff[1], 1.0)
    z = (least - y - 0.05) @ (least / np.linalg.norm(least)) / PAIRED_SIGMA
    return bool(z >= CERT_Z)


class Active(Analyst):
    def __init__(self, mode, profile="adaptive", compact=False):
        super().__init__(mode)
        if profile not in ("adaptive", "selective"):
            raise ValueError("Unknown adaptive protocol")
        self.profile = profile
        self.compact = compact  # omit presentation during batch scoring only
        self.scope = {}
        self.selected = np.array([], int)
        self.gates = {}
        self.challenges = {}
        self.first = {}
        self.spared = set()
        self.guard = set()
        self.channels = 0
        self.rounds = 0
        self.fleet = Fleet(self.mid)
        self.watch = set()
        self.pruned = 1.0
        self.gate_ceil = 0.0
        self.extra = 0
        self.minimum = 2
        # Uniform lower bound on the matched local response of a 1% fault.
        # Allocate a one-sided 4.95-sigma guard to the first negative read.
        # All subsequent checks retain the original 3-sigma veto.
        self.weak_unit = float(np.linalg.norm(direct(float(self.scale.min()), 1.0)) / LOCAL_SIGMA)
        self.rounding = math.sqrt(3) * 0.05 / LOCAL_SIGMA

    def send(self):
        return None if self.compact else self.report()

    def accept(self, raw):
        if self.pending is None:
            raise ValueError("Completed")
        site = self.pending["site"]
        if site >= 0:
            self.first.setdefault(site, unpack(raw[:3], 3))
            self.fleet.complete(self.pending)
            return super().accept(raw)
        size = {-1: self.k, -2: len(self.selected), -3: len(self.gates)}[site] * 3
        size += self.envsize if site == -1 else 0
        # Bulk workers can pass exactly the same quantized integer observations
        # in arrays. IPC always uses flat, fixed-width JSON integer arrays.
        if self.compact and isinstance(raw, np.ndarray):
            if raw.dtype.kind != "i" or raw.shape != (size,) or raw.min() < -10000 or raw.max() > 10000:
                raise ValueError("Invalid observation")
            data = raw.astype(float) / 10
        else:
            data = unpack(raw, size)
        y = data[(self.envsize if site == -1 else 0) :].reshape(-1, 3)
        self.history.append(dict(self.pending, stations=len(y), reading=y.mean(0).round(2).tolist()))
        self.channels += len(y)
        self.rounds += 1
        self.pending = None
        if site == -1:
            if self.drain:
                env = data[: self.envsize].reshape(3, -1).mean(0).clip(0, 220)
                env[env < 3.3] = 0.0
                self.env = env
            else:
                mean = data[:3].mean()
                self.env = np.array([min((88, 100, 112), key=lambda x: abs(x - mean))], float)
            self.signal[:, 0] = y
            self.selected, self.bounds, self.null, r, self.scope = rough_scan(self.mode, y)
            hot = np.flatnonzero(r > 4.8)
            hot = hot[np.argsort(-r[hot])][: self.limit]
            self.hot = [
                dict(
                    pair=[int(v) for v in self.pairs[k] if v >= 0],
                    signal=round(float(r[k]), 1),
                    reading=y[k].tolist(),
                )
                for k in hot
            ]
            self.pending = dict(site=-2, purpose="reverse", gain=0.0, stations=len(self.selected))
        elif site == -2:
            ix = self.selected
            self.signal[ix, 1] = y
            risk, null = screen(self.coeff[ix], self.signal[ix])
            self.bounds[ix] = risk
            self.null[ix] = null
            self.hot = []
            suspect = revisit(self.mode, ix, self.signal[ix])
            if self.profile == "adaptive":
                self.watch = set(map(int, ix[suspect]))
            keep = np.flatnonzero((risk >= PROTECT) | (suspect if self.profile == "adaptive" else False))
            if len(keep) > 2 * MAX_SITES + 64:
                self.status = "uncertain"
                return self.send()
            # Extra controls must have both observations. No fabricated
            # zero values for selectively unmeasured reverse channels.
            ns = min(len(ix), len(keep) + 2)
            best = np.argpartition(risk, -ns)[-ns:]
            for k in np.sort(ix[np.union1d(keep, best)]):
                self.open_pair(int(k))
            mask = np.ones(self.k, bool)
            mask[list(self.cells)] = False
            self.pruned = float(min(1.0, self.bounds[mask].sum()))
            self.rest_fit = float(self.null[mask].sum())
            self.guard = {
                i for c in self.cells.values() for i, q in c.info.items() if q["p"] >= WEAK_RISK
            }
            for c in self.cells.values():
                self.values(c)
                if c.idx in self.watch and (c.chosen or len(c.pair) == 1):
                    self.guard.update(c.pair)
            self.plan_gates()
            if not self.pending:
                self.refresh()
        elif site == -3:
            for (k, dominant), value in zip(self.gates.items(), y):
                c = self.cells[k]
                coeff = challenge(self.scale, c.pair, dominant)
                table = height(AXIS[:, None, None] * coeff[0] + AXIS[None, :, None] * coeff[1], 1.0)
                c.consume(-3, value, GLOBAL, table.reshape(-1, 3))
                c.revise()
                self.values(c)
                if dominant == 2:
                    # A weak station supporting neither candidate receives a
                    # single unthrottled pair test, paid for and independent.
                    predict = height(coeff, 1.0)
                    axis = predict.sum(0)
                    axis /= np.linalg.norm(axis)
                    safe = (predict @ axis).min() - (value + 0.05) @ axis >= CERT_Z * PAIRED_SIGMA
                    if not safe or c.chosen or max(t["p"] for t in c.info.values()) >= 1e-6:
                        self.guard.update(c.pair)
                    continue
                self.challenges[k] = (
                    c.pair[dominant],
                    c.pair[1 - dominant],
                    value,
                    coeff[[dominant, 1 - dominant]],
                )
            self.refresh()
        return self.send()

    def values(self, c):
        posterior = c.b.posterior().reshape(WIDTH, WIDTH)
        for j, i in enumerate(c.pair):
            c.info[i]["value"] = decision_value(posterior.sum(1 - j), self.scale[i])

    def plan_gates(self):
        positives = sum(len(c.chosen) for c in self.cells.values())
        if self.profile != "adaptive" or positives > MAX_SITES:
            return
        net = 0.0
        for k, c in self.cells.items():
            if not c.chosen and k in self.watch and len(c.pair) == 2:
                self.gates[k] = 2
                self.extra += 1
                continue
            if positives < 2 or len(c.pair) != 2 or len(c.chosen) != 1 or c.bad:
                continue
            j = c.pair.index(next(iter(c.chosen)))
            partner = c.info[c.pair[1 - j]]
            if partner["p"] > 0.20:
                continue
            main = c.info[c.pair[j]]
            dose = challenge(self.scale, c.pair, j)
            upper = main["mu"] * dose[j]
            # Predict how often an independent timed gate can replace a visit.
            # The gate costs 3.6 per station, a site visit costs 4.6.
            head = height(upper + dose[1 - j], 1.0)
            baseline = height(upper, 1.0)
            rate = (head - baseline) @ (head / np.linalg.norm(head)) / PAIRED_SIGMA
            benefit = (1 - partner["p"]) * phi(rate - CERT_Z - 0.28) * VISIT - COST_STATION
            if benefit > 0:
                self.gates[k] = j
                net += benefit
        if self.gates:
            self.pending = dict(
                site=-3, purpose="gate", gain=0.0, stations=len(self.gates), value=round(net, 4)
            )
            self.status = "survey"
            self.hot = [
                dict(
                    pair=list(self.cells[k].pair),
                    signal=round(float(np.linalg.norm(self.signal[k]) / PAIRED_SIGMA), 1),
                    reading=self.signal[k, 1].tolist(),
                )
                for k in self.gates
            ]

    def certified(self, c):
        k = c.idx
        if k not in self.challenges or not c.chosen:
            return set()
        main, other, value, coeff = self.challenges[k]
        if main not in self.first or c.chosen != {main} or other in self.visits:
            return set()
        if c.info[other]["p"] >= 1e-6:
            return set()
        if not exclusion(self.scale, main, other, self.first[main], coeff, value):
            return set()
        return {other}

    def refresh(self):
        seen = set(self.visits)
        if seen:
            c = self.cells[int(self.station[self.history[-1]["site"]])]
            self.values(c)
        chosen = set()
        infos = {}
        rss = self.rest_fit
        bad = False
        prob = included = 1.0 - self.pruned
        required = set()
        spared = set()
        for c in self.cells.values():
            chosen.update(c.chosen)
            infos.update(c.info)
            prob *= c.mass
            included *= c.incl
            rss += c.fit
            bad |= c.bad
            if c.chosen:
                required.update(c.pair)
                spared.update(self.certified(c))
        # Union cost for any optional negative confirmations. The extra
        # allowance is charged even if the posterior already favours absence.
        self.gate_ceil = len(self.gates) * 2 * phi(-CERT_Z)
        self.spared = spared
        self.conf = float(np.clip(prob - self.gate_ceil, 0.0, 1.0))
        self.missed = float(np.clip(1.0 - included + self.gate_ceil, 0.0, 1.0))
        self.points = sorted(chosen)
        unconfirmed = chosen - seen
        other = (required | self.guard) - seen - spared
        negative = bool(chosen and not (seen - chosen))
        discordant = set()
        for i in seen - chosen:
            root = math.sqrt(self.visits[i])
            threshold = min(3.0, (self.weak_unit - self.rounding) * root - 4.95)
            if self.check_sum[i] / root > threshold:
                discordant.add(i)
        exhausted = any(self.visits[i] >= MAXIMUM_VISITS for i in discordant)
        dof = 3 * (self.channels + sum(self.visits.values()))
        bad |= rss > dof + 6 * math.sqrt(2 * dof) + 8
        self.pending = None
        ok = (
            self.conf >= 0.95
            and self.missed <= MAX_MISS
            and not unconfirmed
            and len(seen) >= self.minimum
            and not other
            and not negative
            and not discordant
        )
        if bad or exhausted or len(chosen) > MAX_SITES:
            self.status = "uncertain"
        elif ok:
            self.status = "located" if chosen else "clear"
        elif len(self.history) >= self.limit:
            self.status = "uncertain"
        else:
            self.propose(infos, chosen, seen, unconfirmed, discordant, other, negative)
        if not self.compact or self.pending is None:
            self.present(infos, chosen, seen)

    def propose(self, infos, chosen, seen, unconfirmed, discordant, other, negative):
        available = {i for i in infos if self.visits.get(i, 0) < MAXIMUM_VISITS}
        # Hard evidence constraints precede optimisation. Never discard an
        # unresolved site because a trip is expensive.
        need = unconfirmed | discordant
        for i in other:
            c = self.cells[self.station[i]]
            if not c.chosen or c.chosen <= seen or c.idx not in self.gates:
                need.add(i)
        reasons = {}
        for i in need:
            reasons[i] = "repeat" if i in discordant else "confirm" if i in unconfirmed else "control"
        if not need:
            if negative or len(seen) < self.minimum:
                need = available - seen - chosen
                reasons.update({i: "control" for i in need})
            else:
                # Once mandatory work is done, a route near a confirmed
                # severe fault cannot displace a genuinely ambiguous pair.
                risk = {
                    i: max(infos[i]["value"], min(infos[i]["p"], 1 - infos[i]["p"])) for i in available
                }
                high = max(risk.values(), default=0.0)
                need = {i for i, q in risk.items() if q > 0 and q >= high * 0.20}
                reasons.update({i: ("repeat" if i in seen else "resolve") for i in need})
        candidates = []
        for i in sorted(need & available):
            q = infos[i]
            # Latency exposes the network to ongoing losses until confirmation.
            exposure = q["p"] * q["mu"] * 0.18 if i in unconfirmed else 0.0
            candidates.append((i, reasons[i], q["value"], q["gain"], exposure))
        if not candidates:
            self.status = "uncertain"
            return
        self.pending = self.fleet.schedule(candidates)
        self.status = "inspecting"

    def present(self, infos, chosen, seen):
        self.hot = []
        for i in sorted(infos, key=lambda i: (-infos[i]["p"], i)):
            q = infos[i]
            if i not in seen and q["p"] < WEAK_RISK:
                continue
            row = dict(
                q,
                p=round(q["p"], 7),
                value=round(q["value"], 6),
                visits=self.visits.get(i, 0),
                positive=i in chosen,
            )
            if i in chosen and i in seen:
                d = np.mean(self.trace[i], axis=0)
                xy = self.mid[i] + d * (1.0 + 0.015 / max(1.0, row["mu"]))
                row["point"] = np.round(degrees(xy), 7).tolist()
                if self.drain:
                    row["rain"] = round(float(np.mean(self.local[i])), 2)
            self.hot.append(row)

    def report(self):
        if self.compact and self.pending:
            return None
        # Avoid constructing and serialising a weather packet in batch grading.
        weather = self.env
        if self.compact:
            self.env = None
        row = super().report()
        self.env = weather
        nxt = self.pending["site"] if self.pending else None
        if nxt == -2:
            row["ask"] = self.selected.tolist()
        if nxt == -3:
            row["ask"] = [[k, j] for k, j in self.gates.items()]
        row.update(
            profile=self.profile,
            channels=self.channels,
            sweeps=self.rounds,
            cost=round(self.channels * COST_STATION + sum(self.visits.values()) * VISIT, 2),
            seconds=10 * self.rounds + sum(self.visits.values()) * 12,
            scope=self.scope,
            reverse=len(self.selected) if self.rounds >= 2 else 0,
            gates=len(self.gates) if self.rounds >= 3 else 0,
            protected=len(self.spared),
            gateRisk=round(self.gate_ceil, 10),
            sentinels=self.extra,
            fleet=self.fleet.report(),
        )
        return row


def serve():
    engine = Active(sys.argv[1], sys.argv[2])

    def output(row):
        if engine.drain and row.get("pending") is None:
            row = forecast_packet(row, engine.mid)
        print(json.dumps(row, separators=(",", ":"), allow_nan=False), flush=True)

    output(engine.report())
    while engine.pending:
        line = sys.stdin.buffer.readline(12 * 1024 * 1024)
        if not line:
            break
        output(engine.accept(json.loads(line)))


if __name__ == "__main__":
    serve()
