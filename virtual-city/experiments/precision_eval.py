"""Strict, deterministic localization evaluation. Does not read recorded answers.

Development ablations and held-out evaluation use separate seeds. Only the
simulator receives a scenario. The policy reads the same paid instrument
values as DrainJob. Surface projections are output-only and omitted here.
The separate service.py suite exercises projections, forecasts and dispatch.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
from hashlib import sha256
import io
import json
import math
from pathlib import Path
import time

import numpy as np

from harbour.flood import precision
from harbour.flood.blind import (DrainObserver, FIXED, COST, CREDITS, CAP, LIMIT,
                                 SECONDS, THRESHOLD)
from harbour.flood.dispatch import encode_reading
from harbour.flood.drawdown import PAIRS, REGULATED, STANDARD, District
from harbour.flood.hydro import A, N, START, XZ, Case, Pulse, rain_line, route
from harbour.flood.plant import ObservationPort, Plant

ROOT = Path(__file__).resolve().parents[1]
DEV = 639521041
HOLDOUT = 920360317
SETS = {"light": 2400, "regular": 1024, "clear": 512, "mixed": 512, "onePercent": 256}
BANDS = ((1, 4), (5, 9), (10, 14), (15, 34))
EXTRA = COST // 2
LABELS = {
    "V0": "original",
    "V1": "finer grid, original density per percentage point",
    "V2": "fitted prior",
    "V3": "missed-fault guard and risk-aware ranking, standard only",
    "V4": "regulated setting only",
    "V5": "two settings, no screening",
    "V6": "deployed adaptive screening and two settings",
}


class Diagnosis(DrainObserver):
    def _project(self):
        # Rendering and intervention prediction never feed into a decision.
        pass


class Baseline(Diagnosis):
    def _refinement(self, sums):
        return None


class Joint(Diagnosis):
    def _refinement(self, sums):
        return precision.PairedModel(sums, precision.calibration()[0])


class Standard(Joint):
    def _modes(self):
        return (STANDARD,)


class Prior(Standard):
    def safe_to_stop(self):
        return True

    def _choose_fine(self, choices, controls, preferred):
        return self._choose_standard(choices, controls, preferred, precision.library()[STANDARD])


class Grid(Prior):
    def _refinement(self, sums):
        x = precision.LOSS
        w = np.minimum(1., x[1:] / 20.) ** 2 * np.gradient(x)[1:]
        return precision.PairedModel(sums, np.r_[.82, .18 * w / w.sum()])


class Regulated(Joint):
    def _modes(self):
        return (REGULATED,)


VERSIONS = dict(zip(LABELS, (Baseline, Grid, Prior, Standard, Regulated, Joint, Diagnosis), strict=True))


def scenario(seed, group, i):
    rng = np.random.default_rng((seed, tuple(SETS).index(group), i))
    count = (1, 2, 3, int(rng.integers(4, N+1)))[i % 4]
    if group == "clear":
        count = 0
    if group == "mixed":
        count = max(2, count)
    sites = np.sort(rng.choice(N, count, replace=False)).tolist()
    instrument = int(rng.integers(1, 2**62))
    n = (0, 1, 3, N)[int(rng.integers(4))]
    cells = tuple(sorted((int(k), int(rng.integers(35, 181))) for k in rng.choice(N, n, replace=False)))
    origins = tuple((k, int(XZ[k, 0]) + int(rng.integers(-29, 30)),
                     int(XZ[k, 1]) + int(rng.integers(-27, 28))) for k, _ in cells if rng.random() < .5)
    weather = Pulse(*cells[0][::-1], cells, origins) if cells else Pulse(int(rng.integers(35, 181)))
    if group == "regular":
        losses = rng.integers(35, 101, count)
    elif group == "onePercent":
        losses = np.ones(count, int)
    elif group == "mixed":
        losses = rng.integers(1, 101, count)
        losses[:2] = (rng.integers(1, 10), rng.integers(50, 101))
        rng.shuffle(losses)
    else:
        losses = rng.integers(1, 35, count)
    case = Case.from_points(zip(sites, losses.tolist(), strict=True))
    return weather, case, instrument


def plant(weather, case):
    # Same pipe solver up to the last allowed sample. No street rendering
    # or future water states are needed by the logger.
    boundary = rain_line(weather, START)
    pipes = route((case,), boundary, catchment=A * weather.weights())
    return Plant((case,), pipes, None, boundary)


def trial(args):
    seed, group, i, versions = args
    weather, case, instrument = scenario(seed, group, i)
    world = plant(weather, case)
    rows = []
    for version in versions:
        policy = VERSIONS[version]()
        port = ObservationPort(world, instrument)
        surcharge = paid = 0
        cap_result = None
        while request := policy.choose():
            if request.mode == REGULATED:
                surcharge += EXTRA
                paid += 1
            if policy.spent + request.price + surcharge > CREDITS:
                # A separate scenario where every regulated visit carries
                # a 50% rental premium and total credits remain capped.
                # An interrupted, unresolved policy receives no credit.
                if cap_result is None:
                    cap_result = len(policy.log)
            data = encode_reading(request, port.measure(request))
            if request.district:
                assert len(data) == 57
                packet = [v / 10. for v in data]
                value = District([packet[k:k+12] for k in range(0, 36, 12)],
                                 packet[36:39], [packet[k:k+3] for k in range(39, 57, 3)])
            else:
                assert len(data) == 3
                value = tuple(v / 10. for v in data)
            policy.accept(request, value)
        # Only the scorer opens the answer after the final decision.
        truth = [k for k, _ in case.points]
        guessed = policy.points if policy.resolved else []
        n = len(policy.log)
        hits = len(set(guessed) & set(truth))
        exact = int(policy.resolved and policy.points == truth)
        assert n <= CAP and n * SECONDS == policy.at - START <= LIMIT
        assert policy.spent == FIXED + COST * (n - 1) <= CREDITS
        assert policy.counts.max() <= 3
        if policy.resolved:
            seen = set(np.flatnonzero(policy.counts))
            assert policy.confidence >= THRESHOLD and policy.consistent
            assert set(guessed) <= seen and any(set(pair) <= seen for pair in PAIRS)
            assert len(guessed) == N or seen - set(guessed)
        rows.append(dict(group=group, i=i, model=version, count=len(truth),
                         loss=min((v for _, v in case.points), default=0),
                         truth=" ".join(f"{k}/{v}" for k, v in case.points),
                         estimated=" ".join(map(str, policy.points)), status=policy.status,
                         confidence=round(policy.confidence, 10), exact=exact,
                         abstain=int(not policy.resolved), hits=hits, false=len(guessed) - hits,
                         visits=n, regulated=paid, cost=policy.spent/10,
                         premiumCost=(policy.spent+surcharge)/10,
                         premiumCapVisits=cap_result if cap_result is not None else n,
                         premiumCapExact=int(cap_result is None and exact),
                         path=" ".join(f"{r['site']}{'r' if r.get('mode') == REGULATED else 's'}"
                                       for r in policy.log[1:])))
    return rows


def wilson(x, n):
    z = 1.959963984540054
    p = x/n
    centre = p + z*z/(2*n)
    width = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n))
    return [round((centre + sign*width)/(1+z*z/n), 7) for sign in (-1, 1)]


def metrics(rows):
    n = len(rows)
    def total(k):
        return sum(r[k] for r in rows)
    def mean(k):
        return round(total(k)/n, 7)
    x = total("exact")
    return dict(n=n, exact=x, rate=mean("exact"), wilson95=wilson(x, n),
                wrong=n-x-total("abstain"), abstain=total("abstain"),
                falsePositiveCases=sum(r["false"] > 0 for r in rows),
                siteRecall=round(total("hits") / total("count"), 7) if total("count") else None,
                meanVisits=mean("visits"), maxVisits=max(r["visits"] for r in rows),
                meanCost=mean("cost"), meanRegulated=mean("regulated"),
                premiumMeanCost=mean("premiumCost"), premiumFixedCapRate=mean("premiumCapExact"),
                status=dict(Counter(r["status"] for r in rows)))


def summary(rows):
    result = metrics(rows)
    if rows[0]["group"] == "light":
        result["minimum"] = {f"{a}-{b}": metrics(part) for a, b in BANDS
                             if (part := [r for r in rows if a <= r["loss"] <= b])}
        result["sites"] = {k: metrics(part) for k, (a,b) in
                           zip(("1","2","3","4-12"), ((1,1),(2,2),(3,3),(4,12)), strict=True)
                           if (part := [r for r in rows if a <= r["count"] <= b])}
    return result


def fingerprint():
    return {name: sha256((ROOT / "app/harbour/flood" / name).read_bytes()).hexdigest()
            for name in ("precision.json", "precision.py", "blind.py", "drawdown.py", "plant.py", "dispatch.py")}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=("dev", "blind"))
    cli.add_argument("--workers", type=int, default=6, choices=range(1, 13))
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    dev = args.stage == "dev"
    seed = DEV if dev else HOLDOUT
    versions = tuple(VERSIONS) if dev else ("V6",)
    groups = {"light": 256} if dev else SETS
    out = dict(synthetic=True, seed=seed, files=fingerprint(),
               algorithms={v: LABELS[v] for v in versions},
               limit=dict(visits=CAP, seconds=LIMIT, credits=CREDITS/10, confidence=THRESHOLD,
                          extraRentalPerRegulatedTest=EXTRA/10))
    rows = []
    t = time.perf_counter()
    with ProcessPoolExecutor(args.workers) as pool:
        for group, count in groups.items():
            keys = ((seed, group, i, versions) for i in range(count))
            for i, batch in enumerate(pool.map(trial, keys, chunksize=4)):
                rows.extend(batch)
                if (i+1) % 128 == 0:
                    print(group, i+1, round(time.perf_counter()-t, 1), flush=True)
            out[group] = {}
            for v in versions:
                data = [r for r in rows if r["model"] == v and r["group"] == group]
                assert len(data) == count
                summary_row = out[group][v] = summary(data)
                print(group, v, summary_row["exact"], count, summary_row["abstain"],
                      summary_row["meanVisits"], flush=True)
    assert out["files"] == fingerprint()
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    for ext, text in [("csv", buf.getvalue()), ("json", json.dumps(out, indent=2)+"\n")]:
        path = ROOT / "reports" / f"precision-{args.stage}.{ext}"
        if args.write:
            path.write_bytes(text.encode())
        assert path.read_bytes() == text.encode()


if __name__ == "__main__":
    main()
