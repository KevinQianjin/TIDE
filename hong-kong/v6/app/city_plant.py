"""Private world. Only integers representing instrument readings pass to city_observer."""

import json
import os
import secrets
import sys
import threading
import queue
import subprocess
import numpy as np
from common import ROOT, finite, vec
from city_map import mode_name, arrays, pin, MAX_SITES, degrees
from city_meter import design, direct, RECEIVERS, PULSE_C, SIGMA_MS
from protocol import RAIN_SIGMA, LOCAL_SIGMA, PAIRED_SIGMA, height, quantize
import weather


def rainfield(config):
    kind = config["kind"]
    if kind == "manual":
        base = finite(config["intensity"], 0, 220)
        cells = config.get("cells", [])
        if not isinstance(cells, list) or len(cells) > 32:
            raise ValueError("At most 32 local showers")
        src = [
            (pin(c["point"]), finite(c["radius"], 25, 8000), finite(c["intensity"], 0, 220))
            for c in cells
        ]

        def rain(xy):
            r = np.full(len(xy), base, float)
            for center, radius, peak in src:
                w = np.maximum(0, 1 - np.square(xy - center).sum(1) / radius**2) ** 2
                r = (1 - w) * r + w * peak
            return r

        return rain
    if not isinstance(kind, str) or kind not in weather.INDEX:
        raise ValueError("Weather snapshot unavailable")
    with weather.LOCK:
        q = weather.INDEX[kind]
        t = config.get("issued")
        if t and t != q["issued"]:
            q = weather.PREVIOUS.get((kind, t))
            if q is None:
                raise ValueError("Weather bulletin expired")

    def rain(xy):
        return weather.colocated(degrees(xy), q)

    return rain


class District:
    """The host is a public reach. A pin may represent a modelled service branch.
    Active branches are never transmitted as a candidate list, count or mask.
    """

    @classmethod
    def create(cls, body):
        mode = mode_name(body["mode"])
        net = arrays(mode)
        n = len(net["a"])
        choices = body["sites"]
        if not isinstance(choices, list) or len(choices) > MAX_SITES:
            raise ValueError("Up to 96 faults")
        levels = np.zeros(n)
        coords = net["mid"].copy()
        for row in choices:
            i = row.get("i")
            if type(i) is not int or not 0 <= i < n or levels[i]:
                raise ValueError("Invalid or duplicate host")
            level = finite(row["level"], 1, 100)
            if not level.is_integer():
                raise ValueError("Severity must be integral")
            levels[i] = level
            coords[i] = pin(row["point"])
        if mode == "drain":
            profile = rainfield(body["weather"])
            # Fixed public catchment gauges, plus a rover rain gauge at every visited target.
            env = profile(net["mid"])
            local = env.copy()
            active = np.flatnonzero(levels)
            if len(active):
                local[active] = profile(coords[active])
        else:
            load = body.get("load", 100)
            if load not in (88, 100, 112):
                raise ValueError("Unknown demand band")
            env = [load]
            local = None
        return cls(mode, levels, env, coords, local)

    def __init__(self, mode, levels, env, coords=None, local=None, seed=None):
        self.mode = mode_name(mode)
        self.pairs, self.coeff, self.scale, self.mid = design(mode)
        self.n = len(self.mid)
        self.drain = mode == "drain"
        self.levels = vec(levels, self.n).copy()
        self.env = vec(env, self.n if self.drain else 1, 0, 220).copy()
        self.coords = self.mid.copy() if coords is None else np.asarray(coords, dtype=float).copy()
        if self.coords.shape != self.mid.shape or not np.isfinite(self.coords).all():
            raise ValueError("Bad coordinates")
        self.local = self.env if local is None else vec(local, self.n, 0, 220).copy()
        self.rng = np.random.default_rng(secrets.randbits(128) if seed is None else seed)
        net = arrays(mode)
        # Separate physical source for the simulator. Meter sensitivity is proportional
        # to the nominal test flow. Avoid dividing by the hidden restriction.
        if self.drain:
            nominal = net["cap"]
            residual = nominal - nominal * (1.0 - self.levels * 0.01)
        else:
            nominal = net["emitter"] * 100 * np.sqrt(25) / 1000.0
            residual = net["emitter"] * self.levels * np.sqrt(25) / 1000.0
        self.imbalance = 100 * residual / nominal

    def read(self, site):
        if site in (-1, -2):
            s = -1 - site
            rate = np.r_[self.imbalance, 0][self.pairs]
            volume = (self.coeff[:, :, s] * rate[:, :, None]).sum(1)
            h = height(volume, 1.0) + self.rng.normal(0, PAIRED_SIGMA, volume.shape)
            if s:
                return quantize(h)
            if self.drain:
                weather_packet = (self.env + self.rng.normal(0, RAIN_SIGMA, (3, self.n))).clip(0, 220)
            else:
                # Three readings of total metered demand relative to the public design load.
                weather_packet = self.env[0] + self.rng.normal(0, 1.8, 3)
            return quantize(weather_packet) + quantize(h)
        if type(site) is not int or not 0 <= site < self.n:
            raise ValueError("Invalid inspection")
        level = self.imbalance[site]
        signal = direct(self.scale[site], level) + self.rng.normal(0, LOCAL_SIGMA, 3)
        # Four virtual time-of-flight observations. Every visit returns the same
        # channels. At zero response only a diffuse background echo is available.
        # The location estimator cannot affect the posterior over candidate pipes.
        weight = level / (level + 0.015)
        offset = weight * (self.coords[site] - self.mid[site]) + (1 - weight) * self.rng.normal(0, 8.0, 2)
        travel = np.linalg.norm(RECEIVERS - offset, axis=1) / PULSE_C + self.rng.normal(0, SIGMA_MS, 4)
        out = quantize(signal) + quantize(travel)
        if self.drain:
            rain = (self.local[site] + self.rng.normal(0, RAIN_SIGMA, 3)).clip(0, 220)
            out += quantize(rain)
        return out

    def result(self):
        return self.levels, self.coords, self.env, self.local


class Channel:
    """No case identifier or seed passed to the subprocess. Its environment
    is constructed from a short allow-list. Packets from the browser are forbidden."""

    def __init__(self, key, profile="baseline"):
        if profile == "baseline":
            args = ["city_observer", mode_name(key)]
        elif profile in ("adaptive", "selective"):
            args = ["active_observer", mode_name(key), profile]
        elif profile == "sparse":
            args = ["sparse_observer", mode_name(key)]
        else:
            raise ValueError("Invalid observer")
        if not sys.executable:
            raise RuntimeError("Interpreter unavailable")
        env = {
            k: os.environ[k]
            for k in (
                "SYSTEMROOT",
                "WINDIR",
                "TEMP",
                "TMP",
                "PATH",
                "OPENBLAS_NUM_THREADS",
                "OMP_NUM_THREADS",
            )
            if k in os.environ
        }
        self.proc = subprocess.Popen(
            [sys.executable, "-I", "-B", "-X", "utf8", "-u", "-m", *args],
            cwd=ROOT,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            close_fds=True,
        )
        self.mail = queue.Queue()

        def receive():
            try:
                for row in iter(self.proc.stdout.readline, b""):
                    self.mail.put(row)
            finally:
                self.mail.put(None)

        self.reader = threading.Thread(target=receive, daemon=True)
        self.reader.start()
        try:
            self.report = self.recv()
        except:
            self.close()
            raise

    def recv(self):
        try:
            row = self.mail.get(timeout=15)
        except queue.Empty:
            self.close()
            raise TimeoutError("Observer timeout")
        if row is None:
            raise RuntimeError(
                "Observer stopped: " + self.proc.stderr.read(1400).decode("utf8", "replace")
            )
        return json.loads(row)

    def update(self, packet):
        if self.report["pending"] is None:
            raise ValueError("No pending reading")
        if not isinstance(packet, list) or not all(type(x) is int for x in packet):
            raise ValueError("Numeric observations only")
        self.proc.stdin.write((json.dumps(packet, separators=(",", ":")) + "\n").encode("ascii"))
        self.proc.stdin.flush()
        self.report = self.recv()
        if not self.report["pending"]:
            self.close()
        return self.report

    def close(self):
        if self.proc.stdin.closed:
            return
        try:
            self.proc.stdin.close()
        except BrokenPipeError:
            pass
        try:
            self.proc.wait(timeout=0.7)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            self.proc.wait(timeout=3)
        self.reader.join(timeout=1)
        self.proc.stdout.close()
        self.proc.stderr.close()


class Diagnosis:
    def __init__(self, plant):
        self.plant = plant
        self.channel = Channel(plant.mode)
        self.report = self.channel.report

    def step(self):
        pending = self.report["pending"]
        if pending:
            packet = self.plant.read(pending["site"])
            self.report = self.channel.update(packet)
        return self.report

    def close(self):
        self.channel.close()
