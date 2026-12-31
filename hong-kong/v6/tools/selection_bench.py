"""Paired, site-indexed, identical-world benchmarking. No UI model menu.

This process orchestrates controlled numeric trials. Production uses a separate
AppContainer. The in-process comparison does not certify process isolation.
"""

from collections import Counter
from pathlib import Path
import argparse
import concurrent.futures
import gzip
import hashlib
import json
import subprocess
import sys
import time
import numpy as np
from common import ROOT
from city_map import catalogue, pin
from city_meter import COST_STATION
from receipts import digest, require, canonical
from challenge_sensor import JudgeDevice
from model_instrument import read_device
from model_field import FIELD, MAX_FIELD
from route_value import VISIT
from autonomous import Autonomous
from selection import MOBILE_LIMIT
from station_feed import Standard
from blind_engine import ask, prediction, reading_count, LIMIT
from blind_judge import check_routes, score
from chamber import fingerprint, manifest

NETWORKS = ("supply", "drain")
GRID = (0, 1, 5, 10, 20, 37, 50, 75, 90, 99, 100)
NOISE = (100, 150, 200)
COUNTS = (0, 1, 2, 3, 4, 6, 9, 12)
ARMS = ("paired", "adaptive", "graph", "hybrid", "auto")
SUITES = ("network", "stress", "layout", "capacity")
FOLDER = ROOT / ".work" / "model-study"
DEVELOPMENT = 3912671837


def make_world(mode, seed, idx, count=None):
    links = catalogue(mode)["links"]
    rng = np.random.default_rng([int(seed), NETWORKS.index(mode), idx])
    sites = []
    used = set()
    target = COUNTS[idx % len(COUNTS)] if count is None else count
    while len(sites) < target:
        i = int(rng.integers(len(links)))
        e = links[i]
        if i in used or e["k"] in ("tie", "reservoir"):
            continue
        coords = e["g"][int(rng.integers(len(e["g"])))]
        x, y = int(round(coords[0] * 1e7)), int(round(coords[1] * 1e7))
        try:
            pin([x / 1e7, y / 1e7])
        except ValueError:
            continue
        used.add(i)
        severity = int(rng.integers(1, 101))
        if not sites and rng.random() < 1.0 / 3.0:
            severity = int(rng.integers(1, 5))
        sites.append([i, severity, x, y])
    world = dict(
        sites=sites,
        weather=int(rng.integers(0, 221)) if mode == "drain" else int(rng.choice([88, 100, 112])),
        cells=[],
    )
    if mode == "drain" and rng.random() < 0.25:
        world["cells"] = [[1141632122, 223106241, 6500, 170]]
    check_routes(mode, world)
    return world


def strategies(suite):
    return ("paired", "auto") if suite in ("stress", "capacity") else ARMS


def trials(seed, repeat, quick=False, suite="network"):
    """Independently seeded worlds at every network grid point.

    Stress and layout are separate paired experiments. Replicates in these
    do not increase the count of independent network worlds.
    """
    require(suite in SUITES)
    cases = []
    if suite == "capacity":
        for mode in NETWORKS:
            for j in range(repeat):
                world = make_world(mode, seed, j, count=96)
                for pct, noise in ((100, 100), (100, 200), (37, 150)):
                    salt = digest(f"sensor-series-{suite}-{seed}-{mode}-{j}-{pct}")
                    layout = "cluster" if pct < 100 and j % 2 else "scattered"
                    cases.append(
                        dict(
                            mode=mode,
                            j=j,
                            pct=pct,
                            noise=noise,
                            pattern=layout,
                            world=world,
                            salt=salt,
                            suite=suite,
                        )
                    )
        return cases
    width = repeat * len(COUNTS)
    grid = (5, 37, 75, 100) if quick else GRID
    for mode in NETWORKS:
        for j in range(width):
            for k, pct in enumerate(
                grid if suite == "network" else (100,) if suite == "stress" else (50,)
            ):
                idx = j + k * width
                world = make_world(mode, seed, idx)
                noise = NOISE[(k + j) % len(NOISE)]
                pattern = (
                    "cluster"
                    if 0 < pct < 100 and ((j // 2 + k + j // len(COUNTS)) % 2)
                    else "scattered"
                )
                salt = digest(f"sensor-series-{suite}-{seed}-{mode}-{j}-{pct}")
                item = dict(
                    mode=mode,
                    j=j,
                    pct=pct,
                    noise=noise,
                    pattern=pattern,
                    world=world,
                    salt=salt,
                    suite=suite,
                )
                if suite == "network":
                    cases.append(item)
                elif suite == "stress":
                    cases.extend(dict(item, noise=value) for value in NOISE)
                else:
                    cases.extend(dict(item, pattern=value) for value in ("cluster", "scattered"))
    return cases


def clustered(meter, seed):
    # Shadow a contiguous corridor at exactly the same response count.
    rng = np.random.default_rng([seed, 89])
    p = meter.plant
    mid = p.mid[p.pairs[:, 0]]
    unit = rng.normal(size=2)
    x = mid @ unit
    x += rng.normal(0, 150, len(mid)) * np.linalg.norm(unit)
    meter.online = np.sort(np.argsort(x, kind="stable")[: len(meter.online)])


class Replay:
    def __init__(self, item):
        self.item = item
        self.mode = m = item["mode"]
        self.dev = JudgeDevice(m, item["world"], item["salt"], "adaptive", item["pct"], item["noise"])
        if item["pattern"] == "cluster":
            clustered(self.dev, int(item["salt"][:14], 16))
        self.cache = {}
        self.first = {}
        self.shared = {}
        self.online = np.ones(self.dev.plant.n, bool)
        if self.dev.online is not None:
            self.online[:] = False
            ids = self.dev.plant.pairs[self.dev.online].ravel()
            self.online[ids[ids >= 0]] = True

    def take(self, request, nth):
        i = request["site"]
        # Randomness is keyed to the instrument AND its visit ordinal. A
        # strategy cannot get a new draw by reordering another visit.
        key = i, nth
        if i < 0:
            if key in self.shared:
                require(self.shared[key] == request, "Different remote equipment requested")
            else:
                self.shared[key] = request
        if key not in self.cache:
            sequence = {-1: 0, -2: 1, -3: 2 if nth == 0 else 3 + nth, FIELD: 3}.get(
                i, 10 + i * 3 + nth
            )
            value = read_device(self.dev, request, sequence)
            self.cache[key] = value
            if i < 0:
                self.first[str(i) if not nth else f"{i}/{nth + 1}"] = digest(
                    np.asarray(value, dtype="<i4").tobytes()
                )
        return self.cache[key]

    def fit(self, arm):
        engine = Standard(self.mode) if arm == "paired" else Autonomous(self.mode, arm)
        row = engine.report()
        readings = 0
        visits = Counter()
        ordinal = Counter()
        steps = channels = mobile = 0
        trace = []
        fieldVisits = []
        firstConfirmed = {}
        telemetry = []
        experts = set()
        states = set()
        while engine.pending:
            r = ask(row)
            i = r["site"]
            require(steps < LIMIT and visits[i] < 3)
            packet = self.take(r, ordinal[i])
            ordinal[i] += 1
            if not packet:
                row = engine.accept(packet)
                break
            if i >= 0:
                visits[i] += 1
                if not self.online[i]:
                    mobile += 1
                    fieldVisits.append(i)
            elif i == -1:
                channels += (
                    len(self.dev.plant.pairs) if self.dev.online is None else len(self.dev.online)
                )
            else:
                channels += len(r["ask"])
            if i < 0:
                telemetry.append(
                    [
                        i,
                        len(packet),
                        len(self.dev.plant.pairs)
                        if i == -1 and self.dev.online is None
                        else len(self.dev.online)
                        if i == -1
                        else len(r["ask"]),
                    ]
                )
            readings += reading_count(self.mode, i, packet)
            trace.append(i)
            steps += 1
            row = engine.accept(packet)
            if i >= 0 and i in row["points"] and i in fieldVisits:
                firstConfirmed.setdefault(i, mobile)
            s = row.get("selection")
            if s:
                experts.add(s["method"])
                states.add(s["assignment"])
        require(
            steps == row["steps"]
            and sum(visits.values()) == row["visits"]
            and channels == row["channels"]
        )
        require(
            abs(row["cost"] - round(channels * COST_STATION + sum(visits.values()) * VISIT, 2)) < 1e-6
        )
        require(mobile <= MOBILE_LIMIT and len(trace) <= LIMIT)
        pred = prediction(row, steps, readings, {})
        truth = self.item["world"]
        grade = score(self.mode, pred, truth)
        require(all(visits[v["i"]] > 0 for v in pred["sites"]))
        if self.item["pct"] < 100:
            require(
                not grade["exact"]
                and row["status"] in ("uncertain", "partial")
                and pred["confidence"] is None
            )
        if not self.item["pct"]:
            require(not pred["sites"] and not steps)
        s = row.get("selection") or {}
        return dict(
            hits=grade["hits"],
            mae=grade["severityMAE"],
            metres=grade["distanceMAE"],
            channelLedger=telemetry,
            fieldVisits=fieldVisits,
            fixedAt=[
                [i, firstConfirmed[i]]
                for i in sorted(firstConfirmed)
                if i in {v["i"] for v in pred["sites"]}
            ],
            confidence=row["confidence"],
            false=grade["false"],
            exact=grade["exact"],
            matched=grade["matched"],
            status=row["status"],
            mobile=mobile,
            visits=sum(visits.values()),
            readings=readings,
            cost=row["cost"],
            steps=steps,
            channels=channels,
            planned=trace,
            detected=sorted(q["i"] for q in pred["sites"]),
            recovered=sum(
                not self.online[v["i"]]
                for v in pred["sites"]
                if any(q[0] == v["i"] for q in truth["sites"])
            ),
            methods=sorted(experts),
            assignments=len(states),
            updates=s.get("updates", 0),
            changes=s.get("reassigned", 0),
            graph=s.get("graphUsed", False),
            spatial=s.get("spatial", 0),
            noise=s.get("noise"),
            groups=s.get("experts", {}),
            maxVisits=max(visits.values(), default=0),
            hydraulic=s.get("telemetry", 0),
            distinct=s.get("epochs", 0),
            masked=pred["unknown"],
            teamSeconds=row["fleet"]["elapsed"] if "elapsed" in row["fleet"] else None,
            repeats=s.get("repeatStations", 0),
            trials=s.get("repeatBatches", 0),
            drift=s.get("drift"),
            delay=s.get("lag"),
            fusion=s.get("fusionUpdates", 0),
            checked=s.get("checked", 0),
            assigned=s.get("assignment"),
            time=row["seconds"],
        )

    def run(self):
        results = {arm: self.fit(arm) for arm in strategies(self.item.get("suite", "network"))}
        rows = list(results.values())[1:]
        require(
            len(
                set(
                    (v["readings"] - (10 if self.mode == "drain" else 7) * v["visits"], v["channels"])
                    for v in rows
                )
            )
            == 1
            and all(v["channelLedger"] == rows[0]["channelLedger"] for v in rows),
            "Unmatched observation budget",
        )
        truth = [x[0] for x in self.item["world"]["sites"]]
        missing = [i for i in truth if not self.online[i]]
        return dict(
            **{k: v for k, v in self.item.items() if k not in ("world", "salt")},
            identity=digest(canonical(self.item)),
            response=int(self.online.sum()),
            responders=int(
                len(self.dev.plant.pairs) if self.dev.online is None else len(self.dev.online)
            ),
            levels=[v[1] for v in self.item["world"]["sites"]],
            truth=truth,
            missing=missing,
            survey={str(i): v for i, v in self.first.items()},
            arms=results,
        )


def aggregate(rows):
    answer = {}
    arms = strategies(rows[0].get("suite", "network"))
    for mode in NETWORKS:
        groups = {}
        for label in (
            "all",
            "partial",
            "faulted",
            "healthy",
            "weak",
            "single",
            "double",
            "triple",
            "many",
            "known",
            "live",
            "cluster",
            "scattered",
            "1x",
            "1.5x",
            "2x",
            *[str(i) for i in GRID],
        ):
            sample = [
                r
                for r in rows
                if r["mode"] == mode
                and (
                    label == "all"
                    or label == "faulted"
                    and len(r["truth"]) > 0
                    or label == "healthy"
                    and not r["truth"]
                    or label == "weak"
                    and min(r["levels"], default=101) <= 4
                    or label == "single"
                    and len(r["truth"]) == 1
                    or label == "double"
                    and len(r["truth"]) == 2
                    or label == "triple"
                    and len(r["truth"]) == 3
                    or label == "many"
                    and len(r["truth"]) >= 4
                    or label == "known"
                    and r["pct"] > 0
                    or label == "partial"
                    and 0 < r["pct"] < 100
                    or label == "live"
                    and r["pct"] == 100
                    or label == r["pattern"]
                    or label == str(r["pct"])
                    or label == f"{r['noise'] / 100:g}x"
                )
            ]
            if not sample:
                continue
            truth = sum(len(r["truth"]) for r in sample)
            lost = sum(len(r["missing"]) for r in sample)
            table = {}
            for arm in arms:
                cases = [r["arms"][arm] for r in sample]
                totals = {
                    k: sum(c[k] for c in cases)
                    for k in (
                        "hits",
                        "false",
                        "recovered",
                        "matched",
                        "exact",
                        "graph",
                        "changes",
                        "assignments",
                        "fusion",
                    )
                }
                n = len(cases)
                avg = {
                    k: round(sum(c[k] for c in cases) / n, 5)
                    for k in (
                        "visits",
                        "cost",
                        "steps",
                        "mobile",
                        "channels",
                        "hydraulic",
                        "readings",
                        "repeats",
                        "time",
                    )
                }
                table[arm] = dict(
                    **totals,
                    avg=avg,
                    states=dict(Counter(c["status"] for c in cases)),
                    reachable=sum(1 for c in cases if c["hydraulic"]),
                    active=sum(1 for c in cases if c["mobile"]),
                    wrong=sum(1 for c in cases if c["false"]),
                    matchedNonempty=sum(
                        c["matched"] and len(r["truth"]) > 0
                        for c, r in zip(cases, sample, strict=True)
                    ),
                    recall=round(totals["hits"] / truth, 6) if truth else None,
                    recovery=round(totals["recovered"] / lost, 6) if lost else None,
                    byVisit={
                        str(k): sum(
                            i in r["missing"] and step <= k
                            for c, r in zip(cases, sample, strict=True)
                            for i, step in c["fixedAt"]
                        )
                        for k in (1, 3, 6, 12, 24)
                    },
                    linkedMAE={
                        key: round(sum((c[key] or 0) * c["hits"] for c in cases) / totals["hits"], 5)
                        if totals["hits"]
                        else None
                        for key in ("mae", "metres")
                    },
                )
            groups[label] = dict(
                n=len(sample),
                withFault=sum(bool(v["truth"]) for v in sample),
                truth=truth,
                offline=lost,
                arms=table,
            )
        answer[mode] = groups
    return answer


def sources():
    names = [
        "app/model_instrument.py",
        "tools/selection_bench.py",
        "app/challenge_sensor.py",
        "app/blind_engine.py",
        "app/blind_judge.py",
        "app/city_plant.py",
    ]
    return {p: digest((ROOT / p).read_bytes()) for p in names}


def work(path):
    for line in path.read_text(encoding="ascii").splitlines():
        q = json.loads(line)
        row = Replay(q).run()
        print(canonical(row), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--seed", type=int, default=DEVELOPMENT)
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--suite", choices=SUITES, default="network")
    parser.add_argument("--label", default="dev")
    opt = parser.parse_args()
    if opt.worker:
        require(opt.worker.resolve().is_relative_to(FOLDER.resolve()))
        return work(opt.worker)
    require(1 <= opt.workers <= 8 and opt.label.isalnum() and opt.repeat in range(1, 65))
    clock = time.perf_counter()
    code = fingerprint(selection=True)
    fingerprint0 = sources()
    jobs = trials(opt.seed, opt.repeat, opt.quick, opt.suite)
    arms = strategies(opt.suite)
    require(len(jobs) == len({digest(canonical(v)) for v in jobs}))
    np.random.default_rng([opt.seed, 71983]).shuffle(jobs)
    folder = FOLDER / opt.label
    folder.mkdir(exist_ok=True, parents=True)

    def launch(i):
        inp = folder / f"part-{i}.jsonl"
        out = folder / f"result-{i}.jsonl"
        inp.write_text(
            "".join(canonical(item) + "\n" for item in jobs[i :: opt.workers]), encoding="ascii"
        )
        with out.open("wb") as f:
            subprocess.run(
                [
                    sys.executable,
                    "-I",
                    "-B",
                    "-X",
                    "utf8",
                    "-u",
                    str(Path(__file__).resolve()),
                    "--worker",
                    str(inp),
                ],
                cwd=ROOT,
                stdout=f,
                check=True,
            )
        return [json.loads(line) for line in out.read_bytes().splitlines()]

    with concurrent.futures.ThreadPoolExecutor(max_workers=opt.workers) as pool:
        rows = sum(pool.map(launch, range(opt.workers)), [])
    rows.sort(key=lambda r: (r["mode"], r["j"], r["pct"], r["noise"], r["pattern"]))
    require(len(rows) == len(jobs) and all(set(r["arms"]) == set(arms) for r in rows))
    require(fingerprint0 == sources(), "Study dependencies changed during run")
    manifest.cache_clear()
    require(code == fingerprint(selection=True), "Observer changed during run")
    metrics = aggregate(rows)
    raw = b"".join((canonical(r) + "\n").encode("ascii") for r in rows)
    (folder / "trials.jsonl.gz").write_bytes(gzip.compress(raw, mtime=0))
    report = dict(
        cases=len(rows),
        grid=sorted({r["pct"] for r in rows}),
        suite=opt.suite,
        quick=opt.quick,
        seed=opt.seed,
        repeats=opt.repeat,
        arms=arms,
        workers=opt.workers,
        version=3,
        blind="numeric process comparison",
        limit=LIMIT,
        visitsPerSite=3,
        mobile=MOBILE_LIMIT,
        fieldCap=MAX_FIELD,
        stationPrice=COST_STATION,
        visitPrice=VISIT,
        code=code,
        sources=fingerprint0,
        sha256=hashlib.sha256(raw).hexdigest(),
        seconds=round(time.perf_counter() - clock, 3),
        metrics=metrics,
    )
    (folder / "benchmark.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print("Matched cases", len(rows), report["seconds"], "seconds")
    for m in NETWORKS:
        for a, t in metrics[m]["all"]["arms"].items():
            print(
                m,
                a,
                t["hits"],
                metrics[m]["all"]["truth"],
                t["false"],
                t["matched"],
                t["exact"],
                t["avg"]["visits"],
            )


if __name__ == "__main__":
    main()
