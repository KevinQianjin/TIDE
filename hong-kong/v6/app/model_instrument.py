"""Private field instrument. Imported by test apparatus or after reveal only."""

import hashlib
import numpy as np
from challenge_sensor import random_normal, JudgeDevice
from model_field import check_targets, response, public_data, FIELD
from hydraulic_rank import WIDTH


def field_packet(device, targets):
    p = device.plant
    responding = None
    if device.online is not None:
        responding = np.zeros(p.n, dtype=bool)
        links = p.pairs[device.online].ravel()
        responding[links[links >= 0]] = True
    ids = check_targets(device.m, targets, responding)
    sites = np.flatnonzero(p.imbalance)
    signal = response(device.m, sites, p.imbalance[sites], ids)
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


def read_device(device, request, index):
    if request["site"] == FIELD:
        if not isinstance(device, JudgeDevice) or device.kind != "adaptive":
            raise ValueError("Wrong instrument")
        return field_packet(device, request["ask"])
    return device.read(request, index)
