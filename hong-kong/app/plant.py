"""Environment and fixed-width, observation-only IPC. No mutable UI data crosses."""

import json
import os
import sys
import secrets
import subprocess
import threading
import queue
from common import zone, vec, ROOT
import numpy as np
from protocol import (
    LOCAL_SIGMA,
    PAIRED_SIGMA,
    RAIN_SIGMA,
    component,
    equipment,
    onsite,
    pair_height,
    partners,
    quantize,
    water_load,
)


class Plant:
    def __init__(self, key, faults, environment, seed=None):
        self.z = zone(key)
        self.is_drain = self.z["mode"] == "drain"
        self.n = len(self.z["links"])
        self.hidden = vec(faults, self.n).copy()
        self.env = vec(environment, self.n if self.is_drain else 1, 0, 220).copy()
        self.rig = equipment(self.z)
        self.pairs = partners(self.z)
        self.rng = np.random.default_rng(secrets.randbits(128) if seed is None else seed)

    def read(self, index):
        if index == -1:
            if self.is_drain:
                gauges = (self.env + self.rng.normal(0, RAIN_SIGMA, (3, self.n))).clip(0, 220)
            else:
                q = water_load(self.z)
                gauges = q * self.env[0] / 100 + self.rng.normal(0, 0.018 * q, 3)
            tr = []
            for i, j in self.pairs:
                a = component(self.z, self.rig, i, self.hidden[i], 0)
                b = component(self.z, self.rig, j, self.hidden[j], 1)
                tr.append(pair_height(a, b))
            obs = np.array(tr) + self.rng.normal(0, PAIRED_SIGMA, (len(tr), 3))
            return quantize(gauges) + quantize(obs)
        if index < 0 or index >= self.n:
            raise ValueError("Invalid probe")
        return quantize(
            onsite(self.z, self.rig, index, self.hidden[index]) + self.rng.normal(0, LOCAL_SIGMA, 3)
        )


class Channel:
    """No case identifier or seed passed to the subprocess. Its environment
    is constructed from a short allow-list. Packets from the browser are forbidden."""

    def __init__(self, key):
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
            [sys.executable, "-I", "-B", "-X", "utf8", "-u", "-m", "observer", key],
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
        self.channel = Channel(plant.z["id"])
        self.report = self.channel.report

    def step(self):
        pending = self.report["pending"]
        if pending:
            packet = self.plant.read(pending["site"])
            self.report = self.channel.update(packet)
        return self.report

    def close(self):
        self.channel.close()
