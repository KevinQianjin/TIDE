"""Calibrate the stopping policy on independent, complete paid-check traces.

Every candidate policy stops at a prefix of the same active process. A
cut never changes ranking, sampling time or confirmation. Include every
repeat needed to resolve the next proposed site. Never use the test seeds.
"""

import argparse
import concurrent.futures
import gzip
import json
import subprocess
import sys
from collections import Counter
import numpy as np

from common import ROOT, DATA
from receipts import digest, require, canonical
from chamber import files
from challenge_sensor import JudgeDevice
from blind_engine import ask, check_packet, LIMIT
from six_instrument import read_six
from six_observer import Investigator
from six_priority import action_value
from selection import MOBILE_LIMIT

sys.path.insert(0, str(ROOT / "tools"))
from selection_bench import make_world, clustered

SEED = 1209781991
COUNT = 1536
FOLDER = ROOT / "reports/autonomy"
FEE = 0.010
CEILING = 7.0
MAX_SITE = 3
POWERS = (0, 2, 4, 8, 12, 16)
LATE = (1, 1.5, 2, 4)
CUTS = (
    0.001,
    0.002,
    0.003,
    0.004,
    0.005,
    0.006,
    0.008,
    0.010,
    0.012,
    0.016,
    0.020,
    0.025,
    0.035,
    0.05,
    0.075,
    0.10,
    0.15,
    0.20,
    0.30,
    0.40,
    0.55,
    0.7,
    0.9,
)


def sources(mode):
    other = "drain" if mode == "supply" else "supply"
    paths = [
        p
        for p in files("six")
        if not p.startswith("runtime/")
        and not p.endswith("-stop.npz")
        and not p.endswith(other + "-attention.npz")
    ]
    paths.extend(
        [
            "tools/six_dispatch.py",
            "tools/selection_bench.py",
            "app/six_instrument.py",
            "app/challenge_sensor.py",
            "app/blind_engine.py",
            "app/city_plant.py",
        ]
    )
    return {k: digest((ROOT / k).read_bytes()) for k in paths}


def scene(mode, j):
    # Availability, fault count and noise are independent draws. All are
    # private to the apparatus. Full and empty grids have no dispatch choice.
    rng = np.random.default_rng([SEED, 31 if mode == "drain" else 67, j])
    pct = int(rng.choice([1, 4, 8, 12, 18, 25, 32, 37, 47, 54, 68, 75, 85, 93, 99]))
    noise = int(rng.choice([100, 150, 200]))
    population = int(rng.integers(0, 14))
    world = make_world(mode, SEED, j, count=population)
    salt = digest(f"schedule-calibration-{mode}-{SEED}-{j}")
    dev = JudgeDevice(mode, world, salt, "adaptive", pct, noise)
    cluster = bool(rng.integers(0, 2))
    if cluster:
        clustered(dev, int(salt[:14], 16))
    return world, dev


def trace(mode, j):
    world, dev = scene(mode, j)
    observer = Investigator(mode, branch="trace")
    r = observer.report()
    visits = Counter()
    issued = []
    count = 0
    while observer.pending:
        request = ask(r)
        i = request["site"]
        require(count < LIMIT)
        if i >= 0:
            require(visits[i] < MAX_SITE)
            visits[i] += 1
        if observer.active is not None:
            require(not observer.selector.live[i] and r["ask"] == [4])
            if i not in observer.mobile:
                o = observer.field.opportunity
                require(o and o["issued"] == observer.mobileCount)
                issued.append([i, o["acquire"], o["contrast"], o["issued"]])
            else:
                require(i == issued[-1][0])
        raw = read_six(dev, request, count)
        check_packet(mode, "adaptive", request, raw, selection="six")
        r = observer.accept(raw)
        count += 1
    # Score only after the full candidate path is fixed.
    reference = {s[0] for s in world["sites"]}
    value = []
    for i, p, z, k in issued:
        c = observer.mobile[i]
        require(c.verdict != "confirmed" or (c.record["z"] >= 4.75 and c.record["p"] >= 0.999))
        value.append(
            [
                p,
                z,
                k,
                visits[i],
                int(i in reference and c.verdict == "confirmed"),
                int(i not in reference and c.verdict == "confirmed"),
            ]
        )
    require(sum(v[3] for v in value) == observer.mobileCount <= MOBILE_LIMIT)
    return dict(
        case=j,
        unobserved=sum(not bool(observer.selector.live[i]) for i in reference),
        decisions=value,
    )


def choose(rows):
    require(sorted(r["case"] for r in rows) == list(range(len(rows))))
    n = len(rows)
    v = np.zeros((n, MOBILE_LIMIT, 6))
    total = sum(r["unobserved"] for r in rows)
    for i, row in enumerate(rows):
        issued = hits = 0
        for j, item in enumerate(row["decisions"]):
            p, z, k, c, h, f = item
            require(
                0 < p <= 1
                and z >= 0
                and k == issued
                and 1 <= c <= MAX_SITE
                and h in (0, 1)
                and f in (0, 1)
                and h + f <= 1
            )
            issued += c
            hits += h
            require(issued <= MOBILE_LIMIT and hits <= row["unobserved"])
            v[i, j] = item
    p, z, k, c, h, f = v.transpose(2, 0, 1)
    options = []
    for power in POWERS:
        for late in LATE:
            # Use the identical portable routine, including rounding.
            a = np.array(
                [
                    action_value(u, w, r, power, late)
                    for u, w, r in zip(p.flat, z.flat, k.flat, strict=True)
                ]
            ).reshape(p.shape)
            prefix = np.minimum.accumulate(a, axis=1)
            for cut in CUTS:
                keep = prefix >= cut
                calls, hits, false = [int(x[keep].sum()) for x in (c, h, f)]
                value = hits - FEE * calls - 2 * false
                options.append(
                    dict(
                        threshold=cut,
                        power=power,
                        late=late,
                        calls=calls,
                        hits=hits,
                        false=false,
                        perWorld=round(calls / n, 6),
                        reward=round(value, 6),
                    )
                )
    eligible = [x for x in options if x["calls"] <= n * CEILING]
    require(bool(eligible))

    def key(r):
        return r["reward"], -r["false"], -r["calls"], -r["power"], -r["late"]

    best = max(eligible, key=key)
    # At each price/contrast setting show the best eligible frontier point.
    short = []
    for cut in CUTS:
        subset = [r for r in eligible if r["threshold"] == cut]
        if subset:
            short.append(max(subset, key=key))
    return dict(
        episodes=n,
        seed=SEED,
        unobserved=total,
        unitPrice=FEE,
        limit=CEILING,
        grid=len(options),
        selected=best,
        frontier=short,
    )


def tracefile(mode):
    return FOLDER / (mode + "-dispatch.jsonl.gz")


def details(mode):
    return FOLDER / (mode + "-dispatch.json")


def coefficients(mode):
    return DATA / "autonomy" / (mode + "-stop.npz")


def verify(mode):
    info = json.loads(details(mode).read_bytes())
    raw = gzip.decompress(tracefile(mode).read_bytes())
    require(digest(raw) == info["sha256"] and info["sources"] == sources(mode))
    rows = [json.loads(line) for line in raw.splitlines()]
    require(info["scores"] == choose(rows) and len(rows) == COUNT)
    picked = info["scores"]["selected"]
    require(info["weights"] == digest(coefficients(mode).read_bytes()))
    with np.load(coefficients(mode), allow_pickle=False) as f:
        require(
            f.files == ["dispatch"]
            and np.array_equal(f["dispatch"], [picked[k] for k in ("threshold", "power", "late")])
        )
    return picked


def run(m, n, workers, install):
    pre = sources(m)
    folder = ROOT / ".work" / ("dispatch-" + m)
    folder.mkdir(exist_ok=True, parents=True)

    def launch(w):
        target = folder / f"runs-{w}.jsonl"
        with target.open("wb") as f:
            subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-X",
                    "utf8",
                    "-u",
                    __file__,
                    "--mode",
                    m,
                    "--worker",
                    str(w),
                    "--count",
                    str(n),
                    "--workers",
                    str(workers),
                ],
                cwd=ROOT,
                stdout=f,
                check=True,
            )
        return [json.loads(line) for line in target.read_bytes().splitlines()]

    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        rows = sum(pool.map(launch, range(workers)), [])
    require(len(rows) == n and sources(m) == pre)
    rows.sort(key=lambda v: v["case"])
    summary = choose(rows)
    selected = summary["selected"]
    raw = "".join(canonical(v) + "\n" for v in rows).encode("ascii")
    meta = dict(sources=pre, scores=summary, sha256=digest(raw))
    if install:
        require(n == COUNT)
        np.savez_compressed(
            coefficients(m),
            dispatch=np.asarray([selected[k] for k in ("threshold", "power", "late")], float),
        )
        meta["weights"] = digest(coefficients(m).read_bytes())
        tracefile(m).write_bytes(gzip.compress(raw, mtime=0))
        details(m).write_text(json.dumps(meta, indent=2) + "\n", encoding="utf8")
        verify(m)
    print(m, n, summary["unobserved"], selected, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--workers", type=int, default=7)
    p.add_argument("--count", type=int, default=COUNT)
    p.add_argument("--mode", choices=("supply", "drain"), required=True)
    p.add_argument("--worker", type=int)
    p.add_argument("--install", action="store_true")
    opt = p.parse_args()
    require(1 <= opt.workers <= 9 and 1 <= opt.count <= COUNT)
    if opt.worker is None:
        run(opt.mode, opt.count, opt.workers, opt.install)
    else:
        for i in range(opt.worker, opt.count, opt.workers):
            print(canonical(trace(opt.mode, i)), flush=True)
