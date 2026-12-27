"""Repeat control for a v6 survey, outside the inference chamber.

The judge may pause to issue a second commitment. A deterministic comparison
of two meter sweeps selects *one* unmodified packet. Neither the pause nor
the judge's flag goes to the observer. Both sweeps count against the same
budget. The legacy change detector and its numerical threshold are retained.
"""

import numpy as np
from protocol import PAIRED_SIGMA, unpack


def compare(mode, k, left, right):
    env = len(left) - 3 * k
    a = unpack(left, len(left))
    b = unpack(right, len(left))
    if mode not in ("supply", "drain") or k < 1 or env < 3 or env % 3:
        raise ValueError("Invalid repeat survey")
    shifts = np.linalg.norm((b[env:] - a[env:]).reshape(k, 3), axis=1)
    peak = int(np.argmax(shifts))
    station = float(shifts[peak] / (np.sqrt(2.0) * PAIRED_SIGMA))
    now = b[:env].reshape(3, -1).mean(0)
    previous = np.asarray(left[:env], dtype=float).reshape(3, -1).mean(0) * 0.1
    std = 2.5 if mode == "drain" else 1.8
    context = float(np.max(np.abs(now - previous))) / (std * np.sqrt(2 / 3))
    signal = max(context, station)
    return dict(
        signal=round(signal, 5),
        threshold=6.7,
        station=peak,
        detected=bool(signal > 6.7),
        channel="station" if station >= context else "weather" if mode == "drain" else "demand",
        stationSignal=round(station, 5),
        environmentSignal=round(context, 5),
    )


class Repeat:
    def __init__(self, mode):
        self.mode = mode
        self.first = None
        self.test = None

    def advance(self, session, packet):
        before = session.report
        k = before["meters"]
        if self.test is None and self.first is None:
            if before["steps"] or before["pending"]["site"] != -1:
                raise ValueError("Survey must start at the first request")
            self.first = packet.copy()
            waiting = dict(before)
            waiting.pop("ask", None)
            waiting.update(
                pending=dict(site=-5, purpose="stability", gain=0.0, stations=k),
                cost=round(3.6 * k, 2),
                channels=k,
                seconds=10,
                sweeps=1,
                steps=1,
                available=k,
                unknown=0,
            )
            return waiting
        if self.test is None:
            self.test = compare(self.mode, k, self.first, packet)
            if not self.test["detected"]:
                packet = self.first
            self.first = None
        # Only the original, chosen station packet is submitted to the same
        # observer that handles any ordinary challenge. The caller sees
        # the extra expense and change decision in the signed transcript.
        measured = session.send_measurements(packet)
        row = dict(measured)
        row["stability"] = self.test
        row["cost"] = round(row["cost"] + 3.6 * k, 2)
        row["channels"] += k
        row["seconds"] += 10
        row["sweeps"] += 1
        row["steps"] += 1
        if row["steps"] > 204:
            raise ValueError("Repeat budget exceeded")
        if row["steps"] == 204 and row["pending"]:
            session.close(strict=True)
            row.update(status="uncertain", pending=None)
        return row
