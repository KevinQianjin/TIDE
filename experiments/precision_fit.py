"""Fit a severity prior and a low-contrast screen using synthetic development data.

Run before any independent evaluation. No evaluation files, user scenarios,
or previously recorded results are inputs. A default run verifies the fit.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from harbour.flood.precision import LOSS, SIZE, PairedModel, contrasts, library
from harbour.flood.drawdown import PAIRS, STANDARD, REGULATED, LOCAL_SD, PAIR_SD
from harbour.flood.hydro import N

ROOT = Path(__file__).resolve().parents[1]
TRAIN, REFERENCE = 763821047, 761183593
RATES = (.04, .12, .25, .45, .70, .92)


def generate(rng, n, train):
    # Varied base rates and regimes, including empty networks, neighbours,
    # coexistence of weak and strong restrictions, and non-integral losses.
    if train:
        rate = rng.choice(RATES, (n, 1))
        present = rng.random((n, N)) < rate
        regime = rng.integers(4, size=(n, 1))
        upper = np.where(regime == 0, 15, np.where(regime == 1, 40, 100))
        lower = np.where(regime == 3, 30, 1)
        loss = rng.integers(lower, upper + 1, size=(n, N)).astype(float)
        loss -= .5 * ((loss <= 10) & (rng.random(loss.shape) < .12))
        loss *= present
    else:
        loss = rng.integers(1, 35, (n, N))
        count = np.choose(np.arange(n) % 4, (1, 2, 3, rng.integers(4, 13, n)))
        loss *= rng.random((n, N)).argsort(axis=1) < count[:, None]
    index = np.searchsorted(LOSS, loss)
    assert np.array_equal(LOSS[index], loss)
    standard = library()[STANDARD][np.arange(N), index]
    sums = standard[:, np.asarray(PAIRS)].sum(axis=2)
    return index, np.round(rng.normal(sums, PAIR_SD), 1)


def train():
    rng = np.random.default_rng(TRAIN)
    index, sums = generate(rng, 32768, True)
    counts = np.bincount(index.ravel(), minlength=SIZE)[1:] + .5
    weights = counts / counts.sum()
    levels = LOSS[index]
    z = contrasts(sums)
    # Cost-sensitive screening. Skipping a real weak restriction is much
    # worse than making an unnecessary additional precision sweep.
    weak = np.any((levels > 0) & (levels <= 10), axis=1)
    strong = np.all((levels == 0) | (levels >= 30), axis=1) & (levels.max(1) > 0)
    diffuse = (levels.max(1) <= 40) & (levels.max(1) > 0)
    # A floor of 2.5 sigma caps false weak triggers on six sound meters
    # at 6 * 0.00621 by a one-sided Gaussian union bound.
    def score(peak, floor, faint):
        cheap = (z.max(axis=1) >= peak) & ~np.any((z > floor) & (z < faint), axis=1)
        loss = (4 * cheap[weak].mean() + 2 * cheap[diffuse].mean()
                + 1 - cheap[strong].mean())
        return (float(loss), peak, floor, faint)
    cost, peak, floor, faint = min(score(a, b, c) for a in range(12, 31, 2)
                                  for b in (2.5, 3., 3.5) for c in (5., 7., 9., 11.))
    # In the absence of an extreme trunk signal, cap the development
    # fraction of weak worlds assigned to a multi-meter shortcut at 1%.
    many = np.count_nonzero(z > floor, axis=1) >= 2
    lowest = np.where(z > floor, z, np.inf).min(axis=1)
    joint = next(k for k in range(peak, 101, 2)
                 if np.mean((many & (lowest >= k))[weak]) <= .01)
    return dict(seed=TRAIN, worlds=len(index), prevalence=RATES, loss=LOSS.tolist(),
                conditional=weights.tolist(), screen=dict(peak=peak, floor=floor, joint=joint),
                devCost=cost)


def full_scan(fit):
    """Design reference, not a deployable decision policy. The x3 reference
    intentionally exceeds the 15-visit cap. No outcomes tune the prior.
    """
    rng = np.random.default_rng(REFERENCE)
    index, sums = generate(rng, 1024, False)
    noise = rng.normal(0., LOCAL_SD, (len(index), 3, N, 3))
    prior = np.r_[.82, .18 * np.asarray(fit["conditional"])]
    results = []
    for mode, repeats in ((STANDARD, 1), (STANDARD, 3), (REGULATED, 1)):
        hits = confirmed = 0
        grid = library()[mode]
        for truth, meter, errors in zip(index, sums, noise, strict=True):
            posterior = PairedModel(meter, prior)
            for j in range(repeats):
                for i, k in enumerate(truth):
                    posterior.observe(i, mode, np.round(grid[i, k] + errors[j, i], 1))
            correct = True
            confidence = 1.
            for (a, b), p in zip(PAIRS, posterior.joint, strict=True):
                choices = (p[0, 0], p[1:, 0].sum(), p[0, 1:].sum(), p[1:, 1:].sum())
                pick = int(np.argmax(choices))
                confidence *= choices[pick]
                correct &= pick == int(truth[a] > 0) + 2*int(truth[b] > 0)
            hits += int(correct)
            confirmed += int(correct and confidence >= .95)
        results.append(dict(mode=mode, visits=1 + repeats*N, n=len(index), mapExact=hits,
                            exactAt95=confirmed))
        print(results[-1], flush=True)
    return dict(seed=REFERENCE, synthetic=True, developmentOnly=True, reference=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--reference", action="store_true")
    args = parser.parse_args()
    fit = train()
    print(fit["screen"], fit["devCost"], flush=True)
    def deliver(relative, obj):
        file = ROOT / relative
        body = (json.dumps(obj, indent=2) + "\n").encode()
        if args.write:
            file.write_bytes(body)
        assert file.read_bytes() == body
    deliver("app/harbour/flood/precision.json", fit)
    if args.reference:
        deliver("reports/precision-reference.json", full_scan(fit))
