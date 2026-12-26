"""Private simulator and limited observation port. Never serialise the judge."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from .hydro import A, LIMIT, N, START, Pulse, rain_line, route
from .inference import NOISE, SDS, PASSIVE, SENSORS, CREDITS, MAX_VISITS, Signals
from .terrain import streets


@dataclass(slots=True)
class Run:
    cases: tuple
    pipes: object
    surface: object
    signals: Signals

    @classmethod
    def build(cls, cases, profile, end=START+LIMIT):
        # Vectorisation is an experimental speed-up. In a live session there
        # is one private row. This never uses the inference bank as a lookup.
        area=A*profile.weights() if isinstance(profile,Pulse) else A
        pipes = route(cases, rain_line(profile, end), catchment=area)
        surface = streets(pipes)
        return cls(tuple(cases), pipes, surface, Signals(cases, pipes, surface))


class Instruments:
    """One-way sensor port. Enforce order, price and time independently."""
    def __init__(self, run: Run, row: int, noise_seed: int, quality="normal"):
        self._run = run
        self._row = row
        self._noise = np.random.default_rng(noise_seed).standard_normal(SDS.shape) * SDS * NOISE[quality]
        self._at = START
        self._left = CREDITS
        self._keys = set()

    def _reading(self, key, at):
        mean = self._run.signals.read(key, at)[self._row]
        return tuple(map(float, mean + self._noise[key]))

    def detect(self):
        if self._keys:
            raise ValueError("Passive data are available only at the start")
        return self._reading(PASSIVE, START)

    def measure(self, proposal):
        key = proposal.key
        if not 0 <= key < len(SENSORS) or key in self._keys or len(self._keys) >= MAX_VISITS:
            raise ValueError("No additional visit allowed")
        sensor = SENSORS[key]
        if (self._left < sensor.price or self._at + sensor.seconds != proposal.at
                or proposal.at > START + LIMIT):
            raise ValueError("Invalid resource request")
        self._at += sensor.seconds
        self._left -= sensor.price
        self._keys.add(key)
        return self._reading(key, self._at)


class RemoteScans(Instruments):
    """Fixed probes can be polled remotely. The field kit is not used here."""
    def __init__(self,run,row,noise_seed):
        super().__init__(run,row,noise_seed)
        from .survey import CREDITS
        self._left=CREDITS
        self._rechecked=set()
        rng=np.random.default_rng(np.random.SeedSequence(noise_seed).spawn(1)[0])
        self._second=rng.standard_normal(SDS.shape)*SDS

    def measure(self,proposal):
        from .survey import LIMIT as window, REMOTE, SECONDS
        key=proposal.key
        repeat=key in self._keys
        if (not REMOTE<=key<REMOTE+N or key in self._rechecked or self._at+SECONDS!=proposal.at
                or (repeat and len(self._keys)!=N)
                or proposal.at>START+window or self._left<SENSORS[key].price):
            raise ValueError("Unavailable remote scan")
        if repeat:
            self._rechecked.add(key)
        self._keys.add(key)
        self._at=proposal.at
        self._left-=SENSORS[key].price
        signal=self._run.signals.echo[self._row,key-REMOTE]
        noise=self._second if repeat else self._noise
        return tuple(map(float,signal+noise[key]))
