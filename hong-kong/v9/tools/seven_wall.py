"""Host-only AppContainer transport for independent, paired numeric trials."""
import json
import os
import shutil
import struct
import queue
import threading
from types import SimpleNamespace
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]
from common import WORK
from receipts import canonical, digest, require
import chamber
import lowbox


def public_tree():
    public = dict(chamber.manifest(selection="seven"))
    public["app/seven_batch.py"] = chamber.digest(ROOT/"tools/seven_batch.py")
    return public


def slot_name(identity, index, arm):
    require(type(index) is int and 0 <= index < 16 and arm in ("v6","v7"))
    return digest(f"HK-7-{identity}-{index}-{arm}")[:26]


def sandbox(public):
    identity = digest(canonical([public, str(ROOT), "isolated-batch-v7"]))
    return WORK/"chamber"/("r"+identity[:9]), identity


def validate(folder, public):
    require(folder.resolve().is_relative_to(WORK.resolve()) and not folder.is_junction())
    active = set()
    for file in folder.rglob("*"):
        require(not file.is_symlink() and not file.is_junction())
        if file.is_file():
            key = file.relative_to(folder).as_posix()
            require(key in public and chamber.digest(file)==public[key], "Non-public file in trial tree")
            active.add(key)
    require(active==set(public), "Incomplete public tree")


def prepare():
    """Grant RX on a new, empty public-only directory, never on this project."""
    public = public_tree()
    folder, identity = sandbox(public)
    require(folder.resolve().is_relative_to(WORK.resolve()) and not folder.parent.is_symlink()
            and not folder.parent.is_junction())
    folder.mkdir(parents=True,exist_ok=True)
    canary = folder.parent / "outside-probe"
    if not canary.exists():
        canary.write_bytes(b"read access must be denied")
    require(not canary.is_symlink() and canary.read_bytes()==b"read access must be denied")
    if not any(folder.iterdir()):
        for i in range(10):
            for arm in ("v7","v6"):
                lowbox.grant(folder, slot_name(identity, i, arm))
        (folder / ".run").mkdir()
        for key, h in public.items():
            src = ROOT / ("tools/seven_batch.py" if key=="app/seven_batch.py" else key)
            dst = folder/key
            require(dst.resolve().is_relative_to(folder.resolve()))
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src, dst)
    validate(folder, public)
    return folder, identity


class Proxy:
    """Minimal envelope matching the v6 numeric referee. No scenario reference."""
    def __init__(self, pipe):
        self.pipe = pipe
        self.mobile = {}
        self.base = SimpleNamespace(contrasts={})
        self.row, mobile, direct = pipe.receive()
        require(not mobile and not direct and not self.row["steps"])
        self.pending = self.row.get("pending")
        require(self.pending and self.pending["site"] == -1)

    def report(self):
        return self.row

    def accept(self, packet):
        require(self.pending is not None)
        # The frozen judge has already validated each plain integer and
        # shape. Do not serialise a request, world, object or case identifier.
        raw = np.asarray(packet, dtype="<i4")
        require(raw.ndim==1 and len(raw)<=4*1024*1024)
        self.pipe.send(raw)
        self.row, mobile, direct = self.pipe.receive()
        self.pending = self.row.get("pending")
        if not self.pending:
            self.mobile = {i:SimpleNamespace(verdict=v,record=dict(z=z)) for i,v,z in mobile}
            self.base.contrasts = {i:(v,) for i,v in direct}
            self.pipe.checked += 1
        return self.row


class Remote:
    def __init__(self, mode, arm, slot):
        self.mode = mode
        self.arm = arm
        public = public_tree()
        folder, identity = sandbox(public)
        self.checked = 0
        self.queue = queue.Queue()
        self.error = bytearray()
        name = slot_name(identity, slot, arm)
        self.proc = lowbox.Process(folder,name,mode,"six_batch" if arm=="v6" else "seven_batch")
        self.profile = self.proc.profile
        self.proof = dict(self.proc.proof, public=digest(canonical(public)),
                          controller=chamber.fingerprint(selection="seven" if arm=="v7" else "six"),
                          arm=arm, mode=mode, files=len(public))
        def reader():
            try:
                for line in iter(self.proc.stdout.readline,b""):
                    self.queue.put(line)
            finally:
                self.queue.put(None)
        def errors():
            for line in iter(self.proc.stderr.readline,b""):
                if len(self.error)<4000:
                    self.error.extend(line)
        self.reader = threading.Thread(target=reader,daemon=True)
        self.errors = threading.Thread(target=errors,daemon=True)
        self.reader.start()
        self.errors.start()
        try:
            checks = self.receive()
            require(checks==dict(outsideDenied=True,networkDenied=True,writeDenied=True))
            self.proof.update(checks)
        except BaseException:
            self.proc.close()
            raise

    def receive(self):
        line = self.queue.get(timeout=100)
        if not line:
            self.errors.join(1)
            raise RuntimeError(self.error.decode("utf8","replace"))
        return json.loads(line)

    def send(self, raw):
        self.proc.stdin.write(struct.pack("<I",len(raw)))
        self.proc.stdin.write(raw.tobytes())
        self.proc.stdin.flush()

    def make(self, mode, arm):
        require(self.mode==mode and self.arm==arm)
        return Proxy(self)

    def close(self):
        try:
            self.proc.stdin.close()
            code = self.proc.wait(12000)
        finally:
            self.proc.close()
        self.reader.join(1)
        self.errors.join(1)
        require(self.profile not in lowbox.LIVE and self.proc.profile is None and code==0)
        self.proof.update(cleanExit=True,profileRemoved=True,cases=self.checked)
        return self.proof
