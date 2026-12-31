"""Host-side sensor driver. The observer can request only public station IDs.
No hidden site, seed, fault count, location or weather setting enters its argv.
"""

import secrets
import numpy as np
from protocol import height, PAIRED_SIGMA, RAIN_SIGMA
from city_plant import Channel
from adaptive_meter import challenge


def packet(x):
    return np.rint(10 * x).astype(np.int32).ravel()


class Instrument:
    def __init__(self, plant, gate_seed=None, matched=False):
        self.plant = plant
        self.rng = np.random.default_rng(secrets.randbits(128) if gate_seed is None else gate_seed)
        self.matched = matched

    def read(self, site, ask=None, compact=False):
        p = self.plant
        if site >= 0:
            return p.read(site)
        if site not in (-1, -2, -3):
            raise ValueError("Unsupported experiment")
        if site == -1 and not compact:
            return p.read(-1)
        if site == -1:
            sel = slice(None)
        else:
            if not compact and (not isinstance(ask, list) or not ask):
                raise ValueError("Missing station batch")
            request = np.asarray(ask)
            if request.dtype.kind not in "iu":
                raise ValueError("Non-integral station")
            if site == -3 and (
                request.ndim != 2
                or request.shape[1] != 2
                or (request[:, 1] > 2).any()
                or (request[:, 1] < 0).any()
            ):
                raise ValueError("Bad challenge")
            sel = request if site == -2 else request[:, 0]
            if (
                sel.ndim != 1
                or not 1 <= len(sel) <= len(p.pairs)
                or sel.min() < 0
                or sel.max() >= len(p.pairs)
                or len(np.unique(sel)) != len(sel)
            ):
                raise ValueError("Invalid or repeated station")
        members = p.pairs[sel]
        if site == -3:
            if members.min() < 0:
                raise ValueError("Unpaired branch")
            coeff = np.stack(
                [challenge(p.scale, pair, which) for pair, which in zip(members, request[:, 1])]
            )
        else:
            coeff = p.coeff[sel, :, -1 - site]
        # Never compute a physical second response at unrequested stations.
        rate = np.r_[p.imbalance, 0][members]
        volume = np.einsum("ijk,ij->ik", coeff, rate)
        if site == -2 and self.matched:
            # Frozen replay only. Draw discarded *noise*, not observations, to
            # retain identical noise by station and identical subsequent streams.
            noise = p.rng.normal(0, PAIRED_SIGMA, (len(p.pairs), 3))[sel]
        else:
            noise = (self.rng if site == -3 else p.rng).normal(0, PAIRED_SIGMA, volume.shape)
        result = packet(height(volume, 1.0) + noise)
        if site == -1:
            env = (
                (p.env + p.rng.normal(0, RAIN_SIGMA, (3, p.n))).clip(0, 220)
                if p.drain
                else p.env[0] + p.rng.normal(0, 1.8, 3)
            )
            result = np.concatenate([packet(env), result])
        return result if compact else result.tolist()


class AdaptiveJob:
    def __init__(self, plant, profile):
        self.plant = plant
        self.instrument = Instrument(plant)
        self.channel = Channel(plant.mode, profile)
        self.report = self.channel.report

    def step(self):
        pending = self.report["pending"]
        if pending:
            sample = self.instrument.read(pending["site"], self.report.get("ask"))
            self.report = self.channel.update(sample)
        return self.report

    def close(self):
        self.channel.close()
