"""Sensor-only transport. No shared interpreter heap for an interactive job.

A fixed worker command, minimal environment and anonymous stdio pipes avoid
passing operator inputs through filenames, arguments, environment or objects.
This is process separation for a local simulation, not an OS security sandbox.
"""
from __future__ import annotations
from pathlib import Path
import os
import sys
import json
import subprocess
import weakref

from .replay_runtime import supports_reference_kernel

APP=Path(__file__).resolve().parents[1]


def dispose(p):
    try:
        p.stdin.close()
        p.stdout.close()
    except (ValueError,OSError):
        pass
    try:
        p.wait(timeout=2)
    except subprocess.TimeoutExpired:
        p.kill()
        p.wait()


class Channel:
    def __init__(self,kind,*,isolated):
        if kind not in ("supply","drains","pulsed","limited"):
            raise ValueError("Unknown physical system")
        self.process=self.local=self._release=None
        self.closed=False
        if isolated:
            env={name:os.environ[name] for name in ("SYSTEMROOT","WINDIR","TMP","TEMP") if name in os.environ}
            env.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
            # Match the replay process without forwarding arbitrary environment values.
            if os.environ.get("OPENBLAS_CORETYPE")=="Haswell" and supports_reference_kernel():
                env["OPENBLAS_CORETYPE"]="Haswell"
            command=[sys.executable,"-I","-B","-X","utf8","-c",
                     "import sys;sys.path.insert(0,sys.argv[1]);from harbour.decision import main;main(sys.argv[2])",
                     str(APP),kind]
            self.process=subprocess.Popen(command,cwd=str(APP),env=env,stdin=subprocess.PIPE,
                   stdout=subprocess.PIPE,stderr=None,close_fds=True,
                   creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            self._release=weakref.finalize(self,dispose,self.process)
        else:
            # Bulk validation avoids starting thousands of interpreters.
            # It uses the same program, opening and fixed-width parser.
            from .decision import create
            self.local=create(kind)

    def _read(self):
        raw=self.process.stdout.readline()
        if not raw:
            self.close()
            raise ValueError("Policy worker stopped. Restart the inspection.")
        return json.loads(raw)

    def opening(self):
        if self.closed:
            raise ValueError("Policy worker closed")
        return self._read() if self.process else self.local.status()

    def send(self,values):
        if self.closed or type(values) is not list or len(values) not in (0,3,10,57):
            raise ValueError("Invalid sensor packet")
        if any(type(x) not in (int,float) for x in values):
            raise ValueError("Only numeric channels are allowed")
        packet=json.dumps(values,separators=(",",":"),allow_nan=False).encode("ascii")+b"\n"
        if len(packet)>1024:
            raise ValueError("Oversized sensor packet")
        if self.process is None:
            return self.local.step(json.loads(packet))
        try:
            self.process.stdin.write(packet)
            self.process.stdin.flush()
            return self._read()
        except (BrokenPipeError,OSError):
            self.close()
            raise ValueError("Policy worker unavailable. Restart the inspection.") from None

    def close(self):
        if self._release:
            self._release()
        self.closed=True
