"""Locked transfer study on fresh worlds. Paired physical streams and costs.

Each network: 64 worlds x 16 independent station configurations. Include
192 additional worlds at the preregistered 10% / 20% scenario. That gives
256 independent worlds at the focus combination. Do not pool them as 1216
independent systems. The first 64 focus runs are shared by both summaries.
"""

import sys
import json
import subprocess
import gzip
import hashlib
import argparse
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import numpy as np
from common import ROOT

sys.path.insert(0, str(ROOT / "tools"))
from transfer_set import read, scenario, MODES
from sparse_bench import fingerprint, run, score, DEST
from sparse_plant import FieldDriver
from city_plant import District
from field_search import Search
from field_job import SearchChannel
from hydraulic_rank import COVERAGES, OUTAGES
from adaptive_meter import graph

FOCUS = (10, 20)
DATA = ROOT / ".run/locked"
ARMS = ("control", "production")


def sources():
    extra = [
        "app/field_search.py",
        "app/field_job.py",
        "app/inverse_flow.py",
        "app/rating_rank.py",
        "native/influence.c",
        "runtime/native/influence.dll",
        "data/physics/ratings.npz",
        "tools/transfer_set.py",
    ]
    return dict(fingerprint(), **{f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest() for f in extra})


@lru_cache(maxsize=1)
def summary_file():
    return json.loads((DEST / "transfer-physics.json").read_text())


def inspect(driver, separate=False):
    actor = Search(driver.mode, True)
    ipc = SearchChannel(driver.mode) if separate else None
    first24 = None
    try:
        while actor.pending:
            site = actor.pending["site"]
            if ipc:
                assert ipc.report["pending"] == actor.pending
            packet = driver.read(site)
            if site < 0:
                remote = hashlib.sha256(packet.tobytes()).hexdigest()
            rep = actor.accept(packet)
            if ipc:
                result = ipc.update(packet.tolist())
            if len(actor.history) == 25:
                first24 = list(actor.points)
        if ipc:
            assert {k: v for k, v in result.items() if k != "env"} == {
                k: v for k, v in rep.items() if k != "env"
            }
            assert len(result["env"]) == (actor.n if actor.drain else 1)
    finally:
        if ipc:
            ipc.close()
    assert first24 is not None and rep["visits"] <= 203
    assert rep["status"] in ("uncertain", "partial") and rep["confidence"] is None
    assert all(i in driver.count and driver.count[i] <= 3 for i in rep["points"])
    assert (
        rep["unknown"] > 0 and rep["scope"]["activeZones"] + rep["unseenZones"] == rep["scope"]["zones"]
    )
    assert rep["channels"] == (driver.online + rep["visits"]) * 3
    return dict(
        remote=remote,
        first=actor.first,
        top=actor.initial_top.tolist(),
        at24=first24,
        points=rep["points"],
        checks=[q["site"] for q in actor.history[1:]],
        visits=rep["visits"],
        km=rep["fleet"]["km"],
        minutes=rep["fleet"]["elapsed"],
        cost=rep["cost"],
        unseen=rep["unseenZones"],
        unknown=rep["unknown"],
        adjoint=rep["adjoint"],
        status=rep["status"],
        delayed=rep["scope"]["delayed"],
        ipc=separate,
        updates=rep["rankUpdates"],
        audits=rep["audits"],
    )


def run_world(m, j, split="transfer", smoke=False):
    levels, coords, weather, seed = scenario(m, split, j)
    bundle = read(m, split, j)
    gold = np.flatnonzero(levels).tolist()
    assert np.array_equal(bundle["ids"], gold) and seed == int(bundle["seed"])
    audit = summary_file()[f"{m}-{split}"]["rows"][j]
    signal = bundle["signal"]
    assert audit["ok"] and audit["sha"] == hashlib.sha256(signal.tobytes()).hexdigest()
    case = District(m, levels, np.full(len(levels) if m == "drain" else 1, weather), coords, seed=seed)
    devices = [(c, o) for c in COVERAGES for o in OUTAGES]
    if j >= 64 or smoke:
        devices = [FOCUS]
    for c, o in devices:
        t = time.monotonic()
        noise = 916789007901 + 10000000 * int(m == "drain") + 10000 * j + c * 100 + o
        a = FieldDriver(case, c, o, noise, signal)
        b = FieldDriver(case, c, o, noise, signal)
        first = score(run(a, "graph"), gold)
        second = score(inspect(b, smoke or (j in (0, 1, 3, 6, 7, 12) and (c, o) == FOCUS)), gold)
        assert first["remote"] == second["remote"]
        active = np.zeros(case.n, bool)
        active[a.ids] = True
        zone = graph(m)["zone"]
        observed_zones = np.bincount(zone[active], minlength=int(zone.max()) + 1) > 0
        yield dict(
            mode=m,
            j=j,
            coverage=c,
            offline=o,
            online=a.online,
            installed=a.installed,
            n=len(gold),
            truth=gold,
            levels=levels[gold].astype(int).tolist(),
            metered=active[gold].tolist(),
            coveredZone=observed_zones[zone[gold]].tolist(),
            control=first,
            production=second,
            seconds=round(time.monotonic() - t, 5),
        )


def temp(mode, j):
    return DATA / f"{mode}-{j}.json"


def worker(opt):
    # Odd worker stride avoids assigning all large networks to one process.
    tasks = [(m, j) for j in range(256) for m in MODES]
    for mi, (mode, j) in enumerate(tasks[opt.worker :: opt.workers]):
        path = temp(mode, j)
        if opt.resume and path.exists() and json.loads(path.read_bytes())["stamp"] == opt.stamp:
            continue
        data = list(run_world(mode, j))
        mid = path.with_suffix(".tmp")
        mid.write_text(json.dumps(dict(stamp=opt.stamp, rows=data), allow_nan=False), encoding="ascii")
        mid.replace(path)
        if j < 64 or not mi % 8:
            print(mode, j, round(sum(x["seconds"] for x in data), 2), flush=True)


def ratio(a, b):
    return round(float(a / b), 7) if b else None


def calc(rows):
    idx = np.array([r["j"] for r in rows])
    size = int(max(idx)) + 1
    assert size in (64, 256) and (np.bincount(idx) == len(rows) // size).all()
    w = np.random.default_rng(54273962).multinomial(size, np.full(size, 1 / size), 4096)

    def clusters(x):
        return np.bincount(idx, weights=x, minlength=size)

    n = clusters([r["n"] for r in rows])
    positive = clusters([r["n"] > 0 for r in rows])

    def ci(x, b=n):
        num = w @ x
        den = w @ b
        return np.quantile(num[den > 0] / den[den > 0], [0.025, 0.975]).round(6).tolist()

    def stats(u):
        return dict(rate=ratio(u.sum(), n.sum()), ci=ci(u), hits=int(u.sum()))

    hits = [clusters([r[a]["tp"] for r in rows]) for a in ARMS]
    cost24 = [clusters([r[a]["tp24"] for r in rows]) for a in ARMS]
    out = dict(
        worlds=size,
        configurations=len(rows),
        total=int(n.sum()),
        affected=int(positive.sum()),
        delta=stats(hits[1] - hits[0]),
        delta24=stats(cost24[1] - cost24[0]),
    )
    for k, a in enumerate(ARMS):
        p = [r[a] for r in rows]

        def avg(v):
            return round(float(np.mean([q[v] for q in p])), 6)

        def total(v):
            return sum(q[v] for q in p)

        matched = clusters([q["match"] for q in p])
        by = {}
        for label in ("metered", "unmetered", "blindZone", "weak1-9", "nonweak", "single", "multi"):
            found = 0
            denom = 0
            for r in rows:
                tally = set(r[a]["points"])
                for i, level, seen, z in zip(r["truth"], r["levels"], r["metered"], r["coveredZone"]):
                    if {
                        "metered": seen,
                        "unmetered": not seen,
                        "blindZone": not z,
                        "weak1-9": level < 10,
                        "nonweak": level >= 10,
                        "single": r["n"] == 1,
                        "multi": r["n"] > 1,
                    }[label]:
                        found += int(i in tally)
                        denom += 1
            by[label] = dict(hits=found, total=denom, rate=ratio(found, denom))
        out[a] = dict(
            allVisits=stats(hits[k]),
            at24=stats(cost24[k]),
            false=total("fp"),
            false24=total("fp24"),
            falseWhenClear=sum(r[a]["fp"] > 0 and not r["n"] for r in rows),
            missed=total("miss"),
            precision=ratio(total("tp"), total("tp") + total("fp")),
            positiveSetHits=total("match"),
            positiveSetRecovery=ratio(total("match"), positive.sum()),
            setCI=ci(matched, positive),
            rankedTop24=ratio(total("top24"), n.sum()),
            rankedTop96=ratio(total("top96"), n.sum()),
            visits=avg("visits"),
            cost=avg("cost"),
            minutes=avg("minutes"),
            km=avg("km"),
            partial=sum(q["status"] == "partial" for q in p),
            inconclusive=sum(q["status"] == "uncertain" for q in p),
            by=by,
        )
    return out


def aggregate(rows):
    assert len(rows) == 2432
    assert len({(r["mode"], r["j"], r["coverage"], r["offline"]) for r in rows}) == len(rows)
    out = {}
    for mode in MODES:
        grid = [r for r in rows if r["mode"] == mode and r["j"] < 64]
        focus = [r for r in rows if r["mode"] == mode and (r["coverage"], r["offline"]) == FOCUS]
        assert len(grid) == 1024 and len(focus) == 256
        out[mode] = dict(grid=calc(grid), focus=calc(focus), coverage={}, device={})
        for c in COVERAGES:
            part = [r for r in grid if r["coverage"] == c]
            out[mode]["coverage"][str(c)] = calc(part)
            for o in OUTAGES:
                out[mode]["device"][str(c) + "/" + str(o)] = calc([r for r in part if r["offline"] == o])
    return out


def main(opt):
    if opt.smoke:
        for m in MODES:
            r = next(run_world(m, 5, "calibrate", True))
            print(m, r["seconds"], r["production"]["tp"], r["production"]["visits"])
        return
    if opt.worker is not None:
        return worker(opt)
    DATA.mkdir(parents=True, exist_ok=True)
    hashes = sources()
    stamp = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()

    def launch(j):
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-X",
                "utf8",
                "-u",
                __file__,
                "--worker",
                str(j),
                "--workers",
                str(opt.workers),
                "--stamp",
                stamp,
            ]
            + (["--resume"] if opt.resume else []),
            cwd=ROOT,
            check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )

    with ThreadPoolExecutor(opt.workers) as p:
        list(p.map(launch, range(opt.workers)))
    rows = []
    assert hashes == sources()
    for m in MODES:
        for j in range(256):
            record = json.loads(temp(m, j).read_bytes())
            assert record["stamp"] == stamp
            rows += record["rows"]
    info = dict(
        batches=2432,
        worlds=512,
        modes=MODES,
        focus=FOCUS,
        clusters=4096,
        sources=hashes,
        metrics=aggregate(rows),
    )
    dest = DEST if opt.reference else DATA
    data = b"".join(
        json.dumps(row, allow_nan=False, separators=(",", ":")).encode() + b"\n" for row in rows
    )
    info["sha256"] = hashlib.sha256(data).hexdigest()
    (dest / "transfer.jsonl.gz").write_bytes(gzip.compress(data, mtime=0))
    (dest / "transfer.json").write_text(json.dumps(info, allow_nan=False, indent=2) + "\n")
    for m in MODES:
        for group in ("grid", "focus"):
            q = info["metrics"][m][group]
            print(
                m,
                group,
                q["control"]["at24"],
                q["production"]["at24"],
                q["production"]["allVisits"],
                "delta",
                q["delta24"],
                "fp",
                q["production"]["false"],
                flush=True,
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--worker", type=int)
    p.add_argument("--workers", type=int, default=5)
    p.add_argument("--stamp")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--reference", action="store_true")
    p.add_argument("--smoke", action="store_true")
    main(p.parse_args())
