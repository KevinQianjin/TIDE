"""Paired, reproducible evaluation of autonomous drainage on synthetic storms.

All random losses are continuous, independent of the agent's discrete grid.
No test case is used for ranking or as a source of unobserved data. Expensive
no-intervention futures are vectorised, then sliced at the actual decision time.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import time
from collections import Counter

for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"app"))
import numpy as np
from harbour.flood.hydro import (CASES, CLEAR, HORIZON, N, RAIN, TIMES, Case, code,
                                 rain_line, route)
from harbour.flood.terrain import DT, streets
from harbour.flood.inference import Agent, catalog
from harbour.flood.forecast import (EVENT_M3, RETAIN, Forecast, WAIT, event_cube, forward,
                                    joint_error, quantiles)
from harbour.flood.judge import Instruments, Run
from harbour.flood.uncertainty import calibration, interval

SEED = 74812057
COHORTS = {"single": 160, "healthy": 20, "weak": 20}
INTERVENTIONS = 8  # per rain family. All selected rows count, including abstentions.


def investigate(bank, sensors, quality, rng=None):
    agent = Agent(bank, sensors.detect(), quality)
    while (plan := agent.choose(rng)) is not None:
        agent.accept(plan, sensors.measure(plan))
    return agent


def outcomes(p, label):
    predicted = p >= .5
    return [int(np.count_nonzero(mask)) for mask in (
        predicted & label, predicted & ~label, ~predicted & label, ~predicted & ~label)]


def classification(values):
    tp, fp, fn, tn = map(int, np.sum(values, axis=0))
    return dict(tp=tp, fp=fp, fn=fn, tn=tn, n=tp+fp+fn+tn, precision=tp/max(tp+fp,1),
                recall=tp/max(tp+fn,1), f1=2*tp/max(2*tp+fp+fn,1))


def errors(pipes, water, audit):
    for key, error in (("route", pipes.budget_error()), ("surface", (water.residual, water.relative)),
                       ("joint", joint_error(pipes, water))):
        for metric, val in zip(("m3","relative"), error):
            k = key+"_"+metric
            audit[k] = max(audit.get(k,0.), float(val))
    if water.depth.min() < -1e-12 or pipes.volume.min() < -1e-12:
        raise ValueError("Negative water depth")


def run_series(cases, rain, audit):
    # A no-action forecast is independent of when we read the sensor. With
    # common forcing, the suffix of the free evolution equals checkpoint replay.
    pipes = route(cases, rain)
    water = streets(pipes, sample=30)
    errors(pipes, water, audit)
    return pipes.spill, water.series


def supported(agent):
    order = np.argsort(-agent.weights)
    prefix = order[:int(np.searchsorted(agent.weights[order].cumsum(), RETAIN))+1]
    w = agent.weights[prefix]
    return prefix, w / w.sum()


def summarize_case(kind, profile, sample, case, agent, baseline, library, truth, model_steps):
    t = agent.at
    pick, w = supported(agent)
    if t not in model_steps:
        model_steps[t] = event_cube(library[0], t)
    probabilities = np.einsum("rsm,s->rm", model_steps[t][:,pick,:], w)
    actual = event_cube(truth[0][:,sample:sample+1], t)[:,0]
    recent = truth[0][t-59:t+1,sample].sum(axis=0) >= EVENT_M3
    window = slice(t//DT, (t+HORIZON)//DT+1)
    grid = library[1][window][:,pick].max(0)
    peak = float(w @ grid)
    measured = float(truth[1][window,sample].max())
    low, high = quantiles(grid, w)
    def decision(a):
        return code(a.best) if a.resolved else "?"
    def sequence(a):
        return " ".join(row["kind"]+"@"+(code(row["site"]) if row["site"] != CLEAR else "OUT")
                        for row in a.log)
    stats = dict(group=kind, profile=profile, sample=sample, site=code(case.site), loss=case.loss,
                 choice=decision(agent), status=agent.status, confident=agent.confidence,
                 correct=int(decision(agent)==code(case.site)), visits=len(agent.log),
                 credits=agent.spent/10, seconds=agent.at-180, path=sequence(agent),
                 randomChoice=decision(baseline), randomStatus=baseline.status,
                 randomCorrect=int(decision(baseline)==code(case.site)),
                 randomVisits=len(baseline.log), randomCredits=baseline.spent/10, randomPath=sequence(baseline),
                 forecast=peak, observed=measured, peakError=abs(peak-measured),
                 lo=low, hi=high, covered=int(low<=measured<=high), errorSquared=float(np.mean((probabilities-actual)**2)))
    # Extra controls distinguish new spills from simple continuation of an ongoing event.
    for prefix, values in (("", outcomes(probabilities,actual)),
                           ("new_",outcomes(probabilities[:,~recent],actual[:,~recent])),
                           ("persist_",outcomes(np.broadcast_to(recent,actual.shape),actual)),
                           ("intact_",outcomes(model_steps[t][:,0,:],actual))):
        stats.update(zip((prefix+name for name in ("tp","fp","fn","tn")), values))
    for i,(lo, hi) in enumerate(zip(TIMES, TIMES[1:])):
        stats.update(zip((f"m{hi//60}_"+name for name in ("tp","fp","fn","tn")),
                         outcomes(probabilities[i],actual[i])))
    return stats


def verify(agent, bank, private, sample, audit, reference):
    options = Forecast(agent)
    action = options.runs[options.choice].action
    for run in options.runs.values():
        errors(run.pipes, run.surface, audit)
    def replay(option):
        result = forward((private.cases[sample],), np.ones(1), bank.rain, agent.at, private.pipes,
                         private.surface, np.array([sample]), option)
        errors(result.pipes, result.surface, audit)
        return result.metrics()
    result = replay(action)
    wait = replay(WAIT)
    # Independent restart cross-checks for the optimised batch evaluation.
    assert math.isclose(wait["peak"], reference["observed"], abs_tol=1e-9)
    assert math.isclose(options.options["wait"]["peak"], reference["forecast"], abs_tol=1e-9)
    proposed = options.options[action.key]
    return dict(profile=bank.profile, sample=sample, status=agent.status, pick=action.key,
                cost=action.cost, lo=proposed['interval'][0], hi=proposed['interval'][1], predicted=proposed["peak"], actual=result["peak"], untreated=wait["peak"],
                error=abs(proposed["peak"]-result["peak"]), change=wait["peak"]-result["peak"],
                closedBefore=wait["closed"], closedAfter=result["closed"], pumped=result["pumped"])


def batch(profile, counts, checks, audit, cohort_seed=SEED):
    rng = np.random.default_rng([cohort_seed, profile])
    bank = catalog(profile)
    labels = [key for key,count in counts.items() for _ in range(count)]
    cases = tuple(Case(CLEAR,0) if key == "healthy" else
                  Case(int(rng.integers(0,N)), float(rng.uniform(36.,89.))) for key in labels)
    private = Run.build(cases, profile)
    errors(bank.pipes, bank.surface, audit)
    errors(private.pipes, private.surface, audit)
    library = run_series(CASES, rain_line(profile), audit)
    truth = run_series(cases, rain_line(profile), audit)
    records, actions, model_steps = [], [], {}
    for idx, (case, label) in enumerate(zip(cases, labels)):
        seed = [cohort_seed, profile, 99, idx]
        quality = "weak" if label == "weak" else "normal"
        def instruments():
            return Instruments(private, idx, seed, quality)
        agent = investigate(bank, instruments(), quality)
        baseline = investigate(bank, instruments(), quality,
                               np.random.default_rng([cohort_seed, profile, 300, idx]))
        info = summarize_case(label,profile,idx,case,agent,baseline,library,truth,model_steps)
        records.append(info)
        if idx < checks:
            actions.append(verify(agent,bank,private,idx,audit,info))
    return records, actions

def stats(rows):
    col = lambda k: np.array([x[k] for x in rows])
    mean = lambda k: float(col(k).mean())
    rng = np.random.default_rng([SEED, 273])
    resample = rng.integers(0, len(rows), (2000,len(rows)))
    accuracy = col("correct")[resample].mean(1)
    savings = 1-col("credits")[resample].sum(1)/col("randomCredits")[resample].sum(1)
    def interval(x):
        return np.quantile(x,[.025,.975]).tolist()
    def events(prefix):
        return classification([[row[prefix+k] for k in ("tp","fp","fn","tn")] for row in rows])
    return dict(n=len(rows), correct=int(col("correct").sum()), accuracy=mean("correct"),
                accuracy95=interval(accuracy), abstained=int((col("choice")=="?").sum()),
                status=dict(Counter(col("status").tolist())), probes=mean("visits"), cost=mean("credits"),
                seconds=mean("seconds"), randomAccuracy=mean("randomCorrect"),
                randomProbes=mean("randomVisits"), randomCost=mean("randomCredits"),
                saved=1-mean("credits")/mean("randomCredits"), saved95=interval(savings),
                instruments=dict(Counter(v.split("@")[0] for row in rows for v in row["path"].split())),
                events=events(""), newEvents=events("new_"), persistence=events("persist_"),
                healthyForecast=events("intact_"),
                byHorizon=[events(f"m{end//60}_") for end in TIMES[1:]],
                brier=mean("errorSquared"), peakMaeCm=100*mean("peakError"),
                peakP95Cm=100*float(np.quantile(col("peakError"),.95)), discreteCoverage=mean("covered"),
                calibrationCoverage=mean("inside"), bandMeanWidthCm=100*mean("width"))


def write_csv(path, records):
    with path.open("w",encoding="utf8",newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
        out.writeheader()
        out.writerows(records)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--release",action="store_true",help="Update reference evidence explicitly")
    mode.add_argument("--quick",action="store_true",help="Small smoke run under .work")
    args = parser.parse_args()
    start = time.perf_counter()
    out = ROOT / ("reports" if args.release else ".work/flood-quick" if args.quick else ".work/flood-replay")
    out.mkdir(parents=True,exist_ok=True)
    profiles = range(1 if args.quick else len(RAIN))
    counts = dict(single=12,healthy=3,weak=3) if args.quick else COHORTS
    checks = 2 if args.quick else INTERVENTIONS
    results, comparisons, ledger = [], [], {}
    for profile in profiles:
        a,b = batch(profile,counts,checks,ledger)
        results.extend(a)
        comparisons.extend(b)
        catalog.cache_clear()
        print(f"Rain {profile+1}/{len(profiles)} | {len(results)} paired trials | "
              f"{len(comparisons)} executions | {time.perf_counter()-start:.1f}s", flush=True)
    assert SEED != calibration()["seed"]
    for r in results:
        group = "weak" if r["group"]=="weak" else "normal"
        lo,hi = interval(r["lo"],r["hi"],group)
        r.update(lower=lo,upper=hi,width=hi-lo,inside=int(lo<=r["observed"]<=hi))
    for r in comparisons:
        lo,hi = interval(r["lo"],r["hi"],"normal" if r["pick"]=="wait" else "dispatch")
        r.update(lower=lo,upper=hi,inside=int(lo<=r["actual"]<=hi))
    primary = [r for r in results if r["group"]=="single"]
    summary = dict(schema=2, synthetic=True, seed=SEED, calibration=calibration(), profiles=len(profiles), candidates=len(CASES),
                   paired=len(results), intervals=TIMES, threshold=EVENT_M3, mass=ledger,
                   groups={key:stats([r for r in results if r["group"]==key]) for key in counts},
                   byRain=[stats([r for r in primary if r["profile"]==p]) for p in profiles],
                   validation=dict(n=len(comparisons), covered=sum(r["inside"] for r in comparisons),
                                   actions=dict(Counter(r["pick"].split("-")[0]
                                   for r in comparisons)), improved=sum(r["change"]>1e-6 for r in comparisons),
                                   worsened=sum(r["change"] < -1e-6 for r in comparisons),
                                   peakMaeCm=100*float(np.mean([r["error"] for r in comparisons])),
                                   meanChangeCm=100*float(np.mean([r["change"] for r in comparisons]))))
    write_csv(out/"flood-trials.csv", results)
    write_csv(out/"flood-execution.csv", comparisons)
    (out/"flood.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n","utf8",newline="\n")
    s = summary["groups"]["single"]
    print(f"n={s['n']} accuracy={s['accuracy']:.2%} visits={s['probes']:.3f} saved={s['saved']:.2%} "
          f"F1={s['events']['f1']:.5f} peak MAE={s['peakMaeCm']:.3f} cm")
    for name in ("flood.json","flood-trials.csv","flood-execution.csv"):
        digest = hashlib.sha256((out/name).read_bytes()).hexdigest()
        print(name,digest)
        if not args.release and not args.quick and (ROOT/"reports"/name).read_bytes() != (out/name).read_bytes():
            raise SystemExit(f"Reference differs: {name}")


if __name__=="__main__":
    main()
