"""Standard inspection. Infer coverage from received measurements only.

An interrupted stream is empty. A complete stream has its legacy wire shape.
A partial batch has a reserved tag, strictly ordered public station IDs, then
environment and discharge samples from precisely those stations. No outage
seed, percentage, scenario ID or missing readings enter the observer.
"""

import json
import sys
import numpy as np
from active_observer import Active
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


class Standard(Active):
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
