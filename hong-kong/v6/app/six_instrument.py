"""Judge side of the local timing actuator. Never imported by the worker."""

import hashlib
import numpy as np
from hydraulic_rank import WIDTH
from model_field import check_targets, public_data
from six_field import excite, ACTIVE
from challenge_sensor import quant, random_normal
from city_meter import PULSE_C, RECEIVERS, SIGMA_MS
from protocol import LOCAL_SIGMA, RAIN_SIGMA
from model_instrument import read_device
from six_probe import response, program


def read_six(device, request, index):
    i = request["site"]
    if i == ACTIVE:
        if device.kind != "adaptive":
            raise ValueError("Wrong active controller")
        return active_packet(device, request["ask"])
    if i < 0 or not (code := program(request)):
        return read_device(device, request, index)
    p = device.plant
    if not 0 <= i < p.n or device.kind != "adaptive":
        raise ValueError("Unsupported local instrument")
    if device.online is not None and not len(device.online):
        return []
    # Same random domain, number of draws, gain and quantisation as v5.
    a = random_normal(device.salt, index, 12) * device.factor
    lv = p.imbalance[i]
    y = response(p.scale[i], lv, code) + LOCAL_SIGMA * a[:3]
    w = lv / (lv + 0.015)
    offset = w * (p.coords[i] - p.mid[i]) + (1 - w) * 8 * a[3:5]
    echo = np.linalg.norm(RECEIVERS - offset, axis=1) / PULSE_C + SIGMA_MS * a[5:9]
    out = np.r_[y, echo]
    if p.drain:
        out = np.r_[out, (p.local[i] + RAIN_SIGMA * a[9:12]).clip(0, 220)]
    return quant(out).tolist()


def active_packet(device, targets):
    p = device.plant
    responding = None
    if device.online is not None:
        responding = np.zeros(p.n, dtype=bool)
        links = p.pairs[device.online].ravel()
        responding[links[links >= 0]] = True
    ids = check_targets(device.m, targets, responding)
    sites = np.flatnonzero(p.imbalance)
    # A complete loss can round to the next float above 100 after
    # multiplying and dividing by the commissioning capacity.
    fraction = p.imbalance[sites]
    if np.any(fraction > np.nextafter(100.0, np.inf)):
        raise ValueError("Invalid measured loss")
    signal = excite(device.m, sites, np.minimum(100.0, fraction), ids)
    # The location, clock delay, instrument grade and calibration drift are
    # generated independently of all faults. Only the sampled values travel.
    k = len(ids)
    key = hashlib.shake_256(("TIDE5/field/" + device.salt).encode("ascii")).digest(2 * k)
    u = np.frombuffer(key, dtype="u1").reshape(k, 2).astype(int)
    lag = (u[:, 0] >= 177).astype(int) + (u[:, 0] >= 238)
    grade = 58 + u[:, 1] * 43 // 256
    z = random_normal(device.salt, 1000006, k * 15).reshape(k, 15)
    t = np.arange(3)[None, :, None]
    w = (
        public_data(device.m)["noise"][ids, None, :]
        * (1 + 0.08 * t)
        * device.factor
        * 100
        / grade[:, None, None]
    )
    err = 0.42 * z[:, None, :2] + 0.21 * z[:, None, 2:4] * t + 0.77 * z[:, 4:10].reshape(k, 3, 2)
    sample = signal * (1 + 0.026 * z[:, None, 10:12]) + w * err
    at = np.maximum(0, np.arange(3)[None, :] - lag[:, None])
    received = sample[np.arange(k)[:, None], at]
    drain = device.m == "drain"
    base = p.env[ids, None] if drain else float(p.env[0])
    met = base + z[:, 12:] * (2.5 if drain else 1.8) * device.factor
    out = np.empty((k, WIDTH), dtype=np.int32)
    out[:, 0] = ids
    out[:, 1] = lag
    out[:, 2] = grade
    out[:, 3:9] = np.floor(1000 * received.reshape(k, 6) + 0.5).clip(-1999999, 1999999)
    out[:, 9:] = np.floor(10 * met.clip(0, 220) + 0.5)
    return out.ravel().tolist()
