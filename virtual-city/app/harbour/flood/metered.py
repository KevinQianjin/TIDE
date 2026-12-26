"""Controller for the time-varying shared hydraulic rig. Never imported by AI."""
import secrets
import numpy as np

from ..channel import Channel
from .dispatch import DrainJob

from .drawdown import WEATHER_AT
from .hydro import A, START
from .manifold import sums
from .plant import Plant, ObservationPort


class PulsedPlant(Plant):
    def loggers(self):
        pipes = self.pipes
        rates = pipes.rain[list(WEATHER_AT), None] * pipes.catchment / A
        trunk = np.array([100*pipes.depths(START)[0,3], 1000*pipes.flow[START,0,8],
                          1000*pipes.flow[START,0,10]])
        return rates, trunk, sums(self.cases)[0]


class PulsedJob(DrainJob):
    """Use the existing service state machine with one alternative rig.
    The worker kind specifies only public hardware and acquisition policy.
    """
    kind = "pulsed"

    def __init__(self, weather, case, *, seed=None, isolated=True):
        self.channel = Channel(self.kind, isolated=isolated)
        try:
            self._trial = PulsedPlant.build(weather, case)
            self._instruments = ObservationPort(self._trial, secrets.randbits(64) if seed is None else seed)
            self.forecast = self.selected = self.validation = self.comparison = None
            self.episode = secrets.token_urlsafe(9)
            self._load(self.channel.opening())
        except BaseException:
            self.channel.close()
            raise


class LimitedJob(PulsedJob):
    kind = "limited"
