"""Local autonomous drainage session. Never hand the hidden run to the planner."""
from __future__ import annotations

import secrets
import numpy as np

from .hydro import CLEAR, LIMIT, N, RAIN, START, Case, Pulse
from .inference import Agent, SENSORS, catalog
from .judge import Instruments, RemoteScans, Run
from .survey import Survey, LIMIT as REMOTE_LIMIT, SECONDS as REMOTE_SECONDS
from .forecast import Forecast, WAIT, forward, joint_error
from .presentation import geometry, live, timeline


def trial(first=False):
    rng = secrets.SystemRandom()
    profile = 0 if first else rng.randrange(len(RAIN))
    case = (Case(CLEAR, 0) if not first and rng.random() < .1
            else Case(rng.randrange(N), rng.uniform(36., 89.)))
    return profile, case, rng.getrandbits(64)


class FloodSession:
    def __init__(self, profile, case, noise_seed, quality="normal"):
        self.exercise = isinstance(profile,Pulse)
        self._trial = Run.build((case,), profile, START+(REMOTE_LIMIT if self.exercise else LIMIT))
        if self.exercise:
            self._instruments = RemoteScans(self._trial,0,noise_seed)
            self.agent = Survey(profile,self._instruments.detect())
        else:
            if case.additional:
                raise ValueError("Multi-site cases require an exercise profile")
            self._instruments = Instruments(self._trial, 0, noise_seed, quality)
            self.agent = Agent(catalog(profile), self._instruments.detect(), quality)
        self.pending = self.agent.choose()
        self.forecast = None
        self.selected = None
        self.validation = None
        self.scene = live(self.agent)
        self.phase = "diagnose"
        self.episode = secrets.token_urlsafe(9)

    def inspect(self, instrument=None):
        if self.phase != "diagnose" or self.pending is None:
            raise ValueError("No pending visit")
        # Plan (including predictive moments) is committed before the port opens.
        plan = self.pending if instrument is None else self.agent.choose(instrument=instrument)
        reading = self._instruments.measure(plan)
        self.agent.accept(plan, reading)
        if instrument is not None:
            self.agent.log[-1]["manual"] = True
        self.pending = self.agent.choose()
        self.scene = live(self.agent)
        if self.pending is None:
            self.phase = "diagnosed"

    def predict(self):
        if self.phase != "diagnosed":
            raise ValueError("Complete the investigation first")
        options = Forecast(self.agent)
        scene = timeline(options.runs[WAIT.key])
        self.forecast = options
        self.scene = scene
        self.selected = WAIT.key
        self.phase = "forecast"

    def preview(self, key):
        if self.phase not in ("forecast", "preview") or key not in self.forecast.runs:
            raise ValueError("Choose a simulated action")
        self.scene = timeline(self.forecast.runs[key])
        self.selected = key
        self.phase = "preview"

    def execute(self, key):
        if self.phase != "preview" or key != self.selected:
            raise ValueError("Preview this action before executing it")
        # This code is reached only after an irreversible simulated dispatch.
        # Re-run the *private* trajectory from its own checkpoint, including
        # the paired missed-intervention reference, never the selected hypothesis.
        predicted = self.forecast.options[key]
        action = self.forecast.runs[key].action
        run = self._trial
        def replay(option):
            return forward(run.cases, np.ones(1), self.agent.bank.rain, self.agent.at,
                           run.pipes, run.surface, np.array([0]), option)
        actual = replay(action)
        reference = replay(WAIT) if action != WAIT else actual
        result = actual.metrics()
        control = reference.metrics()
        guess = self.forecast.runs[key]
        estimated = np.einsum("tsz,s->tz", guess.surface.depth, guess.p)
        delta = np.abs(estimated - actual.surface.depth[:,0])
        case = run.cases[0]
        validation = dict(site=case.site, loss=case.loss, actual=result, untreated=control,
                          error=abs(predicted["peak"] - result["peak"]),
                          matched=self.agent.best == case.site if self.agent.resolved else None,
                          fieldMae=float(delta.mean()), budget=joint_error(actual.pipes,actual.surface)[1],
                          cleared=bool(case.site != CLEAR and case.site == action.site))
        if self.exercise:
            sites=set(i for i,_ in case.points)
            validation.update(points=[dict(site=i,loss=v) for i,v in case.points],
                              matched=set(self.agent.points)==sites if self.agent.resolved else None,
                              cleared=bool(sites and sites.issubset(action.sites)),
                              clearedSites=sorted(sites.intersection(action.sites)))
        self.scene = timeline(actual)
        self.validation = validation
        self.phase = "verified"
        # Keep locked decision metrics without retaining the trajectory bank.
        self.forecast.runs.clear()

    def snapshot(self):
        return dict(episode=self.episode, synthetic=True, phase=self.phase, agent=self.agent.public(),
                    pending=self.pending.public() if self.pending else None,
                    instruments=[dict(key=k, kind=SENSORS[k].kind, site=SENSORS[k].site,
                                      cost=SENSORS[k].price/10, seconds=REMOTE_SECONDS if self.exercise else SENSORS[k].seconds)
                                 for k in self.agent.available()],
                    geometry=geometry(), scene=self.scene, selected=self.selected,
                    forecast=self.forecast.public() if self.forecast else None,
                    validation=self.validation)
