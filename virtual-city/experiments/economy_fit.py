"""Fit a cost frontier on independent calibration episodes.

Continuing a case has an estimated cost in inspections. The competing option
is an unresolved result, never a correct answer. Kept separate from the
unconstrained service policy because the loss in coverage can be substantial.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import itertools
import json
from pathlib import Path
import sys
import time
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))

from precision_eval import ROOT, plant, scenario, ObservationPort
from harbour.flood.economy import Acquisition, limited_features
from harbour.flood.metered import PulsedPlant
from portfolio_cuda import cpu, cuda

TRAIN = 54389317
STUDY = {"light": 32768, "regular": 2048, "mixed": 1024, "clear": 512}


class Quick(Acquisition):
    def _project(self):
        pass


def sample(key):
    group, i = key
    weather, case, meter = scenario(TRAIN, group, i)
    sim = plant(weather, case)
    controller = PulsedPlant(sim.cases, sim.pipes, None, sim.boundary)
    port = ObservationPort(controller, meter)
    policy = Quick()
    features = (0., 0., 0., 0.)
    while request := policy.choose():
        policy.accept(request, port.measure(request))
        if len(policy.log) == 3 and policy.available():
            features = limited_features(policy)
    truth = [j for j, v in case.points]
    return (*features, int(policy.resolved and policy.points == truth), len(policy.log),
            len(truth), min((v for j,v in case.points),default=0))


def train(raw, backend):
    # Grid of expected net value thresholds. Never use scenario labels in a
    # live continuation decision. Labels are used here only for scoring.
    weights = np.array(list(itertools.product(
        np.arange(3., 9., .0625), (0., 1., 2., 3., 4., 5., 6., 8., 10.),
        (2., 4., 6., 8.), (0., 1., 2., 3., 4., 5., 6., 7.)
    )), np.float32)
    inputs = np.ascontiguousarray(raw[:, :4], dtype=np.float32)
    if backend == "cuda":
        choices, name = cuda(inputs, weights)
        # Verify the actual GPU policy grid, not just a random kernel example.
        for start in range(0,len(weights),256):
            assert np.array_equal(choices[start:start+256], cpu(inputs, weights[start:start+256]))
        print(name, choices.size, "scores agree with CPU", flush=True)
    else:
        choices = np.concatenate([cpu(inputs,w) for w in np.array_split(weights,128)])
    light = STUDY["light"]
    labels = np.repeat(np.arange(len(STUDY)), tuple(STUDY.values()))
    success, visits, k, loss = raw[:,4:].T
    mask = labels == 0
    columns = [mask, labels==1, labels==2, labels==3, mask & (k>=4)]
    columns.extend(mask & (k==j) for j in range(4,13))
    columns.extend(mask & (loss>=lo) & (loss<=hi) for lo,hi in ((1,4),(5,9),(10,14),(15,34)))
    cols = np.stack(columns,axis=1)
    outcomes = cols*success[:,None]/cols.sum(0)
    targets = np.column_stack((outcomes, mask*(visits-3)/light))
    summary = np.concatenate([batch.astype(float) @ targets for batch in np.array_split(choices,128)])
    summary[:,-1] += 3.
    assert np.min(summary[:,-1])>=3.
    def best(budget):
        # Penalise loss on any incidence stratum in addition to the
        # population loss. No band can be removed from the denominator.
        floors = np.array([.85, .95, .97, .99])
        margin = (summary[:,14:18] - floors) / np.sqrt(floors*(1.-floors))
        ok = ((summary[:,0] >= .91) & (margin.min(1) >= 0) & (summary[:,1] >= .99) &
              (summary[:,2] >= .90) & (summary[:,3] >= .99) &
              (summary[:,-1] <= budget))
        if not np.any(ok):
            return None
        score = (summary[:,0] + .018*summary[:,5:14].min(1) +
                 .32*margin.min(1) + .015*summary[:,4] - .002*summary[:,-1])
        idx = int(np.argmax(np.where(ok,score,-np.inf)))
        row = summary[idx]
        return dict(coefficients=weights[idx].tolist(), light=float(row[0]), mean=float(row[-1]),
                    regular=float(row[1]), mixed=float(row[2]), dense=float(row[4]),
                    denseByCount=row[5:14].tolist(), minimumBands=row[14:18].tolist())
    options = {f"{limit:.2f}": best(limit) for limit in (4.8,4.9,4.92,4.93,4.94,4.95,4.96,4.97,4.98,5.,5.1,5.25,5.4,5.6)}
    return dict(seed=TRAIN, trainingWorlds=STUDY, candidates=len(weights),
                controlMean=float(visits[:light].mean()), frontier=options)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--workers", type=int, choices=range(1,13), default=6)
    cli.add_argument("--backend", choices=("cpu","cuda"), default="cpu")
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--reuse", action="store_true", help="Reuse development trajectories only")
    args = cli.parse_args()
    cache = ROOT / ".work/economy/limited-training.npy"
    if args.reuse:
        data = np.load(cache,allow_pickle=False)
    else:
        t = time.perf_counter()
        data=[]
        with ProcessPoolExecutor(args.workers) as pool:
            for g,n in STUDY.items():
                for r in pool.map(sample, ((g,i) for i in range(n)), chunksize=16):
                    data.append(r)
                    if len(data) % 1024 == 0:
                        print(g,len(data),round(time.perf_counter()-t,1),flush=True)
        data = np.asarray(data)
        cache.parent.mkdir(parents=True,exist_ok=True)
        np.save(cache,data,allow_pickle=False)
    out = train(data, args.backend)
    print(out["frontier"]["4.96"],flush=True)
    destination = ROOT/"reports/economy-fit.json"
    content=(json.dumps(out,indent=2)+"\n").encode()
    if args.write:
        destination.write_bytes(content)
    assert destination.read_bytes()==content


if __name__=="__main__":
    main()
