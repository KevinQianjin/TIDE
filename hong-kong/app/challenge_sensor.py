"""Private apparatus. Imported only by the judge, or AFTER the answer is opened.
The public observer tree does not contain this module.
"""

import hashlib
import numpy as np
from city_map import arrays, pin
from city_meter import design, direct, PULSE_C, RECEIVERS, SIGMA_MS
from protocol import height, PAIRED_SIGMA, LOCAL_SIGMA, RAIN_SIGMA
from adaptive_meter import challenge
from receipts import require, hexd


def integer(x, lo, hi):
    require(type(x) is int and lo <= x <= hi, "Invalid experiment value")
    return x


def config(mode, world):
    require(mode in ("supply", "drain"))
    fields = {"sites", "weather", "cells"}
    require(type(world) is dict and set(world) in (fields, fields | {"bulletin"}), "Invalid world")
    if "bulletin" in world:
        from weather import open_bulletin

        require(
            mode == "drain" and world["cells"] == [] and world["weather"] == 0,
            "Rainfall sources are exclusive",
        )
        open_bulletin(world["bulletin"])
    rate = integer(world["weather"], 0, 220)
    drain = mode == "drain"
    require(drain or rate in (88, 100, 112), "Invalid supply load")
    sites = world["sites"]
    cells = world["cells"]
    require(type(sites) is list and len(sites) <= 96)
    require(type(cells) is list and len(cells) <= (32 if drain else 0))
    out = []
    seen = set()
    n = len(arrays(mode)["a"])

    def location(a, b):
        pt = [integer(a, 1137000000, 1146000000) * 1e-7, integer(b, 221000000, 226100000) * 1e-7]
        pin(pt)
        return pt

    for row in sites:
        require(type(row) is list and len(row) == 4)
        i, degree, x, y = row
        require(integer(i, 0, n - 1) not in seen, "Duplicate host")
        seen.add(i)
        out.append(dict(i=i, level=integer(degree, 1, 100), point=location(x, y)))
    showers = []
    for row in cells:
        x, y, r, intensity = row
        showers.append(
            dict(point=location(x, y), radius=integer(r, 25, 8000), intensity=integer(intensity, 0, 220))
        )
    return dict(
        mode=mode, sites=out, load=rate, weather=dict(kind="manual", intensity=rate, cells=showers)
    )


def plant_from(mode, world):
    """Only called by a private instrument or by the verified post-opening replay."""
    from city_plant import District

    plant = District.create(config(mode, world))
    if "bulletin" in world:
        from city_map import degrees
        from weather import open_bulletin, colocated

        source = open_bulletin(world["bulletin"])
        plant.env = colocated(degrees(plant.mid), source)
        plant.local = plant.env.copy()
        ids = np.flatnonzero(plant.levels)
        if len(ids):
            plant.local[ids] = colocated(degrees(plant.coords[ids]), source)
    return plant


def stations(salt, size, available):
    """Uniform fixed-count sample independent of faults, weather and measurement noise."""
    integer(available, 0, 100)
    if available == 100:
        return None
    key = ("TIDE4/stations/" + hexd(salt)).encode("ascii")
    rand = np.frombuffer(hashlib.shake_256(key).digest(4 * size), "<u4")
    count = (size * available + 50) // 100
    return np.sort(np.argsort(rand, kind="stable")[:count])


def random_normal(salt, sequence, size):
    # One domain and index per measurement. Portable SHAKE256 + Box-Muller.
    key = f"TIDE4/observation/{hexd(salt)}/{sequence}".encode("ascii")
    raw = hashlib.shake_256(key).digest(8 * ((size + 1) // 2))
    u = (np.frombuffer(raw, "<u4").astype(np.float64) + 0.5) / 2**32
    mag = np.sqrt(-2 * np.log(u[::2]))
    angle = 2 * np.pi * u[1::2]
    return np.column_stack([mag * np.cos(angle), mag * np.sin(angle)]).ravel()[:size]


def quant(values):
    return np.rint(np.asarray(values).ravel() * 10).astype(np.int32)


NOISE_CHOICES = (100, 150, 200)


def noise_factor(percent):
    require(type(percent) is int and percent in NOISE_CHOICES, "Invalid noise setting")
    return percent / 100.0


class JudgeDevice:
    @classmethod
    def from_plant(cls, plant, online, noise_salt, noise_pct=100):
        instance = cls.__new__(cls)
        instance.plant = plant
        instance.online = online
        instance.salt = hexd(noise_salt)
        instance.factor = noise_factor(noise_pct)
        instance.driver = None
        instance.m = plant.mode
        instance.kind = "adaptive"
        return instance

    def __init__(self, mode, world, salt, kind, available=100, noise_pct=100):
        self.salt = hexd(salt)
        self.m = mode
        self.kind = kind
        self.plant = plant_from(mode, world)
        self.factor = noise_factor(noise_pct)
        require(kind == "adaptive" or (available == 100 and noise_pct == 100))
        self.online = stations(salt, len(self.plant.pairs), available)
        self.driver = None
        if kind == "sparse":
            from sparse_plant import FieldDriver

            self.driver = FieldDriver(self.plant, 10, 20, seed=int(salt[:26], 16))

    def read(self, request, sequence):
        p = self.plant
        i = request["site"]
        if self.online is not None and not len(self.online):
            return []
        if i == -5:
            i = -1
        if self.driver is not None:
            return self.driver.read(i).tolist()

        def rnd(size):
            return random_normal(self.salt, sequence, size) * self.factor

        if i >= 0:
            a = rnd(12)
            lv = p.imbalance[i]
            y = direct(p.scale[i], lv) + LOCAL_SIGMA * a[:3]
            w = lv / (lv + 0.015)
            offset = w * (p.coords[i] - p.mid[i]) + (1 - w) * 8 * a[3:5]
            echo = np.linalg.norm(RECEIVERS - offset, axis=1) / PULSE_C + SIGMA_MS * a[5:9]
            out = np.r_[y, echo]
            if p.drain:
                out = np.r_[out, (p.local[i] + RAIN_SIGMA * a[9:12]).clip(0, 220)]
            return quant(out).tolist()
        pairs, coeff, scale, mid = design(p.mode)
        if i == -1:
            sel = slice(None) if self.online is None else self.online
        elif i == -2:
            sel = np.asarray(request["ask"], int)
        elif i == -3:
            sel = np.asarray([q[0] for q in request["ask"]], int)
        else:
            raise ValueError("Unsupported reading")
        if self.online is not None and i != -1:
            require(np.isin(sel, self.online).all(), "Offline station")
        members = pairs[sel]
        if i == -3:
            c = np.stack([challenge(scale, pairs[j], k) for j, k in request["ask"]])
        else:
            c = coeff[sel, :, -1 - i]
        level = np.r_[p.imbalance, 0][members]
        water = height(np.einsum("ijk,ij->ik", c, level), 1.0).ravel()
        env = p.env
        if i == -1 and self.online is not None and p.drain:
            env = p.env[members.ravel()]
        gauge = len(env) * 3 if i == -1 else 0
        noise = rnd(len(water) + gauge)
        out = quant(water + noise[: len(water)] * PAIRED_SIGMA)
        if gauge:
            a = np.tile(env, 3) + noise[-gauge:] * (RAIN_SIGMA if p.drain else 1.8)
            out = np.r_[quant(a.clip(0, 220) if p.drain else a), out]
        if i == -1 and self.online is not None:
            from station_feed import MASKED

            out = np.r_[MASKED, self.online, out]
        return out.tolist()
