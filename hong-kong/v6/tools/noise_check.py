"""Small paired difficulty check. Same scripts, causal packets and grades.
No AppContainer here. Explicitly separate this diagnostic from the OS replays.
"""

import json
from collections import Counter
from common import ROOT
from receipts import digest, canonical, require
from blind_judge import check_routes, score
from blind_engine import prediction
from blind_limits import explain
from station_feed import Standard
from city_map import catalogue, east, lateral, degrees
from challenge_sensor import JudgeDevice
import numpy as np

SIZES = (0, 1, 2, 3, 4, 6, 9, 12)
MODES = ("supply", "drain")
LEVELS = (100, 150, 200)
N = 24
SEED = 530674868


def make(mode, j):
    rng = np.random.default_rng([SEED, MODES.index(mode), j])
    links = catalogue(mode)["links"]
    candidates = rng.choice(len(links), 64, replace=False)
    sites = []
    for i in candidates:
        if len(sites) == SIZES[j % 8]:
            break
        link = links[i]
        if link["k"] in ("tie", "reservoir"):
            continue
        _, _, pt = lateral(mode, int(i), east([link["x"], link["y"]]))
        x, y = degrees(pt)
        strength = int(rng.integers(1, 101)) if sites else (1, 3, 12)[j // 8]
        sites.append([int(i), strength, round(x * 1e7), round(y * 1e7)])
    require(len(sites) == SIZES[j % 8])
    w = dict(sites=sites, cells=[], weather=int(rng.integers(0, 221)) if mode == "drain" else 100)
    check_routes(mode, w)
    return w, digest(f"NoiseTrial/{SEED}/{mode}/{j}")


def one(mode, j, n):
    w, salt = make(mode, j)
    meter = JudgeDevice(mode, w, salt, "adaptive", 100, n)
    policy = Standard(mode)
    row = policy.report()
    observations = []
    for step in range(204):
        if not row["pending"]:
            break
        req = dict(site=row["pending"]["site"], ask=row.get("ask", []))
        raw = meter.read(req, step)
        row = policy.accept(raw)
        observations.append(dict(request=req, values=raw))
    require(row["pending"] is None)
    p = prediction(row, len(observations), sum(len(v["values"]) for v in observations), {})
    outcome = score(mode, p, w)
    reasons = explain(mode, "adaptive", row, observations)
    return dict(
        mode=mode,
        trial=j,
        noisePct=n,
        world=digest(canonical(w)),
        estimated=round(100 * policy.factor),
        truth=sorted(v[0] for v in w["sites"]),
        found=sorted(v["i"] for v in p["sites"]),
        status=row["status"],
        visits=row["visits"],
        steps=len(observations),
        channels=row["channels"],
        matched=outcome["matched"],
        exact=outcome["exact"],
        reasons=[q["kind"] for q in reasons],
    )


def summarize(rows):
    require(len(rows) == N * len(LEVELS) * len(MODES))
    metrics = {}
    for mode in MODES:
        metrics[mode] = {}
        for n in LEVELS:
            group = [r for r in rows if r["mode"] == mode and r["noisePct"] == n]
            require(len(group) == N and {r["trial"] for r in group} == set(range(N)))
            for r in group:
                w, _ = make(mode, r["trial"])
                require(
                    digest(canonical(w)) == r["world"] and sorted(v[0] for v in w["sites"]) == r["truth"]
                )
                require(r["matched"] == (r["truth"] == r["found"]))
                require(
                    r["exact"]
                    == (r["matched"] and r["status"] == ("located" if r["truth"] else "clear"))
                )
                require(r["visits"] + 2 <= r["steps"] <= 204 and len(set(r["found"])) == len(r["found"]))
                require(bool(r["reasons"]) == (r["status"] == "uncertain"))
            metrics[mode][str(n)] = dict(
                cases=N,
                matched=sum(r["matched"] for r in group),
                exact=sum(r["exact"] for r in group),
                visits=round(sum(r["visits"] for r in group) / N, 3),
                calibrated=sum(r["estimated"] == n for r in group),
                reasons=dict(Counter(s for r in group for s in r["reasons"])),
            )
    return metrics


def sources():
    return {
        f: digest((ROOT / f).read_bytes())
        for f in (
            "app/station_feed.py",
            "app/challenge_sensor.py",
            "app/blind_limits.py",
            "tools/noise_check.py",
        )
    }


if __name__ == "__main__":
    rows = []
    for mode in MODES:
        for j in range(N):
            for n in LEVELS:
                rows.append(one(mode, j, n))
            print(mode, j + 1, "/", N, flush=True)
    table = summarize(rows)
    data = dict(
        scope="In-process paired synthetic check, all stations available",
        seed=SEED,
        rows=rows,
        metrics=table,
        sources=sources(),
    )
    (ROOT / "reports/adaptive/noise.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf8")
    print(table)
