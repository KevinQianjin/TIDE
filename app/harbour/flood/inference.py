"""Autonomous drainage agent. Inputs are public forcings and paid readings only.

The candidate bank is simulated for every member of a fixed prior, independent of
the selected trial. The selected world, sensor generator and seed live elsewhere.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from bbx.belief import ExactBelief
from bbx.contracts import SensorConfig, WorldSpec
from ..active import Predictive, Reading, entropy, information
from .hydro import A, Pulse, CASES, CLEAR, LIMIT, N, START, factors, rain_line, route
from .terrain import DT, SOURCES, streets

CREDITS = 120  # tenths of a simulated credit
MAX_VISITS = 8
THRESHOLD = .95
SITES = np.array([c.site for c in CASES])
LOSS = np.array([c.loss for c in CASES])
PRIOR = np.full(len(CASES), .90/(len(CASES)-1))
PRIOR[0] = .10
PASSIVE = -1
NOISE = {"normal": 1., "weak": 20.}
HISTORY = np.array([-80, -35, 0])


@dataclass(frozen=True, slots=True)
class Sensor:
    kind: str
    site: int
    price: int
    seconds: int
    unit: str
    sd: float


SENSORS = tuple(Sensor(kind, i, price, duration, unit, sd)
                for kind, price, duration, unit, sd in (
                    ("level",   10, 10, "cm", 4.5),
                    ("flow",    13, 15, "L/s", 7.0),
                    ("surface",  9, 10, "cm", 1.2),
                    ("scan",    34, 25, "%", 7.5),
                ) for i in range(N)) + (Sensor("outlet", CLEAR, 11, 10, "L/s", 9.),)
SDS = np.array([[s.sd]*3 for s in SENSORS] + [[5., 13., 21.]])
TIMES = np.array([s.seconds for s in SENSORS])
PRICES = np.array([s.price for s in SENSORS])
ROWS = tuple(WorldSpec(label=f"drain-{i}") for i in range(len(CASES)))
ROW_INDEX = {row: i for i, row in enumerate(ROWS)}


class Signals:
    """Instrument responses at permitted times in a bank of forward runs."""
    def __init__(self, cases, pipes, surface):
        end = START + LIMIT
        k = slice(0, end+1, DT)
        self.level = pipes.depths(k) * 100
        self.flow = pipes.flow[k] * 1000
        self.surface = surface.depth[:end//DT+1, :, SOURCES].mean(-1) * 100
        self.echo = (1 - factors(cases)) * 100

    def read(self, key, at):
        if not START <= at <= START + LIMIT or at % DT:
            raise ValueError("Sample outside the observation window")
        if key == PASSIVE and at == START:
            i = START // DT
            return np.column_stack([self.level[i,:,3], self.flow[i,:,8], self.flow[i,:,10]])
        if key < 0 or key >= len(SENSORS) or at < START + SENSORS[key].seconds:
            raise ValueError("Invalid instrument")
        sensor = SENSORS[key]
        if sensor.kind == "scan":
            return np.repeat(self.echo[:, sensor.site, None], 3, 1)
        times = (at + HISTORY) // DT
        if sensor.kind == "outlet":
            return self.flow[times,:,10].T
        data = {"level": self.level, "flow": self.flow, "surface": self.surface}[sensor.kind]
        return data[times,:,sensor.site].T


class Catalog:
    def __init__(self, profile):
        self._offers = {}
        self.profile = profile
        self.cases = CASES
        self.rain = rain_line(profile)
        area=A*profile.weights() if isinstance(profile,Pulse) else A
        self.pipes = route(CASES, self.rain[:START+LIMIT+1],catchment=area)
        self.surface = streets(self.pipes)
        self.signals = Signals(CASES, self.pipes, self.surface)

    def predict(self, rows, probes):
        cube = np.stack([self.signals.read(*p) for p in probes], axis=1)
        return cube if rows is ROWS else cube[[ROW_INDEX[row] for row in rows]]

    def offers(self, elapsed):
        # Forecast what a sensor might return at the end of a visit. No query
        # against a live instrument takes place at decision time.
        if elapsed in self._offers:
            return self._offers[elapsed]
        result = tuple(self.signals.read(key, elapsed + sensor.seconds)
                     if elapsed + sensor.seconds <= START + LIMIT else None
                     for key, sensor in enumerate(SENSORS))
        self._offers[elapsed] = result
        return result


@lru_cache(maxsize=2)
def catalog(profile):
    return Catalog(profile)


@dataclass(frozen=True, slots=True)
class Proposal:
    key: int
    at: int
    gain: float
    prediction: tuple[float, ...]
    sd: tuple[float, ...]

    def public(self):
        s = SENSORS[self.key]
        return dict(kind=s.kind, site=s.site, cost=s.price / 10, seconds=s.seconds, unit=s.unit,
                    gain=round(self.gain, 4), at=self.at, expected=list(self.prediction), sd=list(self.sd))


class Agent:
    def __init__(self, public: Catalog, passive, quality="normal"):
        self.bank = public
        self.quality = quality
        self.scale = SDS * NOISE[quality]
        self.at = START
        self.spent = 0
        self.used = set()
        self.log = []
        self.chi = np.zeros(len(CASES))
        self.belief = ExactBelief(ROWS, public.predict, np.log(PRIOR))
        self.passive = tuple(map(float, passive))
        self._learn(PASSIVE, START, self.passive)
        self.initial = self.mass.tolist()

    def _learn(self, key, at, value):
        y = np.asarray(value, dtype=float)
        if y.shape != (3,) or not np.isfinite(y).all() or np.max(abs(y)) > 1e6:
            raise ValueError("Three finite instrument readings required")
        mean = self.bank.signals.read(key, at)
        sigma = self.scale[key]
        self.chi += np.sum(((y-mean)/sigma)**2, axis=1)
        self.belief = self.belief.update((key, at), Reading(tuple(y)), SensorConfig(*sigma))
        self.weights = self.belief.posterior()
        self.mass = np.bincount(SITES, self.weights, minlength=N+1)
        self.best = int(np.argmax(self.mass))
        self.confidence = float(self.mass[self.best])

    @property
    def consistent(self):
        # Reject confidently wrong in-library explanations of gross mismatches.
        df = 3 * (len(self.used)+1)
        return bool(self.chi.min() <= df + 5 * np.sqrt(2 * df) + 6)

    @property
    def resolved(self):
        return bool(self.used and self.confidence >= THRESHOLD and self.consistent)

    @property
    def status(self):
        if self.resolved:
            return "clear" if self.best == CLEAR else "located"
        if not len(self.available()):
            return "uncertain" if self.consistent else "conflict"
        return "investigating" if self.used else "ready"

    def available(self):
        if self.resolved or len(self.used) >= MAX_VISITS:
            return []
        return [i for i, sensor in enumerate(SENSORS) if i not in self.used
                and self.spent + sensor.price <= CREDITS
                and self.at + sensor.seconds <= START + LIMIT]

    def choose(self, rng=None, *, instrument: int | None = None):
        """Rank by expected bits / (credits + time value), or uniformly at random."""
        allowed = self.available()
        # A map visit can restrict the search to one public, affordable instrument.
        # Prediction, timing, noise, and posterior updates still use the same path.
        if instrument is not None:
            if type(instrument) is not int or instrument not in allowed:
                raise ValueError("Unavailable or unaffordable instrument")
            allowed = [instrument]
        if not allowed:
            return None
        offers = self.bank.offers(self.at)
        keep = self.weights > 1.e-10
        p = self.weights[keep]
        p = p/p.sum()
        if len(p) > 48:
            # Stratified quadrature for ranking only. All terms of the posterior
            # still participate in every likelihood and in the reported moments.
            indices, counts = np.unique(np.searchsorted(p.cumsum(), (np.arange(48)+.5)/48),
                                        return_counts=True)
            keep = np.flatnonzero(keep)[indices]
            p = counts / 48.
        h = entropy(p)
        def gain(k):
            return information(p, offers[k][keep] / self.scale[k], h)[0]
        if rng is None:
            scored = [(gain(k), k) for k in allowed]
            # The last two tie breakers prefer cheaper, faster visits.
            g, key = max(scored, key=lambda t: (t[0]/(PRICES[t[1]]/10 + .02*TIMES[t[1]]),
                                                -PRICES[t[1]], -TIMES[t[1]], -t[1]))
        else:
            key = int(rng.choice(allowed))
            g = gain(key)
        mean, sd = Predictive(self.weights, offers[key], self.scale[key]).moments()
        return Proposal(key, self.at + SENSORS[key].seconds, g, tuple(map(float, mean)),
                        tuple(map(float, sd)))

    def accept(self, plan: Proposal, value):
        if plan.key not in self.available() or plan.at != self.at + SENSORS[plan.key].seconds:
            raise ValueError("Stale or unaffordable visit")
        before = self.belief.entropy()
        self._learn(plan.key, plan.at, value)
        self.used.add(plan.key)
        self.at = plan.at
        self.spent += SENSORS[plan.key].price
        self.log.append(dict(**plan.public(), reading=list(map(float, value)),
                             delta=before - self.belief.entropy(), posterior=self.mass.tolist()))

    def public(self):
        signals = self.bank.signals.read(PASSIVE, START)[0]
        return dict(quality=self.quality, at=self.at, budget=CREDITS/10, spent=self.spent/10,
                    limit=LIMIT, elapsed=self.at-START, count=len(self.log), maxVisits=MAX_VISITS,
                    status=self.status, confidence=self.confidence, best=self.best, threshold=THRESHOLD,
                    entropy=self.belief.entropy(), posterior=self.mass.tolist(), history=self.log.copy(),
                    baseline=signals.tolist(), passive=list(self.passive), initial=self.initial,
                    anomaly=bool(self.chi[0] > 3*(len(self.log)+1)+3*np.sqrt(6*(len(self.log)+1))),
                    consistent=self.consistent)
