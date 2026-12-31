"""Transport for the second sparse algorithm, leaving the frozen control intact."""

import os
import sys
import threading
import subprocess
import queue
from common import ROOT
from city_map import mode_name
from city_plant import Channel
from sparse_plant import FieldJob, FieldDriver


class SearchChannel(Channel):
    """Launch the new observer with a public binary name, mode, and nothing
    case-specific. Reuse the closed numeric pipe, parser, timeouts and teardown.
    """

    def __init__(self, mode):
        mode = mode_name(mode)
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
            [sys.executable, "-I", "-B", "-X", "utf8", "-u", "-m", "field_search", mode],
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


class SearchJob(FieldJob):
    def __init__(self, plant, coverage, offline):
        self.plant = plant
        self.driver = FieldDriver(plant, coverage, offline)
        self.channel = SearchChannel(plant.mode)
        self.report = self.decorate(self.channel.report)
