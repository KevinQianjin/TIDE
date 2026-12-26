"""Fixed validation of the independent SWMM storage model, no hidden threshold changes."""

import json
import sys
import hashlib
import time
import argparse
import subprocess
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from common import ROOT

sys.path.insert(0, str(ROOT / "tools"))
from convergence import study, records
from city_audit import partition
from city_rain import branches
from storage_wave import solve
from city_map import catalogue, arrays

TEMP = ROOT / ".run/storage"
TICKS = (60, 180, 360)
FOLDER = ROOT / "reports/adaptive"


def fixed(clean):
    d = arrays("drain")
    sites = {"SWD7061807": 93, "SWD4061772": 78, "SWD7045158": 85}
    levels = np.zeros(len(d["a"]))
    if not clean:
        levels = np.array([sites.get(item["id"], 0) for item in catalogue("drain")["links"]], float)
        assert np.count_nonzero(levels) == len(sites)
    rain = np.full(len(levels), 90.0)
    return levels, d["mid"], rain, rain


def exercise(world, group, net, quick=False, **opts):
    original = None
    for dt in (0.5, 0.25, 0.125, 0.0625):
        info, v = solve(world, components=group, prepared=net, step=dt, **opts)
        if original is None:
            original = info["error"]
        if info["ok"]:
            break
    info["initialError"] = original
    return info, v


def small_set():
    out = []
    for j, r in enumerate(records()[0]):
        w, net = study(j)
        info, _ = exercise(w, None, net)
        x, y = info["volume"], r["wave"]
        out.append(
            dict(
                info,
                id=r["id"],
                originalDynamicWave=y,
                dynamicError=r["error"],
                quick=r["approximate"],
                divergent=abs(x - y) > max(5.0, 0.2 * max(x, y)),
            )
        )
        print(j, r["id"], round(info["error"], 5), round(x, 2), round(y, 2), flush=True)
    return out


def work(opt):
    mode = opt.job
    batch = partition(opt.workers)[opt.shard]
    world = fixed(mode == "reference")
    net = branches(arrays("drain"), *world)
    d = arrays("drain")
    comps = d["component"][d["a"]]
    ixlist = []
    signals = []
    with (TEMP / f"{mode}-{opt.shard}.jsonl").open("w") as f:
        for ordinal, group in enumerate(batch):
            links = np.flatnonzero(np.isin(comps, group))
            if mode == "reference":
                info, values = exercise(
                    world, group, net, stop=TICKS[-1], stamps=TICKS, sample=links, integrate=False
                )
                ixlist.append(links)
                signals.append(values.astype("f4"))
            else:
                info, _ = exercise(world, group, net)
            assert info["segments"] == len(links)
            info["label"] = int(min(group))
            f.write(json.dumps(info) + "\n")
            f.flush()
            if ordinal % 50 == 49:
                print("slice", opt.shard, ordinal + 1, len(batch), flush=True)
    if signals:
        np.savez(
            TEMP / f"sample-{opt.shard}.npz",
            idx=np.concatenate(ixlist),
            samples=np.concatenate(signals, axis=1),
        )


def main(opt):
    TEMP.mkdir(exist_ok=True, parents=True)
    if opt.shard is not None:
        return work(opt)
    t = time.monotonic()
    if opt.job == "local":
        a = small_set()
    else:

        def task(k):
            subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-X",
                    "utf8",
                    "-u",
                    __file__,
                    "--workers",
                    str(opt.workers),
                    "--job",
                    opt.job,
                    "--shard",
                    str(k),
                ],
                cwd=ROOT,
                check=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )

        with ThreadPoolExecutor(opt.workers) as pool:
            list(pool.map(task, range(opt.workers)))
        a = [
            json.loads(r)
            for k in range(opt.workers)
            for r in (TEMP / f"{opt.job}-{k}.jsonl").read_bytes().splitlines()
        ]
        assert (
            len(a) == 694
            and sum(r["segments"] for r in a) == 135248
            and sum(r["groups"] for r in a) == 16918
        )
    vol = sum(r["inflow"] for r in a)
    signed = sum(r["inflow"] * r["error"] for r in a) / vol
    absolute = sum(r["inflow"] * abs(r["error"]) for r in a) / vol
    grade = dict(
        solver="US EPA SWMM 5.2.4 storage / rating curves",
        geometry="volume lumped into shafts. One directed rating per reach. No conduit inertia.",
        job=opt.job,
        elapsed=round(time.monotonic() - t, 3),
        batches=len(a),
        firstPass=sum(abs(r["initialError"]) < 0.1 for r in a),
        passed=sum(r["ok"] for r in a),
        maxAbsolute=max(abs(r["error"]) for r in a),
        weightedAbsolute=absolute,
        signed=signed,
        accepted=bool(absolute < 0.1 and all(r["ok"] for r in a)),
        groups=sum(r["groups"] for r in a),
        segments=sum(r["segments"] for r in a),
        warnings=sum(r["warnings"] for r in a),
        inflow=vol,
        volume=sum(r["volume"] for r in a) if opt.job != "reference" else None,
        divergent=sum(r["divergent"] for r in a) if opt.job == "local" else None,
    )
    print(grade, flush=True)
    report = FOLDER if opt.reference else TEMP
    report.mkdir(parents=True, exist_ok=True)
    if opt.job == "reference" and grade["accepted"]:
        x = np.full((3, 135248, 2), np.nan, "f4")
        for j in range(opt.workers):
            with np.load(TEMP / f"sample-{j}.npz", allow_pickle=False) as f:
                x[:, f["idx"]] = f["samples"]
        assert np.isfinite(x).all()
        path = (ROOT / "data/adaptive" if opt.reference else TEMP) / "drain-reference.npz"
        np.savez_compressed(path, samples=x, times=TICKS)
        grade["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    (report / ("swmm-" + opt.job + ".json")).write_text(
        json.dumps(dict(grade, rows=a), indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--job", choices=["reference", "local", "district"], required=True)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--shard", type=int)
    p.add_argument("--reference", action="store_true")
    main(p.parse_args())
