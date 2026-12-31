"""Optional whole-district SWMM audit. Parallelize only disjoint wet networks.
A single case and clock cover the district. No artificial downstream boundary,
no selected window, and no user choices enter the calculation. Child input
consists of the observer's inferred world, never a serialized Case.
"""

from __future__ import annotations
import os
import time
import json
import threading
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from common import ROOT, WORK, scratch
from city_map import arrays
from city_rain import branches, simulate
from city_wave import compare

GATE = threading.Semaphore(1)
DEFAULT = min(6, max(1, (os.cpu_count() or 2) // 2))


def partition(nworkers=DEFAULT):
    d = arrays("drain")
    sizes = np.bincount(d["component"][d["a"]])
    # Balance full connected components into small independent SWMM decks.
    # Requiring a difficult crossing to converge need not affect distant outlets.
    k = max(nworkers * 2, int(np.ceil(len(d["a"]) / 195)))
    groups = [[] for _ in range(k)]
    weight = np.zeros(k, int)
    for i in np.argsort(-sizes, kind="stable"):
        j = int(weight.argmin())
        weight[j] += sizes[i]
        groups[j].append(int(i))
    assert set(sum(groups, [])) == set(range(len(sizes)))
    # Split the sorted list among workers in alternating corridors.
    owners = [[] for _ in range(nworkers)]
    loads = np.zeros(nworkers, int)
    for i in np.argsort(-weight):
        owner = int(loads.argmin())
        owners[owner].append(groups[i])
        loads[owner] += weight[i]
    return owners


def combine(rows, elapsed):
    result = {k: sum(r[k] for r in rows) for k in ("segments", "junctions", "groups", "warnings")}
    vol = sum(r["inflow"] for r in rows)
    delta = sum(abs(r["error"]) * r["inflow"] for r in rows) / max(1.0, vol)
    signed = sum(r["error"] * r["inflow"] for r in rows) / max(1.0, vol)
    a, b = [round(sum(r[k] for r in rows), 2) for k in ("approximate", "wave")]
    result.update(
        status="done",
        engine="SWMM 5.2.4",
        step=0.5,
        batches=len(rows),
        done=len(rows),
        total=len(rows),
        error=round(delta, 5),
        signed=round(signed, 5),
        maximum=round(max(abs(x["error"]) for x in rows), 5),
        failed=sum(not x["ok"] for x in rows),
        ok=all(x["ok"] for x in rows),
        approximate=a,
        wave=b,
        divergent=bool(abs(a - b) > max(5, 0.2 * max(a, b))),
        elapsed=round(elapsed, 2),
    )
    d = arrays("drain")
    if result["groups"] != int(d["component"].max()) + 1 or result["segments"] < len(d["a"]):
        raise RuntimeError("Incomplete district coverage")
    return result


def worker(folder):
    folder = folder.resolve()
    if not folder.is_relative_to(WORK.resolve()):
        raise ValueError("Unknown job folder")
    with np.load(folder / "inferred.npz", allow_pickle=False) as data:
        world = tuple(data[k] for k in ("level", "coords", "env", "local"))
    # Only the parent materialises the 5 m terrain and routes runoff once.
    with np.load(folder / "audit.npz", allow_pickle=False) as data:
        net = dict(data)
    spill = net.pop("quick")
    net["offsets"] = dict(zip(net["extra"], net.pop("distances")))
    groups = json.loads(sys.stdin.buffer.readline(2_000_000))
    aborted = (folder / "cancel").is_file
    for group in groups:
        if aborted():
            return
        try:
            result = compare(world, components=group, prepared=(net, spill), cancel=aborted)
        except InterruptedError:
            return
        print(json.dumps(result, separators=(",", ":"), allow_nan=False), flush=True)


class Background:
    def __init__(self, world, nworkers=DEFAULT):
        self.world = world
        self.jobs = partition(nworkers)
        self.total = sum(map(len, self.jobs))
        self.rows = []
        self.result = None
        self.lock = threading.RLock()
        self.stopped = threading.Event()
        self.path = None
        self.started = time.monotonic()
        self.thread = threading.Thread(target=self.run, name="TIDE audit", daemon=True)
        self.thread.start()

    def close(self):
        self.stopped.set()
        with self.lock:
            if self.path is not None and self.path.is_dir():
                try:
                    (self.path / "cancel").touch()
                except OSError:
                    pass

    def summary(self):
        with self.lock:
            if self.result:
                return self.result
            return dict(
                status="running",
                done=len(self.rows),
                total=self.total,
                elapsed=round(time.monotonic() - self.started, 1),
                segments=sum(r["segments"] for r in self.rows),
            )

    def work(self, entry):
        if self.stopped.is_set():
            return
        path = str(self.path)
        cmd = [sys.executable, "-I", "-B", "-X", "utf8", "-u", "-m", "city_audit", path]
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
        with subprocess.Popen(
            cmd,
            cwd=ROOT,
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            close_fds=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ) as proc:
            proc.stdin.write((json.dumps(entry) + "\n").encode("ascii"))
            proc.stdin.close()
            for line in proc.stdout:
                value = json.loads(line)
                with self.lock:
                    self.rows.append(value)
            if proc.wait():
                raise RuntimeError(proc.stderr.read(1600).decode("utf8", "replace"))

    def run(self):
        try:
            while not self.stopped.is_set():
                if GATE.acquire(timeout=0.2):
                    break
            else:
                return
            try:
                with scratch() as name:
                    from pathlib import Path

                    self.path = Path(name)
                    level, coords, env, local = self.world
                    np.savez(self.path / "inferred.npz", level=level, coords=coords, env=env, local=local)
                    if self.stopped.is_set():
                        return
                    net = branches(arrays("drain"), level, coords, env, local)
                    quick = simulate(net, level, {})[0].sum(axis=0, keepdims=True)
                    net["distances"] = np.array([net["offsets"][i] for i in net["extra"]], float)
                    del net["offsets"]
                    np.savez(self.path / "audit.npz", quick=quick, **net)
                    if self.stopped.is_set():
                        return
                    with ThreadPoolExecutor(
                        max_workers=len(self.jobs), thread_name_prefix="SWMM"
                    ) as pool:
                        list(pool.map(self.work, self.jobs))
                    if not self.stopped.is_set():
                        if len(self.rows) != self.total:
                            raise RuntimeError("Incomplete check")
                        self.result = combine(self.rows, time.monotonic() - self.started)
                    with self.lock:
                        self.path = None
            finally:
                GATE.release()
        except Exception:
            import traceback

            traceback.print_exc()
            self.result = dict(status="error", unavailable=True)
        finally:
            if self.stopped.is_set():
                self.result = dict(status="cancelled", unavailable=True)


if __name__ == "__main__":
    from pathlib import Path

    worker(Path(sys.argv[1]))
