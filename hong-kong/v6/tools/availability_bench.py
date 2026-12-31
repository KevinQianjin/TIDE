"""Predefined repeated worlds at different station availability levels.
Every trial launches the real read-only observer, independently of the UI.
This checks the measurement boundary, not pairing or transport signatures.
"""

import argparse
from collections import Counter
import json
import numpy as np
from common import ROOT, WORK
from city_map import catalogue, arrays
from receipts import canonical, digest, require
import chamber
import lowbox
from blind_engine import Broker
from blind_judge import score
from challenge_sensor import JudgeDevice, stations

GRID = (0, 1, 5, 10, 20, 37, 50, 75, 90, 99, 100)
NETWORKS = ("supply", "drain")
CASES = 48
MASTER = 5396377263
N = (0, 1, 2, 3, 4, 6, 9, 12)


def scenario(mode, j):
    links = catalogue(mode)["links"]
    rng = np.random.default_rng([MASTER, NETWORKS.index(mode), j])
    count = N[j % len(N)]
    positions = rng.choice(len(links), count, replace=False)
    levels = rng.integers(1, 101, count)
    if count:
        levels[0] = (j // 8) % 4 + 1
    rows = [
        [int(i), int(p), round(links[i]["x"] * 1e7), round(links[i]["y"] * 1e7)]
        for i, p in zip(positions, levels)
    ]
    weather = int(rng.integers(0, 221)) if mode == "drain" else int(rng.choice([88, 100, 112]))
    world = dict(sites=rows, weather=weather, cells=[])
    return world, digest(f"TIDE4/station-validation/{MASTER}/{mode}/{j}")


def one(mode, j, percent):
    world, salt = scenario(mode, j)
    device = JudgeDevice(mode, world, salt, "adaptive", percent)
    observer = Broker(mode, "adaptive")
    keys = []
    try:
        require(observer.request == dict(site=-1, ask=[]))
        while observer.request:
            q = observer.request
            samples = device.read(q, len(keys))
            d = observer.submit(samples)
            keys.append([d["site"], d["inputs"], d["reason"]])
        prediction = observer.locked
        proof = prediction["isolation"]
        require(
            all(
                proof[key]
                for key in (
                    "appContainer",
                    "outsideDenied",
                    "networkDenied",
                    "writeDenied",
                    "profileRemoved",
                )
            )
        )
        require(
            proof["capabilities"] == 0 and proof["code"] == chamber.fingerprint() and not lowbox.LIVE
        )
        grade = score(mode, prediction, world)
        return dict(
            mode=mode,
            j=j,
            pct=percent,
            sealed=digest(canonical(world)),
            code=proof["code"],
            profileRemoved=True,
            status=grade["status"],
            points=[q["i"] for q in prediction["sites"]],
            exact=grade["exact"],
            hits=grade["hits"],
            false=grade["false"],
            truth=grade["truth"],
            steps=keys,
            visits=prediction["visits"],
            meters=prediction["meters"],
            online=prediction["available"],
            channels=observer.report["channels"],
            unknown=prediction["unknown"],
            readings=prediction["readings"],
            confidence=prediction["confidence"],
            cost=prediction["cost"],
        )
    finally:
        observer.close()


def path(mode):
    key = digest((ROOT / "app/challenge_sensor.py").read_bytes() + chamber.fingerprint().encode())[:12]
    return WORK / ("online-" + mode + "-" + key + ".jsonl")


def batch(mode):
    chamber.INSTANCE = "availability-" + mode
    lowbox.enable_cleanup()
    out = path(mode)
    existing = [json.loads(x) for x in out.read_bytes().splitlines()] if out.exists() else []
    with out.open("ab") as f:
        for j in range(CASES):
            for i, percent in enumerate(GRID):
                k = j * len(GRID) + i
                if k < len(existing):
                    r = existing[k]
                    require(
                        (r["j"], r["pct"], r["mode"], r["code"])
                        == (j, percent, mode, chamber.fingerprint())
                    )
                    continue
                record = one(mode, j, percent)
                f.write((canonical(record) + "\n").encode("ascii"))
                f.flush()
            print(
                mode,
                (j + 1) * len(GRID),
                "/",
                CASES * len(GRID),
                "no active profiles",
                not lowbox.LIVE,
                flush=True,
            )


def aggregate(rows):
    table = {}
    code = chamber.fingerprint()
    require(len(rows) == len(GRID) * len(NETWORKS) * CASES)
    records = {(r["mode"], r["j"], r["pct"]): r for r in rows}
    require(len(records) == len(rows))
    for mode in NETWORKS:
        pair = arrays(mode + "_survey")["pairs"]
        n = len(arrays(mode)["a"])
        index = np.empty(n, int)
        for side in pair.T:
            valid = side >= 0
            index[side[valid]] = np.flatnonzero(valid)
        sums = {pct: Counter() for pct in GRID}
        for j in range(CASES):
            world, salt = scenario(mode, j)
            truth = {r[0] for r in world["sites"]}
            previous = set()
            for pct in GRID:
                r = records[(mode, j, pct)]
                require(
                    r["sealed"] == digest(canonical(world)) and r["code"] == code and r["profileRemoved"]
                )
                ids = stations(salt, len(pair), pct)
                if ids is None:
                    ids = np.arange(len(pair))
                present = np.zeros(len(pair), bool)
                present[ids] = True
                measurable = {i for i in truth if present[index[i]]}
                require(previous <= measurable)
                previous = measurable
                found = set(r["points"])
                visits = Counter(i for i, k, v in r["steps"] if i >= 0)
                require(found <= set(visits) and all(present[index[i]] for i in visits))
                require(r["visits"] == sum(visits.values()) and max(visits.values(), default=0) <= 3)
                require(len(r["steps"]) <= 204 and r["truth"] == len(truth))
                require(r["readings"] == sum(k for _, k, _ in r["steps"]))
                require(
                    r["steps"][0][:2]
                    == [-1, (9 * len(ids) if mode == "drain" else 3 * len(ids) + 3) if pct else 0]
                )
                require(r["meters"] == len(pair) and r["online"] == len(ids))
                require(r["unknown"] == n - int((pair[ids] >= 0).sum()))
                require(
                    r["channels"] == len(ids) + sum(k // 3 for i, k, _ in r["steps"] if i in (-2, -3))
                )
                require(r["cost"] == round(3.6 * r["channels"] + 4.6 * r["visits"], 2))
                require(r["hits"] == len(truth & found) and r["false"] == len(found - truth))
                require(
                    r["exact"] == (truth == found and r["status"] == ("located" if truth else "clear"))
                )
                if pct < 100:
                    require(
                        r["confidence"] is None
                        and r["status"] in ("partial", "uncertain")
                        and not r["exact"]
                    )
                if pct == 0:
                    require(not r["readings"] and not r["visits"] and not found)
                sums[pct].update(
                    dict(
                        truth=len(truth),
                        detected=r["hits"],
                        eligible=len(measurable),
                        extra=r["false"],
                        exact=int(r["exact"]),
                        sameSet=int(truth == found),
                        uncertain=int(r["status"] == "uncertain"),
                        visits=r["visits"],
                        channels=r["channels"],
                        observations=r["readings"],
                    )
                )
        table[mode] = {
            str(p): dict(
                **q,
                cases=CASES,
                recall=round(q["detected"] / q["truth"], 6),
                recallOnline=round(q["detected"] / q["eligible"], 6) if q["eligible"] else None,
                meanVisits=round(q["visits"] / CASES, 4),
                meanStations=round(q["channels"] / CASES, 4),
            )
            for p, q in sums.items()
        }
    return table


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("task", choices=(*NETWORKS, "aggregate"))
    args = parser.parse_args()
    if args.task in NETWORKS:
        batch(args.task)
        return
    rows = [json.loads(line) for m in NETWORKS for line in path(m).read_bytes().splitlines()]
    table = aggregate(rows)
    report = dict(
        master=MASTER,
        shape=GRID,
        worldsPerNetwork=CASES,
        tests=len(rows),
        code=chamber.fingerprint(),
        instrument=digest((ROOT / "app/challenge_sensor.py").read_bytes()),
        metrics=table,
        rows=rows,
    )
    (ROOT / "reports/adaptive/availability.json").write_text(canonical(report) + "\n", encoding="ascii")
    for mode, m in table.items():
        for p, q in m.items():
            print(mode, p, q["detected"], q["eligible"], q["truth"], q["extra"], q["meanVisits"])


if __name__ == "__main__":
    main()
