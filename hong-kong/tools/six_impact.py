"""Prospective model-internal outcome study, separate from detection scores.

All active inspections use a fresh Windows AppContainer. The judge apparatus
owns the synthetic incident and the missing-station layout. Neither the worker
nor the pre-opening forecast receives a truth object, seed or scenario setting.
No world is selected on the basis of detection, chosen action or outcome.
"""

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import math
import secrets
import sys
import time

import numpy as np
from common import ROOT
import chamber
import lowbox
from challenge_sensor import JudgeDevice
from blind_engine import Broker
from blind_judge import score
from city_plans import machine, rank
from city_plant import District
from outlook_packet import solve
from plans import perform
from receipts import canonical, digest, hexd, require
from six_instrument import read_six
from six_review import Review

sys.path.insert(0, str(ROOT / "tools"))
from selection_bench import make_world, COUNTS, NETWORKS, NOISE
import six_protocol

OUT = six_protocol.OUT
SPEC = OUT / "impact-protocol.json"
REPORT = OUT / "impact.json"
TEMP = ROOT / ".work" / "impact"
COVERAGE = (100, 37)
RULES = dict(
    networks=list(NETWORKS),
    counts=list(COUNTS),
    availability=list(COVERAGE),
    noise=list(NOISE),
    design="Cross count with noise once per network. Repeat each incident at both response rates.",
    policy="Minimum ex ante risk-adjusted score, wait if no strictly positive benefit.",
    target="30 min volume saved vs waiting (m3), and absolute error of that paired change.",
    ranking="Opened city_plans.rank, including residuals, cost and delay. No uncertainty premium after opening.",
    scope="Only offered actions, including wait. No claim of global optimality. Model-internal, not field forecasts.",
    recheck="Fresh isolated inspection for active recommendations only, same layout and noise level, new random draws.",
    grading="Exact only with valid readings, identical sites and a conclusive verdict. Partial remains a failure.",
)
ASSETS = (
    "tools/six_impact.py",
    "app/six_review.py",
    "app/metropolis.py",
    "app/outlook_packet.py",
    "app/city_plans.py",
    "app/plans.py",
    "app/six_plan.py",
    "app/city_water.py",
    "app/city_rain.py",
    "app/evolution.py",
)


def sha(obj):
    return digest(canonical(obj))


def protocol():
    base = (OUT / "protocol.json").read_bytes()
    main = six_protocol.validate(json.loads(base))
    config = dict(
        version=6,
        sources={name: digest((ROOT / name).read_bytes()) for name in ASSETS},
        code=main["code"],
        main=digest(base),
        rules=RULES,
    )
    excluded = six_protocol.excluded() | {t["seed"] for t in main["tests"].values()}
    excluded.update(json.loads((six_protocol.BASE / "protocol.json").read_bytes())["seeds"].values())
    return config, excluded


def prepare():
    require(not SPEC.exists() and not REPORT.exists())
    cfg, exclude = protocol()
    seed = secrets.randbits(32)
    while seed in exclude:
        seed = secrets.randbits(32)
    payload = dict(cfg, seed=seed, created=datetime.now(timezone.utc).isoformat())
    with SPEC.open("x", encoding="utf8", newline="\n") as f:
        f.write(json.dumps(payload, indent=2) + "\n")
    print("Outcome protocol", digest(SPEC.read_bytes()))


def check_protocol():
    spec = json.loads(SPEC.read_bytes())
    cfg, exclude = protocol()
    require({k: v for k, v in spec.items() if k not in ("seed", "created")} == cfg)
    require(type(spec["seed"]) is int and 0 <= spec["seed"] < 2**32 and spec["seed"] not in exclude)
    return spec


def schedule():
    for idx in range(len(COUNTS) * len(NOISE)):
        for mode in NETWORKS:
            for pct in COVERAGE:
                yield mode, idx, pct


def equipment(seed, mode, idx):
    # Judge-only seed. Never supplied to the isolated observer or outlook.
    return digest(f"TIDE/v6/outcomes/{seed}/{mode}/{idx}")


def isolated(p):
    q = p["isolation"]
    require(q["code"] == chamber.fingerprint(selection="six"))
    require(q["files"] == len(chamber.manifest(selection="six")))
    require(q["capabilities"] == 0 and q["jobLimit"] == 1 and q["packageOptOut"] is False)
    require(
        all(
            q[k] is True
            for k in (
                "appContainer",
                "networkDenied",
                "writeDenied",
                "outsideDenied",
                "profileRemoved",
            )
        )
    )
    require(p["selection"]["generation"] == 6 and 0 < p["actions"] <= 204 and p["readings"] > 0)
    require(all(1 <= s["visits"] <= 3 for s in p["sites"]))


def inspect(mode, dev):
    broker = Broker(mode, "adaptive", selection="six")
    observations, decisions = [], []
    try:
        while broker.request is not None:
            request = broker.request
            values = read_six(dev, request, len(observations))
            decisions.append(broker.submit(values))
            observations.append(dict(index=len(observations), request=request, values=values))
        prediction = broker.locked
    finally:
        broker.close()
    require(not lowbox.LIVE and not lowbox.OWNED)
    isolated(prediction)
    return prediction, observations, decisions


def choose(d):
    options = d["alternatives"]
    require(d["criterion"] == "impact-cost-risk-v1" and d["horizon"] == 30 and d["tail"] == 120)
    require(options[0]["id"] == "wait" and len({q["id"] for q in options}) == len(options))
    if len(options) == 1:
        require(d["monitor"])
        return "wait"
    best = min(options[1:], key=lambda q: (q["score"], q["cost"], q["delay"], q["id"]))
    monitor = best["score"] >= options[0]["score"]
    require(monitor == d["monitor"])
    return "wait" if monitor else best["id"]


def forecast(mode, observations, decisions, p):
    # This function has no access to a judge, a plant, an incident or an ID.
    plan, packet = solve(mode, "adaptive", observations, decisions, p["sites"])
    require(packet["summary"] == sha(plan.summary()))
    require(all(len(frames) == 31 for frames in packet["frames"].values()))
    decision = plan.decision
    key = choose(decision)
    require(key == ("wait" if decision["monitor"] else plan.recommended))
    predicted = {c["id"]: c["metrics"] for c in plan.choices}
    actions = {k: {f: v for f, v in a.items() if f != "after"} for k, a in plan.actions.items()}
    sites = {q["i"] for q in p["sites"]}
    require(all(set(a["work"]) <= sites for a in actions.values()))
    return dict(
        prediction=p,
        forecast=packet["summary"],
        receipt=sha(packet),
        decision=decision,
        chosen=key,
        actions=actions,
        projected=predicted,
    )


def opened(mode, actual, actions):
    metrics = {}
    with machine(mode, actual) as engine:
        for key, option in actions.items():
            action = perform(option, actual[0])
            result = engine.run(action)["metrics"]
            metrics[key] = dict(metrics=result, loss=rank(mode, result, action))
    return metrics


def after_plant(before, remain):
    coords = before.coords.copy()
    coords[remain == 0] = before.mid[remain == 0]
    local = before.local.copy()
    if before.mode == "drain":
        local[remain == 0] = before.env[remain == 0]
    return District(
        before.mode, remain, before.env, coords, local if before.mode == "drain" else None
    )


def recheck(dev, remain, coverage, salt, noise):
    review = Review(after_plant(dev.plant, remain), coverage, salt, noise)
    try:
        require(review.meter.factor == dev.factor and review.meter.salt != dev.salt)
        require(np.array_equal(review.meter.online, dev.online))
        while review.broker.request is not None:
            review.step()
        p = review.broker.locked
        isolated(p)
        require(review.report["reviewProof"] == p["isolation"])
        # This is newly sampled noise for a synthetic fixture, never a judge credential.
        return dict(prediction=p, newDraws=True, sameStations=True, syntheticDraw=review.meter.salt)
    finally:
        review.close()
        require(not lowbox.LIVE and not lowbox.OWNED)


def trial(mode, idx, pct, seed):
    start = time.perf_counter()
    noise = NOISE[idx // len(COUNTS)]
    world = make_world(mode, seed, idx)
    salt = equipment(seed, mode, idx)
    dev = JudgeDevice(mode, world, salt, "adaptive", pct, noise)
    p, obs, decisions = inspect(mode, dev)
    lock = forecast(mode, obs, decisions, p)
    del obs, decisions
    # Immutable pre-opening snapshot. All other candidates evaluated AFTER locking.
    frozen = canonical(lock)
    fingerprint = digest(frozen)
    choice = lock["chosen"]
    actual = dev.plant.result()
    measured = opened(mode, actual, lock["actions"])
    review = None
    if choice != "wait":
        remain = np.asarray(perform(lock["actions"][choice], actual[0])["after"])
        review = recheck(dev, remain, pct, salt, noise)
    require(canonical(lock) == frozen)
    row = dict(
        mode=mode,
        index=idx,
        availability=pct,
        noise=noise,
        incident=sha(world),
        lock=lock,
        commitment=fingerprint,
        observed=measured,
        review=review,
    )
    detail = grade(row, seed)
    print(
        mode,
        idx,
        pct,
        noise,
        p["status"],
        choice,
        detail["gain"],
        detail["saved"],
        detail["residual"],
        round(time.perf_counter() - start, 1),
        flush=True,
    )
    return row


def grade(row, seed):
    mode, idx, pct = row["mode"], row["index"], row["availability"]
    require((mode, idx, pct) in set(schedule()) and row["noise"] == NOISE[idx // len(COUNTS)])
    world = make_world(mode, seed, idx)
    require(row["incident"] == sha(world) and len(world["sites"]) == COUNTS[idx % len(COUNTS)])
    lock = row["lock"]
    require(row["commitment"] == sha(lock))
    hexd(lock["forecast"])
    hexd(lock["receipt"])
    p = lock["prediction"]
    isolated(p)
    initial = score(mode, p, world)
    key = choose(lock["decision"])
    require(key == lock["chosen"])
    offered = {q["id"]: q for q in lock["decision"]["alternatives"]}
    actual = row["observed"]
    projected = lock["projected"]
    require(set(actual) == set(offered) == set(projected) == set(lock["actions"]))
    truth = {i: level for i, level, x, y in world["sites"]}
    sites = {q["i"]: q["level"] for q in p["sites"]}
    # Recompute the treatment rule on compact vectors, using the same link IDs
    # for actions. Rank depends only on the sum of residuals, not the array size.
    require(len(sites) == len(p["sites"]))
    indices = sorted(set(truth) | set(sites))

    def leftovers(option, values):
        spec = dict(option, work=[indices.index(i) for i in option["work"]])
        if "heavy" in spec:
            spec["heavy"] = [indices.index(i) for i in spec["heavy"]]
        return perform(spec, [values.get(i, 0) for i in indices])

    residual = {}
    worst = 0
    for k, option in lock["actions"].items():
        proposal = offered[k]
        require(option["id"] == k and set(option["work"]) <= set(sites))
        require(
            set(option.get("heavy", [])) <= set(option["work"])
            and set(option.get("pumps", [])) <= set(option["work"])
        )
        require(
            proposal["work"] == len(option["work"])
            and proposal["cost"] == option["cost"]
            and proposal["delay"] == option["delay"]
        )
        if k == "wait":
            require(option == dict(id="wait", work=[], delay=0, cost=0))
        est = leftovers(option, sites)
        opened_action = leftovers(option, truth)
        residual[k] = {
            i: level for i, level in zip(indices, opened_action["after"], strict=True) if level > 0
        }
        require(abs(proposal["score"] - rank(mode, projected[k], est) - proposal["premium"]) < 1.1e-5)
        require(actual[k]["loss"] == rank(mode, actual[k]["metrics"], opened_action))
        require(
            abs(proposal["marginal"] - projected["wait"]["volume"] + projected[k]["volume"]) < 0.00011
        )
        for metrics in (projected[k], actual[k]["metrics"]):
            err = metrics["error"]
            require(math.isfinite(err) and 0 <= err < 0.001)
            worst = max(worst, err)
    review = row["review"]
    require((review is None) == (key == "wait"))
    remain = residual[key]
    extra = {}
    if review is not None:
        require(review["newDraws"] and review["sameStations"])
        require(hexd(review["syntheticDraw"]) != equipment(seed, mode, idx))
        fresh = review["prediction"]
        isolated(fresh)
        residual_world = dict(
            world, sites=[[i, remain[i], x, y] for i, v, x, y in world["sites"] if i in remain]
        )
        post = score(mode, fresh, residual_world)
        extra.update(
            exactAfter=post["exact"],
            matchedAfter=post["matched"],
            hitsAfter=post["hits"],
            falseAfter=post["false"],
            statusAfter=fresh["status"],
        )

    def change(k):
        return round(actual["wait"]["metrics"]["volume"] - actual[k]["metrics"]["volume"], 4)

    predicted = round(projected["wait"]["volume"] - projected[key]["volume"], 4)
    saved = change(key)
    loss = actual[key]["loss"]
    return dict(
        mode=mode,
        availability=pct,
        index=idx,
        noise=row["noise"],
        status=p["status"],
        exact=initial["exact"],
        truth=initial["truth"],
        hits=initial["hits"],
        false=initial["false"],
        choice=key,
        candidates=len(actual),
        saved=saved,
        expected=predicted,
        absoluteError=round(abs(saved - predicted), 4),
        residual=len(remain),
        gain=round(actual["wait"]["loss"] - loss, 4),
        regret=round(loss - min(x["loss"] for x in actual.values()), 4),
        baselineError=round(
            abs(projected["wait"]["volume"] - actual["wait"]["metrics"]["volume"]), 4
        ),
        maximumImbalance=worst,
        **extra,
    )


def rollup(rows):
    def total(name, selection):
        return sum(r[name] for r in selection)

    def avg(name, selection):
        return round(total(name, selection) / len(selection), 5) if selection else None

    active = [r for r in rows if r["choice"] != "wait"]
    return dict(
        n=len(rows),
        withFaults=sum(bool(r["truth"]) for r in rows),
        truth=total("truth", rows),
        hits=total("hits", rows),
        false=total("false", rows),
        exact=total("exact", rows),
        remaining=total("residual", rows),
        statuses=dict(Counter(r["status"] for r in rows)),
        offered=total("candidates", rows),
        choice=dict(Counter(r["choice"] for r in rows)),
        baselineMAE=avg("baselineError", rows),
        best=sum(r["regret"] == 0 for r in rows),
        regret=avg("regret", rows),
        worstRegret=max(r["regret"] for r in rows),
        higherCostThanWaiting=sum(r["gain"] < 0 for r in rows),
        maximumImbalance=max(r["maximumImbalance"] for r in rows),
        interventions=dict(
            n=len(active),
            better=sum(r["gain"] > 0 for r in active),
            equal=sum(r["gain"] == 0 for r in active),
            gain=avg("gain", active),
            best=sum(r["regret"] == 0 for r in active),
            positiveVolume=sum(r["saved"] > 0 for r in active),
            negativeVolume=sum(r["saved"] < 0 for r in active),
            meanExpected=avg("expected", active),
            meanSaved=avg("saved", active),
            totalSaved=round(total("saved", active), 4),
            effectMAE=avg("absoluteError", active),
            residual=total("residual", active),
            hitsAfter=total("hitsAfter", active),
            falseAfter=total("falseAfter", active),
            exactAfter=total("exactAfter", active),
            matchedAfter=total("matchedAfter", active),
            statusAfter=dict(Counter(r["statusAfter"] for r in active)),
        ),
    )


def aggregate(rows, spec):
    require([(r["mode"], r["index"], r["availability"]) for r in rows] == list(schedule()))
    draws = [r["review"]["syntheticDraw"] for r in rows if r["review"] is not None]
    require(len(draws) == len(set(draws)))
    graded = [grade(row, spec["seed"]) for row in rows]
    return dict(
        protocol=digest(SPEC.read_bytes()),
        inspections=len(graded),
        rechecks=sum(r["review"] is not None for r in rows),
        outcomes={
            mode: {
                str(pct): rollup(
                    [r for r in graded if r["mode"] == mode and r["availability"] == pct]
                )
                for pct in COVERAGE
            }
            for mode in NETWORKS
        },
    )


def verify():
    spec = check_protocol()
    report = json.loads(REPORT.read_bytes())
    body = report["trials"]
    require(report["summary"] == aggregate(body, spec) and report["records"] == sha(body))
    print(
        "Outcome study:",
        len(body),
        "isolated first passes,",
        report["summary"]["rechecks"],
        "independent post-action inspections. Actuators and opened rankings verified.",
        flush=True,
    )
    return report["summary"]


def replay(row, seed):
    """Only for our published synthetic outcomes. Recreate both independent workers."""
    grade(row, seed)
    mode, idx = row["mode"], row["index"]
    pct, noise = row["availability"], row["noise"]
    world = make_world(mode, seed, idx)
    salt = equipment(seed, mode, idx)
    dev = JudgeDevice(mode, world, salt, "adaptive", pct, noise)
    p, obs, decisions = inspect(mode, dev)
    lock = forecast(mode, obs, decisions, p)
    del obs, decisions
    require(sha(lock) == row["commitment"], "Different locked diagnosis or projection")
    actual = dev.plant.result()
    measured = opened(mode, actual, lock["actions"])
    require(sha(measured) == sha(row["observed"]), "Different opened response")
    review = row["review"]
    if review is not None:
        remain = np.asarray(perform(lock["actions"][lock["chosen"]], actual[0])["after"])
        fresh = JudgeDevice.from_plant(
            after_plant(dev.plant, remain), dev.online, review["syntheticDraw"], noise
        )
        confirm, _, _ = inspect(mode, fresh)
        require(sha(confirm) == sha(review["prediction"]), "Different blind reinspection")
    print("Outcome replay", mode, idx, pct, lock["chosen"], "ok", flush=True)


def rerun(every):
    spec = check_protocol()
    verify()
    report = json.loads(REPORT.read_bytes())
    picks = [row for row in report["trials"] if every or row["index"] == 19]
    require(len(picks) == (len(list(schedule())) if every else 4))
    for row in picks:
        replay(row, spec["seed"])


def run():
    require(not REPORT.exists(), "Published outcomes already exist")
    spec = check_protocol()
    work = TEMP / digest(SPEC.read_bytes())[:12]
    work.mkdir(parents=True, exist_ok=True)
    rows = []
    for mode, j, pct in schedule():
        path = work / f"{mode}-{j:02d}-{pct}.json"
        if path.is_file():
            row = json.loads(path.read_bytes())
        else:
            row = trial(mode, j, pct, spec["seed"])
            tmp = path.with_suffix(".partial")
            tmp.write_text(canonical(row), encoding="utf8", newline="\n")
            tmp.replace(path)
        require((row["mode"], row["index"], row["availability"]) == (mode, j, pct))
        grade(row, spec["seed"])
        rows.append(row)
    require(check_protocol() == spec)
    payload = dict(summary=aggregate(rows, spec), records=sha(rows), trials=rows)
    with REPORT.open("x", encoding="utf8", newline="\n") as f:
        f.write(json.dumps(payload, indent=2, allow_nan=False) + "\n")
    print(json.dumps(verify(), indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    commands = ap.add_mutually_exclusive_group(required=True)
    for flag in ("prepare", "smoke", "run", "audit", "replay", "replay-all"):
        commands.add_argument("--" + flag, action="store_true")
    args = ap.parse_args()
    if args.prepare:
        prepare()
    elif args.audit:
        verify()
    else:
        chamber.INSTANCE = "qa-outcomes-v6"
        lowbox.enable_cleanup()
        if args.smoke:
            for mode, idx, pct in (
                ("supply", 3, 100),
                ("drain", 19, 37),
                ("supply", 0, 100),
                ("drain", 11, 100),
            ):
                row = trial(mode, idx, pct, 96032185)
                grade(json.loads(canonical(row)), 96032185)
                if mode == "supply" and idx == 3:
                    replay(json.loads(canonical(row)), 96032185)
        elif args.replay or args.replay_all:
            rerun(args.replay_all)
        else:
            run()
        require(not lowbox.LIVE and not lowbox.OWNED)
