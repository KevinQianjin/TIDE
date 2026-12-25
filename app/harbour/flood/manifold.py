"""An alternative, independently costed commissioning of the six shared meters.

A single ten-second district drawdown. In each pair one side is driven
near a known overflow crest between samples 2 and 3. All transducers still
measure sums. No additional sample, clean per-side reading or clipping
indicator is delivered to the observer. The original rig remains available.
"""
from functools import lru_cache
import numpy as np

from .drawdown import PAIRS, PAIR_SD, STEPS, TIMES
from .hydro import Case, FULL, MAXIMUM, N, SHAFT, route
from .precision import LOSS, PairedModel

# Public initial settings, independent of weather and of the hidden plant.
# Each side is on a separate gravity-fed test circuit. The second lateral
# gets a fixed pulse lasting the final four seconds, even for a clear pipe.
HEADROOM = .370
FALL = .380
SWITCH = 6
# Reserve 0.8% of ten seconds of nameplate discharge below the crest
# on the pulse side. The meter can then use the last sample to reject
# small restrictions on *either* lateral even in otherwise normal pairs.
RESERVE = .008
PULSED = tuple(b for a, b in PAIRS)


def programme(i, pulsed=PULSED, switch=SWITCH):
    feed = np.full(STEPS+1, FULL[i] - SHAFT * FALL / STEPS)
    feed[0] = 0.
    if i in pulsed:
        addition = SHAFT*(HEADROOM + FALL*switch/STEPS) - RESERVE*FULL[i]*STEPS
        feed[switch+1:] = FULL[i] + addition / (STEPS-switch)
    return feed


def trace(cases, i, *, pulsed=PULSED, switch=SWITCH, multiplier=1.):
    water = np.zeros((len(cases), N))
    water[:, i] = MAXIMUM[i] - HEADROOM*SHAFT
    gain = np.zeros(N)
    gain[i] = multiplier
    stream = route(cases, programme(i, pulsed, switch), checkpoint=(water, 0., 0.),
                   catchment=gain)
    initial = stream.depths(0)[:, i]
    return 1000. * (initial - stream.depths(list(TIMES))[:, :, i]).T


def sums(cases, *, pulsed=PULSED, switch=SWITCH):
    # The production meter only emits six sums per time point. Run the
    # copies with the real solver and discard the individual level curves.
    return np.stack([trace(cases, a, pulsed=pulsed, switch=switch) +
                     trace(cases, b, pulsed=pulsed, switch=switch) for a, b in PAIRS], axis=1)


@lru_cache(maxsize=16)
def table(pulsed=PULSED, switch=SWITCH):
    cases = tuple(Case.from_points((j, float(v)) for j in range(N) if v) for v in LOSS)
    raw = [trace(cases, i, pulsed=pulsed, switch=switch) for i in range(N)]
    curves = np.stack([raw[a][:, None] + raw[b][None, :] for a, b in PAIRS])
    curves.flags.writeable = False
    return curves


class Belief(PairedModel):
    """The exact Gaussian update with a different physical forward table."""
    def __init__(self, readings, prior, curves):
        self.log_prior = np.log(np.outer(prior, prior))
        delta = (np.asarray(readings)[:, None, None, :] - curves) / PAIR_SD[:, None, None, :]
        self.residuals = np.einsum("ijkl,ijkl->ijk", delta, delta)
        self.joint = np.empty_like(self.residuals)
        self.bits = np.empty(len(PAIRS))
        for k in range(len(PAIRS)):
            self._update(k)
