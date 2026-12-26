"""Frozen-policy sensitivity analysis, including two hypothetical rental prices.

Neither the training routine nor the policy imports this file. The perturbations
only affect the evaluation rig. They are additions to the original noise.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np

from harbour.flood import drawdown
from harbour.flood.blind import CREDITS
from harbour.flood.drawdown import LOCAL_SD, REGULATED, STANDARD
from harbour.flood.hydro import N, route
from harbour.flood.plant import ObservationPort, Plant

sys.path.insert(0, str(Path(__file__).resolve().parent))
from precision_eval import Diagnosis, HOLDOUT, ROOT, SETS, fingerprint, plant, scenario, trial, wilson

STRESS = 360145821
MODES = {"nominal": (0., 0.), "commonOffset": (0., .5), "feed0.1%": (.001, 0.),
         "feed0.25%": (.0025, 0.), "combined": (.001, .5)}


class Rig(Plant):
    """Feed uncertainty is fixed for the duration of a case. The policy
    keeps its original nominal templates for all alternatives.
    """
    def pressure_test(self, site, mode=STANDARD):
        def varied(*args, **kwargs):
            kwargs["catchment"] = kwargs["catchment"] * self.feed
            return route(*args, **kwargs)
        if mode != REGULATED:
            return super().pressure_test(site, mode)
        with patch.object(drawdown, "route", varied):
            return super().pressure_test(site, mode)


def stress(i):
    weather, case, seed = scenario(STRESS, "light", i)
    original = plant(weather, case)
    rig = Rig(original.cases, original.pipes, None, original.boundary)
    rng = np.random.default_rng((STRESS, i, 64))
    feed = rng.normal(size=N)
    bias = rng.normal(size=N)
    results = {}
    for mode, (sd, offset) in MODES.items():
        rig.feed = 1. + sd * feed
        agent = Diagnosis()
        port = ObservationPort(rig, seed)
        while request := agent.choose():
            y = port.measure(request)
            if not request.district:
                site = request.site
                # A persistent head error is shared across timestamps and
                # revisits. All original independent noise remains in place.
                y = tuple(np.round(y + offset*bias[site]*LOCAL_SD[site], 1))
            agent.accept(request, y)
        ok = agent.resolved and agent.points == [k for k, _ in case.points]
        results[mode] = int(ok), int(not agent.resolved), agent.status
    return results


def summarize(rows):
    n = len(rows)
    x = sum(r[0] for r in rows)
    return dict(n=n, exact=x, rate=round(x/n, 7), wilson95=wilson(x, n),
                abstain=sum(r[1] for r in rows), conflicts=sum(r[2] == "conflict" for r in rows))


def paired(i):
    base, current = trial((HOLDOUT, "light", i, ("V0", "V6")))
    return base["exact"], current["exact"], current["path"], base["abstain"], base["visits"]


def prices(rows):
    # Retrospective repricing. A cap that interrupts the deployed sequence
    # counts as failure. No claim about an optimal policy at the new price.
    out = []
    for price in (0, 34, 50, 170):
        costs = [round(100*float(r["cost"])) + price*int(r["regulated"]) for r in rows]
        exact = sum(int(r["exact"]) for r in rows)
        capped = sum(int(r["exact"]) for r, c in zip(rows, costs, strict=True) if c <= 10*CREDITS)
        n = len(rows)
        out.append(dict(addPerRegulated=price/100, n=n, fixedCredits=CREDITS/10,
                        fixedExact=capped, fixedRate=round(capped/n, 7), fixedWilson95=wilson(capped,n),
                        capInterruptions=sum(c > 10*CREDITS for c in costs),
                        expandedExact=exact, expandedRate=round(exact/n, 7),
                        expandedMeanCost=round(sum(costs)/(n*100), 7),
                        expandedMaxCost=max(costs)/100))
    return out


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--workers", type=int, default=4, choices=range(1, 13))
    args = cli.parse_args()
    reports = ROOT / "reports"
    frozen = json.loads((reports / "precision-blind.json").read_bytes())
    assert frozen["seed"] == HOLDOUT and frozen["files"] == fingerprint()
    with (reports / "precision-blind.csv").open(encoding="utf8", newline="") as source:
        rows = [r for r in csv.DictReader(source) if r["group"] == "light"]
    assert len(rows) == SETS["light"]
    with ProcessPoolExecutor(args.workers) as pool:
        results = list(pool.map(stress, range(512), chunksize=4))
        sensitivity = {mode: summarize([r[mode] for r in results]) for mode in MODES}
        print(sensitivity, flush=True)
        comparisons = list(pool.map(paired, range(len(rows)), chunksize=8))
    for row, result in zip(rows, comparisons, strict=True):
        assert result[1] == int(row["exact"]) and result[2] == row["path"]
    n = len(rows)
    pairedCounts = dict(n=n, seed=HOLDOUT, original=sum(r[0] for r in comparisons),
                        current=sum(r[1] for r in comparisons),
                        originalAbstain=sum(r[3] for r in comparisons),
                        originalMeanVisits=round(sum(r[4] for r in comparisons)/n, 7),
                        rescued=sum(r[1] > r[0] for r in comparisons),
                        lost=sum(r[1] < r[0] for r in comparisons))
    print(pairedCounts, flush=True)
    report = dict(synthetic=True, files=fingerprint(), paired=pairedCounts,
                  pricing=prices(rows), repricing="Same visit sequence, truncated at cap. No optimization at new price.",
                  seed=STRESS, stress=sensitivity,
                  perturbations="Gaussian instrument offsets persist across all three levels and revisits. "
                                "Feed multiplier SD is a fraction of the nominal flow. "
                                "Common offset SD is a fraction of local meter SD. Original noise is retained.",
                  parametersFeedSDAndOffsetSD=MODES)
    assert report["files"] == frozen["files"]
    file = reports / "precision-stress.json"
    text = (json.dumps(report, indent=2)+"\n").encode()
    if args.write:
        file.write_bytes(text)
    assert file.read_bytes() == text


if __name__ == "__main__":
    main()
