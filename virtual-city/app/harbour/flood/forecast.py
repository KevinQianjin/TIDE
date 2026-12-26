"""Posterior-predictive rollouts on a common pipe and terrain checkpoint.

All forecasts use the published hyetograph. There is no hidden-world argument
to propose(). Alternatives dispatch at t=0 and change no pre-dispatch water.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np

from .hydro import CLEAR, HORIZON, N, TIMES, XZ, Pipes, Pulse, route
from .inference import Agent
from .uncertainty import attach
from .terrain import CELL, DT, Surface, streets

SAMPLE = 30
EVENT_M3 = .01
RETAIN = .99999


@dataclass(frozen=True, slots=True)
class Action:
    kind: str = "wait"
    site: int = CLEAR
    additional: tuple[int,...] = ()

    def __post_init__(self):
        if self.additional and (self.kind=="wait" or len(set(self.sites))!=len(self.sites)
                                or any(i<0 or i>=N for i in self.additional)):
            raise ValueError("Invalid multi-crew dispatch")
        if (self.kind == "wait" and self.site == CLEAR
                or self.kind in ("clear", "pump") and 0 <= self.site < N):
            return
        raise ValueError("Unknown dispatch")

    @property
    def sites(self):
        return () if self.site == CLEAR else (self.site, *self.additional)

    @property
    def key(self):
        if self.additional:
            return self.kind+"-group"
        return self.kind if self.site == CLEAR else f"{self.kind}-{self.site+1:02d}"

    @property
    def delay(self):
        if self.kind == "wait":
            return 0
        # Crew travels from the west entrance. An additional pump is
        # dispatched in parallel, so setup does not delay the clearing crew.
        # In a group operation all crews isolate the branches together once
        # the last crew arrives. One mobile pump serves the priority inlet.
        travel = max(np.linalg.norm(XZ[i]-[-140, 64]) / 5. for i in self.sites)
        return 5 * math.ceil((65 + travel) / 5)

    @property
    def pump_delay(self):
        if self.kind != "pump":
            return 0
        distance = min(np.linalg.norm(XZ[self.site] - depot)
                       for depot in ([105,64],[-105,-64]))
        return 5 * math.ceil((20 + distance/6.) / 5)

    @property
    def cost(self):
        return {"wait": 0, "clear": 3, "pump": 9}[self.kind] + 3*len(self.additional)


WAIT = Action()


def event_cube(spill, at=0):
    """Boolean event for each nonoverlapping horizon x candidate x manhole."""
    return np.stack([spill[at+a+1:at+b+1].sum(0) >= EVENT_M3 for a,b in zip(TIMES, TIMES[1:])])


def quantiles(x, p):
    order = np.argsort(x)
    cdf = p[order].cumsum()
    return x[order[np.searchsorted(cdf, [.05,.95])]].tolist()


def joint_error(pipes, surface):
    """Check rain = change in both stores + terminal exports, at each saved time."""
    stride = surface.step
    rain = np.cumsum(pipes.rain * pipes.catchment.sum()) - pipes.rain[0] * pipes.catchment.sum()
    exported = np.cumsum(pipes.flow[:,:,10], 0) - pipes.flow[0,:,10]
    stored = pipes.volume[::stride].sum(-1) + surface.depth.sum(-1)*CELL
    exports = exported[::stride] + surface.pumped + surface.shore + surface.seep
    residual = np.abs(rain[::stride,None] + stored[0] - stored - exports)
    return float(residual.max()), float((residual/np.maximum(1.,rain[::stride,None]+stored[0])).max())


@dataclass(slots=True)
class Rollout:
    action: Action
    p: np.ndarray
    pipes: Pipes
    surface: Surface
    retained: float = 1.

    def metrics(self):
        p, a, h = self.p, self.action, self.surface
        lo, hi = quantiles(h.peak, p)
        peak = float(p @ h.peak)
        roads = float(p @ h.roads)
        closed = float(p @ h.closed)
        exposure = float(p @ h.exposure)
        # Synthetic decision points. Peak and tail depths are in centimetres.
        risk = 100*peak + 20*hi + .8*roads + 4*closed + .00065*exposure
        total = risk + .82*a.cost + a.delay/300
        events = event_cube(self.pipes.spill)
        probs = np.einsum("rsm,s->rm", events, p)
        return dict(id=a.key, kind=a.kind, site=a.site, **({"sites":list(a.sites)} if a.additional else {}), delay=a.delay, pumpDelay=a.pump_delay, cost=a.cost,
                    peak=peak, interval=[lo,hi], roads=roads, closed=closed, exposure=exposure,
                    risk=risk, score=total, pumped=float(p @ h.pumped[-1]),
                    spill=float(p @ self.pipes.spill[1:].sum((0,2))), events=probs.tolist(),
                    retained=self.retained, members=len(p))


def forward(cases, p, rain, at, pipes, surface, rows, action, retained=1.):
    """Copy the same checkpoint into a new forward solve under one action."""
    boundary = rain[at:at+HORIZON+1]
    if len(boundary) != HORIZON+1 or at % DT or surface.step != DT:
        raise ValueError("Incomplete forecast boundary or checkpoint")
    checkpoint = tuple(array[at, rows] for array in (pipes.volume, pipes.flow, pipes.spill))
    run = route(cases, boundary, elapsed=at, checkpoint=checkpoint, clear=action.site, delay=action.delay,
                additional=action.additional, catchment=pipes.catchment, restore=getattr(action,'restore',1.))
    water = streets(run, checkpoint=surface.depth[at//DT, rows], sample=SAMPLE,
                    pump=action.site if action.kind == "pump" else CLEAR, delay=action.pump_delay)
    return Rollout(action, p, run, water, retained)


class Forecast:
    """A locked set of options for one decision, each starting at the same t=0."""
    def __init__(self, agent: Agent):
        if agent.available():
            raise ValueError("Investigation still in progress")
        order = np.argsort(-agent.weights)
        n = int(np.searchsorted(agent.weights[order].cumsum(), RETAIN)) + 1
        rows = order[:n]
        retained = float(agent.weights[rows].sum())
        p = agent.weights[rows] / retained
        cases = tuple(agent.bank.cases[i] for i in rows)
        bank = agent.bank
        self.at = agent.at
        # Manual sensing changes the selection policy. Retain the raw ensemble
        # interval and skip coverage claims fitted on fully autonomous visits.
        changed = isinstance(agent.bank.profile, Pulse) or any(r.get("manual") for r in agent.log)
        self.quality = None if changed else agent.quality
        self.runs = {}
        self.options = {}

        def simulate(action):
            run = forward(cases, p, bank.rain, self.at, bank.pipes, bank.surface, rows, action, retained)
            self.runs[action.key] = run
            self.options[action.key] = run.metrics()

        simulate(WAIT)
        if agent.status == "located":
            candidate = agent.best
            # One alternative location. Prioritise another plausible cause,
            # use modelled spill as the tie-breaker when its mass is tiny.
            baseline = self.runs["wait"]
            expected = p @ baseline.pipes.spill[1:].sum(0)
            points = getattr(agent,"points",())
            if len(points)>1:
                first=max(points,key=lambda i: (expected[i],agent.mass[i],-i))
                other=tuple(i for i in points if i!=first)
                simulate(Action("clear",first))
                simulate(Action("clear",first,other))
                simulate(Action("pump",first,other))
            else:
                alt = max((i for i in range(N) if i != candidate),
                          key=lambda i: (round(float(agent.mass[i]), 7), expected[i], -i))
                simulate(Action("clear", candidate))
                simulate(Action("clear", alt))
                simulate(Action("pump", candidate))
        self.choice = min(self.options, key=lambda key: self.options[key]["score"])

    def public(self):
        return dict(options=[attach(o,self.choice,self.quality) for o in self.options.values()], recommended=self.choice,
                    horizon=HORIZON, intervals=list(TIMES), eventThreshold=EVENT_M3)
