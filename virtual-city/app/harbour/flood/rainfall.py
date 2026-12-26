"""Interfaces on the instrument side of the rain/observer boundary."""
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True,slots=True)
class RainEstimate:
    """Local rainfall rates inferred from gauges, without editing coordinates."""
    rates: tuple[float,...]
    centre=12
    cells=()

    @classmethod
    def estimate(cls,samples):
        obs=np.asarray(samples,dtype=float)
        if obs.shape!=(3,12) or not np.isfinite(obs).all() or (obs<0).any():
            raise ValueError("Three sets of readings from twelve rain gauges required")
        # Estimate the time-constant field from reports logged at 60/120/180 s.
        avg=obs.mean(0)
        return cls(tuple(map(float,np.where(avg<2.,0.,np.minimum(180.,avg)))))

    @property
    def peak(self):
        return max(self.rates)

    @property
    def intensity(self):
        return round(self.peak)

    def weights(self):
        return np.asarray(self.rates)/self.peak if self.peak else np.ones(12)
