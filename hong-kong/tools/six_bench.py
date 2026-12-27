"""Paired numeric study and fixed-price counterfactual controls for TIDE HK v6.

Only the private apparatus sees a synthetic setup. Each observer receives
a public network name and returns a request before it sees that reading.
Offline numeric trials are distinct from fresh OS-isolated custody trials.
"""

import sys
import argparse
import json
import time
import subprocess
import gzip
import concurrent.futures
from collections import Counter
from pathlib import Path
import numpy as np
from common import ROOT
from receipts import canonical, digest, require
from challenge_sensor import random_normal, quant
from protocol import LOCAL_SIGMA
from model_field import FIELD, MAX_FIELD
from six_field import ACTIVE
from six_probe import program, timing, response
from six_instrument import read_six
from six_observer import Investigator
from blind_engine import ask, prediction, reading_count, check_packet, LIMIT
from blind_judge import score
from blind_limits import explain
from chamber import fingerprint, manifest
from city_meter import COST_STATION
from route_value import VISIT
from selection import MOBILE_LIMIT

sys.path.insert(0, str(ROOT / "tools"))
import selection_bench as bench  # noqa: E402

OUT = ROOT / ".work" / "six-study"
RECORD = ROOT / "reports/autonomy"
PAIR = ("v5", "v6")
ABLATION = ("v5", "v6timing", "pulseFrozen", "v6")
ARMS = {
    "regression": PAIR,
    "stress": ("v5", "v6fixed", "v6"),
    "network": ABLATION,
    "capacity": PAIR,
    "layout": PAIR,
    "placed": PAIR,
    "correlated": PAIR,
}
SUITES = tuple(ARMS)
SMALL = {"regression": "stress", "correlated": "stress", "placed": "network"}
BUDGETS = (1, 2, 4, 8, 12, 24)


def sources():
    names = [
        "app/six_instrument.py",
        "app/blind_limits.py",
        "tools/six_bench.py",
        "app/challenge_sensor.py",
        "app/model_instrument.py",
        "app/blind_judge.py",
        "app/blind_engine.py",
        "app/city_plant.py",
        "tools/selection_bench.py",
        "tools/six_protocol.py",
        "tools/verify_selection.py",
        "tools/six_stats.py",
        "tools/six_validate.py",
        "tools/replay_six.py",
        "app/six_repeat.py",
        "app/chamber.py",
        "app/lowbox.py",
        "app/receipts.py",
    ]
    return {f: digest((ROOT / f).read_bytes()) for f in names}


def jobs(suite, seed, repeats, quick=False):
    cases = bench.trials(seed, repeats, quick, SMALL.get(suite, suite))
    if suite == "correlated":
        cases = [r for r in cases if r["noise"] == 200]
    if quick and suite == "stress":
        cases = cases[:12] + cases[-12:]
    return cases


def make(mode, arm):
    if arm == "v5":
        return bench.Autonomous(mode)
    if arm == "v6timing":
        return Investigator(mode, active=False)
    if arm == "v6fixed":
        return Investigator(mode, clock=0, active=False)
    if arm == "pulseFrozen":
        return Investigator(mode, branch="frozen")
    if arm == "v6":
        return Investigator(mode)
    raise ValueError("Unknown comparison")


def correlated(dev, req, index, values):
    # Additional stress study only. Marginal noise is unchanged. The main
    # benchmark always uses the original independent quantised sensor.
    i = req["site"]
    code = program(req)
    t = timing(code)
    cov = 0.65 * np.eye(3) + 0.35 * np.exp(-abs(t[:, None] - t[None, :]) / 3.0)
    z = random_normal(dev.salt, index, 12)[:3]
    a = np.linalg.cholesky(cov) @ z
    y = response(dev.plant.scale[i], dev.plant.imbalance[i], code)
    out = values.copy()
    out[:3] = quant(y + LOCAL_SIGMA * dev.factor * a).tolist()
    return out


class Match(bench.Replay):
    def __init__(self, item, study):
        super().__init__(item)
        self.suite = study
        self.extra = {}
        self.panel = None

    def receive(self, req, n):
        i = req["site"]
        if i == ACTIVE:
            require(not n and 0 < len(req["ask"]) <= MAX_FIELD)
            if self.panel is None:
                self.panel = req
                raw = read_six(self.dev, req, 3)
                self.extra[i] = raw
                self.first[str(i)] = digest(np.asarray(raw, dtype="<i4").tobytes())
            require(req == self.panel, "Pulse panel changed")
            return self.extra[i]
        if i < 0:
            return self.take(req, n)
        code = program(req)
        key = (i, n, code)
        if key not in self.extra:
            index = 10 + i * 3 + n
            raw = read_six(self.dev, req, index)
            if self.suite == "correlated":
                raw = correlated(self.dev, req, index, raw)
            self.extra[key] = raw
        return self.extra[key]

    def fit(self, arm):
        worker = make(self.mode, arm)
        row = worker.report()
        visits, ordinal = Counter(), Counter()
        events = []
        remote = []
        chronology = []
        mobile = []
        clocks = []
        readings = channels = 0
        ranked = []
        shape = []
        profile = "six" if arm != "v5" else True
        while worker.pending:
            req = ask(row)
            i = req["site"]
            require(len(chronology) < LIMIT and visits[i] < 3)
            raw = self.receive(req, ordinal[i])
            ordinal[i] += 1
            check_packet(self.mode, "adaptive", req, raw, selection=profile)
            events.append(dict(request=req, values=raw))
            if not raw:
                row = worker.accept(raw)
                break
            if i < 0:
                nr = (
                    (len(self.dev.plant.pairs) if self.dev.online is None else len(self.dev.online))
                    if i == -1
                    else len(req["ask"])
                )
                channels += nr
                remote.append([i, nr, reading_count(self.mode, i, raw)])
                shape.append(len(raw))
                if i in (FIELD, ACTIVE):
                    require(np.all(self.online[req["ask"]]) and nr <= MAX_FIELD)
            else:
                visits[i] += 1
                clocks.append(program(req))
                if not self.online[i]:
                    mobile.append(i)
            chronology.append(i)
            readings += reading_count(self.mode, i, raw)
            row = worker.accept(raw)
            if i >= 0 and not self.online[i] and i in row["points"]:
                ranked.append((len(mobile), i))
        require(
            len(chronology) == row["steps"]
            and sum(visits.values()) == row["visits"]
            and channels == row["channels"]
        )
        require(
            abs(row["cost"] - round(channels * COST_STATION + sum(visits.values()) * VISIT, 2))
            < 1.0e-6
        )
        require(len(mobile) <= MOBILE_LIMIT and row["selection"].get("extraTime", 0) == 0)
        require(
            row["seconds"]
            == sum(360 if i in (FIELD, ACTIVE) else 10 if i < 0 else 12 for i in chronology)
        )
        pred = prediction(row, len(chronology), readings, {})
        # The decision and the transcript are fixed before the first label comparison.
        why = explain(self.mode, "adaptive", row, events)
        sealed = digest(canonical(dict(decision=pred, limitations=why)))
        true = self.item["world"]
        outcome = score(self.mode, pred, true)
        detected = sorted(x["i"] for x in pred["sites"])
        require(all(visits[i] > 0 for i in detected))
        if self.item["pct"] < 100:
            require(
                not outcome["exact"]
                and row["status"] in ("partial", "uncertain")
                and pred["confidence"] is None
            )
        if not self.item["pct"]:
            require(not detected and not chronology)
        truth = {v[0] for v in true["sites"]}
        found = sorted(set(detected) & truth)
        hidden = [i for i in found if not self.online[i]]
        fixed = [(k, i) for k, i in ranked if i in hidden]
        require(set(hidden) == {i for _, i in fixed})
        ss = row["selection"]
        direct = []
        for i in detected:
            if i in worker.mobile:
                cell = worker.mobile[i]
                require(cell.verdict == "confirmed")
                z = cell.record["z"]
            elif arm != "v5":
                z = round(float(worker.base.contrasts[i][0]), 6)
            else:
                z = None
            direct.append([i, z])
        if arm != "v5":
            require(all(x["p"] >= 0.999 for x in pred["sites"]))
            require(all(z >= 4.75 for _, z in direct))
        return dict(
            status=row["status"],
            exact=outcome["exact"],
            matched=outcome["matched"],
            hits=len(found),
            false=outcome["false"],
            detected=detected,
            mae=outcome["severityMAE"],
            metres=outcome["distanceMAE"],
            visits=sum(visits.values()),
            mobile=len(mobile),
            recovered=len(hidden),
            foundAt=fixed,
            maxVisits=max(visits.values(), default=0),
            steps=len(chronology),
            plan=chronology,
            clocks=clocks,
            channels=channels,
            remote=remote,
            cost=row["cost"],
            seconds=row["seconds"],
            readings=readings,
            confidence=pred["confidence"],
            omitted=pred["omitted"],
            unknown=pred["unknown"],
            reasons=why,
            policy=ss.get("acquisition", "paired"),
            timed=ss.get("timed", 0),
            lock=sealed,
            decision=pred,
            signal=direct,
            shape=shape,
            mobilePlan=mobile,
        )

    def paired(self, arms):
        results = {name: self.fit(name) for name in arms}
        panels = [
            [(FIELD if site == ACTIVE else site, k) for site, k, _ in arm["remote"]]
            for arm in results.values()
        ]
        require(all(t == panels[0] for t in panels), "Different channel budget")
        truth = [q[0] for q in self.item["world"]["sites"]]
        return dict(
            **{k: q for k, q in self.item.items() if k not in ("world", "salt")},
            identity=digest(canonical(self.item)),
            truth=truth,
            levels=[q[1] for q in self.item["world"]["sites"]],
            missing=[i for i in truth if not self.online[i]],
            response=int(self.online.sum()),
            responders=len(self.dev.plant.pairs) if self.dev.online is None else len(self.dev.online),
            survey=self.first,
            arms=results,
        )


def mean(values):
    return round(sum(values) / max(1, len(values)), 6)


def measure(rows, arm):
    obs = [r["arms"][arm] for r in rows]

    def total(key):
        return int(sum(x[key] for x in obs))

    n = len(obs)
    truth = sum(len(r["truth"]) for r in rows)
    silent = sum(len(r["missing"]) for r in rows)
    values = {k: total(k) for k in ("hits", "false", "matched", "exact", "recovered")}
    values.update(
        n=n,
        truth=truth,
        missing=silent,
        visits=mean([x["visits"] for x in obs]),
        mobile=mean([x["mobile"] for x in obs]),
        cost=mean([x["cost"] for x in obs]),
        seconds=mean([x["seconds"] for x in obs]),
        actions=mean([x["steps"] for x in obs]),
        at={str(k): sum(sum(t <= k for t, _ in x["foundAt"]) for x in obs) for k in BUDGETS},
        failed=dict(Counter(v["kind"] for x in obs for v in x["reasons"])),
        states=dict(Counter(x["status"] for x in obs)),
    )
    return values


def summarize(rows):
    arms = list(rows[0]["arms"])
    data = {}
    for mode in bench.NETWORKS:
        group = [r for r in rows if r["mode"] == mode]
        detail = {}
        parts = {"all": group, "silent": [r for r in group if 0 < r["pct"] < 100]}
        parts.update({f"available-{p}": [r for r in group if r["pct"] == p] for p in bench.GRID})
        for a in bench.NOISE:
            full = [r for r in group if r["noise"] == a and r["pct"] == 100]
            parts[f"full-{a}"] = full
            for n in [0, 1, 2, 3, 4]:
                parts[f"full-{a}-{n}"] = [r for r in full if min(4, len(r["truth"])) == n]
            parts[f"full-{a}-weak"] = [r for r in full if min(r["levels"], default=200) <= 4]
        for label, g in parts.items():
            if len(g):
                detail[label] = {name: measure(g, name) for name in arms}
        data[mode] = detail
    return data


def task(path):
    require(path.resolve().is_relative_to(OUT.resolve()))
    for line in path.read_bytes().splitlines():
        job = json.loads(line)
        print(canonical(Match(job["data"], job["suite"]).paired(job["arms"])), flush=True)


def main():
    arg = argparse.ArgumentParser()
    arg.add_argument("--worker", type=Path)
    arg.add_argument("--workers", type=int, default=7)
    arg.add_argument("--study", choices=SUITES, default="network")
    arg.add_argument("--repeat", type=int, default=1)
    arg.add_argument("--seed", type=int, default=52371995)
    arg.add_argument("--mode", choices=bench.NETWORKS)
    arg.add_argument("--label", default="dev")
    arg.add_argument("--quick", action="store_true")
    arg.add_argument("--sealed", action="store_true")
    p = arg.parse_args()
    if p.worker:
        return task(p.worker)
    require(1 <= p.workers <= 9 and p.label.isalnum())
    start = time.perf_counter()
    arms = ARMS[p.study]
    if p.sealed:
        require(not p.mode and not p.quick and p.label == "sealed")
        import six_protocol

        protocol = six_protocol.validate(json.loads((RECORD / "protocol.json").read_bytes()))
        for ext in (".json", ".jsonl.gz"):
            require(not (RECORD / (p.study + ext)).exists(), "Sealed study already exists")
        require(protocol["code"] == fingerprint(selection="six") and sources() == protocol["sources"])
        spec = protocol["tests"][p.study]
        require(list(arms) == spec["arms"])
        p.seed = spec["seed"]
        p.repeat = spec["repeat"]
    code = None if p.mode else fingerprint(selection="six")
    src = sources()
    folder = OUT / (p.label + "-" + p.study)
    folder.mkdir(exist_ok=True, parents=True)
    cases = jobs(p.study, p.seed, p.repeat, p.quick)
    if p.mode:
        cases = [r for r in cases if r["mode"] == p.mode]
    require(len(cases) > 0)
    np.random.default_rng([p.seed, 27965]).shuffle(cases)

    def launch(i):
        out = folder / f"output-{i}.jsonl"
        inp = folder / f"input-{i}.jsonl"
        inp.write_text(
            "".join(
                canonical(dict(data=j, suite=p.study, arms=arms)) + "\n"
                for j in cases[i :: p.workers]
            ),
            encoding="ascii",
        )
        with out.open("wb") as fp:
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
                stdout=fp,
                check=True,
            )
        return [json.loads(row) for row in out.read_bytes().splitlines()]

    with concurrent.futures.ThreadPoolExecutor(max_workers=p.workers) as pool:
        rows = sum(pool.map(launch, range(p.workers)), [])
    rows.sort(key=lambda r: (r["mode"], r["j"], r["pct"], r["noise"], r["pattern"]))
    require(len(rows) == len(cases) == len({r["identity"] for r in rows}))
    manifest.cache_clear()
    require(src == sources() and (code is None or code == fingerprint(selection="six")))
    metrics = summarize(rows)
    raw = b"".join((canonical(row) + "\n").encode("ascii") for row in rows)
    report = dict(
        cases=len(rows),
        seed=p.seed,
        repeat=p.repeat,
        source="synthetic",
        arms=arms,
        code=code,
        sources=src,
        suite=p.study,
        workers=p.workers,
        sha256=digest(raw),
        metrics=metrics,
        seconds=round(time.perf_counter() - start, 3),
    )
    destination = RECORD if p.sealed else folder
    (destination / (p.study + ".jsonl.gz")).write_bytes(gzip.compress(raw, mtime=0))
    (destination / (p.study + ".json")).write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8"
    )
    for m, sub in metrics.items():
        for arm, row in sub.get("all", {}).items():
            print(
                m,
                arm,
                [
                    row[k]
                    for k in [
                        "n",
                        "truth",
                        "missing",
                        "hits",
                        "recovered",
                        "false",
                        "matched",
                        "exact",
                        "mobile",
                        "visits",
                    ]
                ],
            )
    print(len(rows), report["seconds"], "s")


if __name__ == "__main__":
    main()
