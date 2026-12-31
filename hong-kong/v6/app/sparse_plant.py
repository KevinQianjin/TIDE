"""Private drivers for the sparse experiment. Fixed-width measurements only."""

import secrets
import numpy as np
from city_plant import Channel
from city_meter import RECEIVERS, PULSE_C
from city_map import arrays
from field_plant import physical
from local_hydraulics import response
from telemetry import install, observe


def difference(mode, trace):
    # Observation convention: pressure loss / depth rise and change in
    # signed flow / loss of discharge. All flow units converted to L/s.
    units = np.array([1.0, -1000.0] if mode == "drain" else [-1.0, 1.0], dtype="f4")
    return (trace[:, :, 1] - trace[:, :, 0]) * units


class FieldDriver:
    def __init__(self, plant, coverage, offline, seed=None, cached=None):
        self.mode = plant.mode
        self.p = plant
        self.seed = secrets.randbits(110) if seed is None else int(seed)
        self.ids, self.installed = install(self.mode, coverage, offline, self.seed + 17)
        self.signal = cached
        self.online = len(self.ids)
        self.count = {}
        self.audit = None

    def survey(self):
        if self.signal is None:
            data, audit = physical(
                self.mode, self.p.levels, self.p.coords, float(self.p.env[0]), self.seed + 11
            )
            if not audit["ok"]:
                raise ArithmeticError("Unqualified remote hydraulic draw")
            self.audit = audit
            self.signal = difference(self.mode, data)
        return observe(self.mode, self.signal, self.p.env, self.ids, self.seed + 43)

    def field(self, i):
        if type(i) is not int or not 0 <= i < self.p.n:
            raise ValueError("Invalid visit")
        self.count[i] = v = self.count.get(i, 0) + 1
        # Common random numbers by (instrument, visit) allow fair paired comparisons.
        rng = np.random.default_rng([self.seed, 73, i, v])
        d = arrays(self.mode)
        true = response(self.mode, i, self.p.levels[i])
        # Current flow reading is in L/s; use pressure-dependent tape gain and
        # temporal correlation, not an observation of the hidden parameter.
        if self.p.drain:
            tau = max(40.0, 1.35 * d["height"][i] / d["cap"][i])
            nominal = 0.8 * d["cap"][i] * 1000 * np.exp(-np.array([3.0, 6.0, 10.0]) / tau)
            strength = abs((1.0 - true / nominal).mean())
        else:
            nominal = 100 * d["emitter"][i] * np.array([4.0, 5.0, 6.0])
            strength = abs((true / nominal).mean())
        # A new mobile instrument at each visit. Shared offset within a burst.
        reading = true + nominal * (rng.normal(0, 0.012, 3) + rng.normal(0, 0.005))
        # Pulse triangulation is returned at every visit, never fed to the
        # ranker or likelihood. The repeatable response depends on *flow*.
        mix = np.clip((strength - 0.005) / 0.03, 0.0, 1.0)
        offset = mix * (self.p.coords[i] - self.p.mid[i]) + (1.0 - mix) * rng.normal(0.0, 8.0, 2)
        travel = np.linalg.norm(RECEIVERS - offset, axis=1) / PULSE_C + rng.normal(0, 2.4, 4)
        rain = (self.p.local[i] + rng.normal(0, 2.5, 3)).clip(0, 220) if self.p.drain else np.zeros(3)
        # A local read also returns three hydraulic epochs at this site. That
        # time series can reprioritise neighbours but never confirm a target.
        context = observe(
            self.mode, self.signal, self.p.env, np.array([i]), self.seed + 91097 * (i + 1) + v
        )
        return np.r_[
            np.rint(reading * 1e6), np.rint(travel * 10), np.rint(rain * 10), context[1:]
        ].astype("i8")

    def read(self, site):
        return self.survey() if site == -4 else self.field(site)


class FieldJob:
    def __init__(self, plant, coverage, offline):
        self.plant = plant
        self.driver = FieldDriver(plant, coverage, offline)
        self.channel = Channel(plant.mode, "sparse")
        self.report = self.decorate(self.channel.report)

    def decorate(self, row):
        # Only the host UI gets the install count and solver QA. The
        # inference process receives neither settings nor QA diagnostics.
        d = self.driver
        out = dict(row, installed=d.installed, online=d.online, solver=d.audit)
        if row["pending"] and row["pending"]["site"] == -4:
            out["pending"] = dict(row["pending"], stations=d.online)
            out["targets"] = d.ids[:: max(1, (d.online + 239) // 240)].tolist()
        return out

    def step(self):
        if self.report["pending"]:
            data = self.driver.read(self.report["pending"]["site"])
            self.report = self.decorate(self.channel.update(data.tolist()))
        return self.report

    def close(self):
        self.channel.close()
