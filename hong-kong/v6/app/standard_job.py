"""Free simulation transport for the same availability-aware public observer.

The blind challenge uses the stricter AppContainer transport. This process
receives only pipe readings, with no case ID, initial settings or seed.
"""

import os
import queue
import secrets
import subprocess
import sys
import threading
from city_plant import Channel
from common import ROOT
from challenge_sensor import JudgeDevice, stations


class Link(Channel):
    def __init__(self, mode):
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
            [sys.executable, "-I", "-B", "-X", "utf8", "-u", "-m", "station_feed", mode],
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
        except BaseException:
            self.close()
            raise


class StandardJob:
    def __init__(self, plant, available, layout_seed, noise_pct=100):
        self.gauges = JudgeDevice.from_plant(
            plant, stations(layout_seed, len(plant.pairs), available), secrets.token_hex(32), noise_pct
        )
        self.channel = Link(plant.mode)
        self.report = self.channel.report

    def step(self):
        action = self.report["pending"]
        if action:
            req = dict(site=action["site"], ask=self.report.get("ask", []))
            packet = self.gauges.read(req, self.report["steps"])
            self.report = self.channel.update(packet)
        return self.report

    def close(self):
        self.channel.close()
