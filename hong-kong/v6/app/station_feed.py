"""Standard inspection. Infer coverage from received measurements only.

An interrupted stream is empty. A complete stream has its legacy wire shape.
A partial batch has a reserved tag, strictly ordered public station IDs, then
environment and discharge samples from precisely those stations. No outage
seed, percentage, scenario ID or missing readings enter the observer.
"""

import json
import sys
import numpy as np
from active_observer import Active, WEAK_RISK, MAX_MISS
from city_meter import direct
from observer import AXIS, GLOBAL
from city_observer import Cell
from city_map import MAX_SITES
from adaptive_meter import challenge
from protocol import height, unpack, LOCAL_SIGMA, MAXIMUM_VISITS
from adaptive_meter import graph, norms, PAIR_UNIT, REMAINDER, SKIP_LIMIT
from city_observer import forecast_packet
from protocol import PAIRED_SIGMA

MASKED = -10001  # outside the permitted range of a survey sample


def sizes(mode, k, raw):
    """Return number of stations, offset of data, number of gauge samples."""
    drain = mode == "drain"
    if raw and raw[0] == MASKED:
        count, rem = divmod(len(raw) - (1 if drain else 4), 10 if drain else 4)
        if rem or not 0 < count < k or (count * 100 + k // 2) // k not in range(1, 100):
            raise ValueError("Invalid station batch")
        pct = (count * 100 + k // 2) // k
        if count != (k * pct + 50) // 100:
            raise ValueError("Unexpected station population")
        return count, 1 + count, 6 * count if drain else 3
    return k, 0, 6 * k if drain else 3


def split(mode, k, raw):
    m, offset, env = sizes(mode, k, raw)
    if (
        not isinstance(raw, list)
        or len(raw) != offset + env + 3 * m
        or any(type(x) is not int for x in raw)
    ):
        raise ValueError("Malformed survey")
    stream = np.asarray(raw, dtype=np.int64)
    ids = stream[1:offset] if offset else np.arange(k)
    if ids[0] < 0 or ids[-1] >= k or not (np.diff(ids) > 0).all():
        raise ValueError("Invalid station IDs")
    numeric = stream[offset:]
    if numeric.min() < -10000 or numeric.max() > 10000:
        raise ValueError("Invalid observation")
    if mode == "drain" and ((numeric[:env] < 0).any() or (numeric[:env] > 2200).any()):
        raise ValueError("Invalid rain gauge")
    return ids, numeric[:env].reshape(3, -1) / 10.0, numeric[env:].reshape(m, 3) / 10.0


def screen_online(mode, pair, ids, raw):
    """Use the same conservative guards as the full model, on observed IDs only.
    All reductions are over active rows. The union bound is *conditional* on
    this subset; it is never exposed as a bound for the whole network.
    """
    direction, floor, a, b = norms(mode)
    y = raw / PAIRED_SIGMA
    r = np.linalg.norm(y.clip(0), axis=1)
    project = np.einsum("ij,ij->i", direction[ids], y)
    chosen = (r >= 2.03) | (project >= floor[ids])

    def odds(s):
        return np.exp(np.minimum(70, 0.5 * (r * r - np.maximum(0, s[ids] - r) ** 2)))

    alt = 2 * PAIR_UNIT * odds(a) + REMAINDER * odds(b)
    prob = alt / (1 + alt)
    shared = graph(mode)
    blocks, zone = shared["group"], shared["zone"]
    tags = pair[ids[r > 5.4]].ravel()
    tags = tags[tags >= 0]
    hot = np.unique(blocks[tags])
    flag = np.zeros(int(blocks.max()) + 1, bool)
    flag[hot] = True
    add = np.r_[flag[blocks], False][pair[ids]].any(1) & ~chosen & (project > 0.95)
    chosen |= add
    # Rotate controls over the available population, including low densities.
    offset = int(np.rint(raw[:64].sum() * 10)) % 173
    controls = np.zeros(len(ids), bool)
    controls[offset::173] = True
    if (controls | chosen).sum() < 2:
        controls[np.argsort(-r)[:2]] = True
    extra = int((controls & ~chosen).sum())
    chosen |= controls
    fallback = bool(prob[~chosen].sum() > SKIP_LIMIT)
    if fallback:
        chosen[:] = True
    scope = dict(
        zones=int(zone.max()) + 1,
        groups=int(blocks.max()) + 1,
        activeZones=len(np.unique(zone[tags])),
        activeGroups=len(hot),
        neighbours=int(add.sum()),
        controls=extra,
        skippedRisk=float(prob[~chosen].sum()),
        fallback=fallback,
    )
    return ids[chosen], prob, (y * y).sum(1), r, scope


def weather_field(mode, sites, samples):
    # Interpolation is for the downstream forecast only. No imputed reading
    # participates in the likelihood, exposure tests, station cost or counts.
    values = samples.mean(0).clip(0, 220)
    values[values < 3.3] = 0
    zones = graph(mode)
    out = np.full(len(zones["group"]), np.median(values), dtype=float)
    for key in ("zone", "group"):
        bins = zones[key].astype(int)
        n = np.bincount(bins[sites], minlength=int(bins.max()) + 1)
        mass = np.bincount(bins[sites], weights=values, minlength=len(n))
        ix = n[bins] > 0
        out[ix] = (mass / np.maximum(n, 1))[bins[ix]]
    out[sites] = values
    return out


class Coverage(Active):
    def __init__(self, mode):
        super().__init__(mode, "adaptive")
        self.online = None
        self.missing = 0

    def accept(self, raw):
        if not self.pending:
            raise ValueError("Already stopped")
        if not raw:
            self.status = "uncertain"
            self.pending = None
            if self.online is None:
                self.online = np.empty(0, dtype=int)
                self.missing = self.n
            return self.report()
        site = self.pending["site"]
        if site != -1 or raw[0] != MASKED:
            return super().accept(raw)
        ids, env, y = split(self.mode, self.k, raw)
        self.online = ids
        sites = self.pairs[ids].ravel()
        sites = sites[sites >= 0]
        self.missing = self.n - len(sites)
        if self.drain:
            self.env = weather_field(self.mode, sites, env)
        else:
            self.env = np.array([min((88, 100, 112), key=lambda x: abs(x - env.mean()))], float)
        self.history.append(dict(self.pending, stations=len(ids), reading=y.mean(0).round(2).tolist()))
        self.channels += len(ids)
        self.rounds += 1
        self.signal.fill(np.nan)
        self.signal[ids, 0] = y
        self.selected, bound, residual, r, self.scope = screen_online(self.mode, self.pairs, ids, y)
        # Neutral terms for summing the observed subset. Missing stations are
        # never opened, scored as negative, or assigned evidence.
        self.bounds, self.null = np.zeros(self.k), np.zeros(self.k)
        self.bounds[ids] = bound
        self.null[ids] = residual
        hot = np.flatnonzero(r > 4.8)
        self.hot = [
            dict(
                pair=[int(v) for v in self.pairs[ids[j]] if v >= 0],
                signal=round(float(r[j]), 1),
                reading=y[j].tolist(),
            )
            for j in hot[np.argsort(-r[hot])][: self.limit]
        ]
        self.pending = dict(site=-2, purpose="reverse", gain=0.0, stations=len(self.selected))
        return self.report()

    def report(self):
        row = super().report()
        if self.online is not None:
            row.update(
                available=len(self.online),
                unknown=self.missing,
                confidence=None,
                omitted=None,
                bounded=None,
            )
            if row["status"] in ("located", "clear"):
                row["status"] = "partial" if row["points"] else "uncertain"
        elif self.rounds:
            row.update(available=self.k, unknown=0)
        return row


class CalibratedCell(Cell):
    """Whiten the observation and the physical prediction by the same factor."""

    def __init__(self, factor, *args):
        self.factor = factor
        super().__init__(*args)

    def consume(self, i, y, sensor, t):
        super().consume(i, y / self.factor, sensor, t / self.factor)


def stress_bound(c, y, sigma):
    """As in city_observer.screen, over six or nine actual readings.

    Compute the 1% states exactly. For the monotone tail 2..100, only
    positive residuals lower-bound the squared error of every larger state.
    """
    flat = y.reshape(len(c), -1)
    x = c.reshape(len(c), 2, -1)
    inv = 0.5 / sigma**2
    base = inv * (flat * flat).sum(1)
    odds = np.zeros(len(c))
    for i, j in ((1, 0), (0, 1), (1, 1), (2, 0), (0, 2), (2, 1), (1, 2), (2, 2)):
        p = (PAIR_UNIT if i else 1.0) * (PAIR_UNIT if j else 1.0)
        residual = height(i * x[:, 0] + j * x[:, 1], 1.0) - flat
        if i == 2 or j == 2:
            np.maximum(residual, 0, out=residual)
            p *= 99 ** ((i == 2) + (j == 2))
        bound = p * np.exp(np.minimum(90, base - inv * (residual * residual).sum(1)))
        if j:
            bound[x[:, 1, 0] == 0] = 0.0
        odds += bound
    return odds / (1 + odds), 2 * base


def retain(prob, budget, minimum=2):
    """Drop only a tail whose union bound is below the given allowance."""
    order = np.argsort(prob, kind="stable")
    drop = np.searchsorted(np.cumsum(prob[order]), budget, side="right")
    return np.sort(order[min(drop, max(0, len(order) - minimum)) :])


class Standard(Coverage):
    """Estimate background dispersion from the first meter packet only.

    No control input carries a noise label. A stationary normal background
    has its 15.8655th percentile one standard deviation below zero. The lower
    tail resists sparse, positive hydraulic responses. Ignore all IDs and
    weather gauges, including censored rainfall. Keep the validated 1x path.
    """

    def __init__(self, mode):
        super().__init__(mode)
        self.factor = 1.0

    def accept(self, raw):
        if not raw or not self.pending:
            return super().accept(raw)
        site = self.pending["site"]
        if site == -1:
            row = super().accept(raw)
            ids = self.online if self.online is not None else np.arange(self.k)
            y = self.signal[ids, 0]
            estimate = -np.quantile(y, 0.158655254) / PAIRED_SIGMA
            self.factor = min((1.0, 1.5, 2.0), key=lambda s: abs(estimate - s))
            if self.factor == 1.0:
                return row
            self.rounding /= self.factor
            # With excess dispersion, repeat every responding station in
            # reverse. This is a paid observation, including for controls.
            self.selected = ids
            self.pending["stations"] = len(ids)
            self.scope.update(skippedRisk=0.0, fallback=True)
            r = np.linalg.norm(y.clip(0), axis=1) / (PAIRED_SIGMA * self.factor)
            self.hot = [
                dict(
                    pair=[int(i) for i in self.pairs[ids[j]] if i >= 0],
                    signal=round(float(r[j]), 1),
                    reading=y[j].tolist(),
                )
                for j in np.argsort(-r)[: self.limit]
                if r[j] > 4.8
            ]
            return self.report()
        if self.factor == 1.0 or site >= 0:
            return super().accept(raw)
        ids = self.selected if site == -2 else np.fromiter(self.gates, dtype=int)
        y = unpack(raw, 3 * len(ids)).reshape(-1, 3)
        self.history.append(dict(self.pending, stations=len(y), reading=y.mean(0).round(2).tolist()))
        self.channels += len(ids)
        self.rounds += 1
        self.pending = None
        sigma = PAIRED_SIGMA * self.factor
        if site == -2:
            self.signal[ids, 1] = y
            risk, null = stress_bound(self.coeff[ids], self.signal[ids], sigma)
            self.bounds[ids], self.null[ids] = risk, null
            # Each retained pair gets an independent full-open pulse.
            ix = retain(risk, SKIP_LIMIT / 2, 4)
            self.gates = dict.fromkeys(map(int, ids[ix]), 2)
            self.extra = len(ix)
            self.pending = dict(site=-3, purpose="gate", gain=0.0, stations=len(ix))
            self.hot = [
                dict(
                    pair=[int(i) for i in self.pairs[ids[j]] if i >= 0],
                    signal=round(float(np.linalg.norm(self.signal[ids[j]]) / sigma), 1),
                    reading=y[j].tolist(),
                )
                for j in ix[np.argsort(-risk[ix])[: self.limit]]
                if risk[j] >= WEAK_RISK
            ]
            return self.report()
        dose = np.stack([challenge(self.scale, self.pairs[k], 2) for k in ids])
        combined = np.concatenate((self.coeff[ids], dose[:, :, None, :]), axis=2)
        samples = np.concatenate((self.signal[ids], y[:, None, :]), axis=1)
        risk, null = stress_bound(combined, samples, sigma)
        self.bounds[ids], self.null[ids] = risk, null
        keep = retain(risk, SKIP_LIMIT / 2)
        self.hot = []
        # All open pulses are evidence, never a substitute for a local
        # negative. Only optional exemptions incur Active's gate risk.
        # Keep their count for station billing and the public transcript.
        self.gates = {}
        if len(keep) > 4 * MAX_SITES + 128:
            self.status = "uncertain"
            return self.report()
        for j in keep:
            k = int(ids[j])
            c = CalibratedCell(self.factor, k, self.pairs[k], self.scale, self.coeff[k], self.signal[k])
            table = height(AXIS[:, None, None] * dose[j, 0] + AXIS[None, :, None] * dose[j, 1], 1.0)
            c.consume(-3, y[j], GLOBAL, table.reshape(-1, 3))
            c.revise()
            self.cells[k] = c
            self.values(c)
            self.guard.update(i for i, q in c.info.items() if q["p"] >= WEAK_RISK)
        mask = np.ones(self.k, bool)
        mask[list(self.cells)] = False
        self.pruned = min(1.0, float(self.bounds[mask].sum()))
        self.rest_fit = float(self.null[mask].sum())
        self.refresh()
        return self.report()

    def report(self):
        row = super().report()
        if self.factor != 1.0 and self.rounds >= 3:
            row["gates"] = self.extra
        return row

    def refresh(self):
        if self.factor == 1.0:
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
        for c in self.cells.values():
            chosen.update(c.chosen)
            infos.update(c.info)
            if c.chosen:
                required.update(c.pair)
            prob *= c.mass
            included *= c.incl
            rss += c.fit
            bad |= c.bad
        self.conf = float(np.clip(prob, 0.0, 1.0))
        self.missed = float(np.clip(1.0 - included, 0.0, 1.0))
        self.points = sorted(chosen)
        unconfirmed = chosen - seen
        negative = bool(chosen and not (seen - chosen))
        discordant = set()
        for i in seen - chosen:
            root = np.sqrt(self.visits[i])
            # The public probe gain is known at each station. The weakest
            # local alternative is a 1% loss on THIS branch.
            weak = np.linalg.norm(direct(self.scale[i], 1.0)) / (LOCAL_SIGMA * self.factor)
            threshold = min(3.0, (weak - self.rounding) * root - 4.95)
            if self.check_sum[i] / (self.factor * root) > threshold:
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


def main():
    engine = Standard(sys.argv[1])

    def emit(row):
        if engine.drain and not row["pending"] and row["env"] is not None:
            row = forecast_packet(row, engine.mid)
        print(json.dumps(row, separators=(",", ":"), allow_nan=False), flush=True)

    emit(engine.report())
    while engine.pending:
        line = sys.stdin.buffer.readline(16 * 1024 * 1024)
        if not line:
            break
        emit(engine.accept(json.loads(line)))


if __name__ == "__main__":
    main()
