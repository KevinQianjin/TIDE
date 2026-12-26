"""Cost-match the four ranking strategies on separate development episodes.

The marginal dispatch threshold is an operating point, not a posterior.
A site's diagnosis always needs a separate measurement. No blind-test row
is used in fitting or in operating-point selection.
"""

import argparse
import json
import sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from priority_examples import STUDY, SPLITS, MODES, sources  # noqa: E402
from expert_policy import ARMS, acquisition, basis, rank  # noqa: E402
from fused_rank import evaluate  # noqa: E402
from receipts import digest, require  # noqa: E402
from selection import MOBILE_LIMIT  # noqa: E402

FIT = 1024
RETENTION = 0.97
LAMBDA = 11.0


def episodes(mode):
    base = STUDY / ("priority-" + mode)
    metadata = json.loads((base / "generated.json").read_bytes())
    require(metadata["dependencies"] == sources(mode))
    rows = []
    for index in range(metadata["workers"]):
        with np.load(base / f"calibration-{index}.npz", allow_pickle=False) as z:
            rows.append((z["features"], z["context"], z["label"], z["groups"]))
    x, c, y, counts = map(np.concatenate, zip(*rows))
    ids, n, totals = counts.T
    require(
        sorted(ids.tolist()) == list(range(SPLITS["calibration"][1]))
        and n.sum() == len(y) == len(x) == len(c)
    )
    group = np.repeat(ids, n)
    order = np.argsort(group, kind="stable")
    return x[order], c[order], y[order], group[order], totals[ids.argsort()]


def fit(x, c, prior, y):
    """Ridge-regularised logistic offset. Fit deviations from the ensemble."""
    u = basis(x, c, prior)
    n = u.shape[1]
    penalty = np.full(n, LAMBDA)
    penalty[0] = 1.5
    penalty[17:] *= 1.5
    beta = np.zeros(n)
    base = prior.astype(float)

    def objective(z):
        t = base + u @ z
        return float(np.sum(np.logaddexp(0, t) - t * y) + 0.5 * (penalty * z) @ z)

    track = [objective(beta)]
    for _ in range(24):
        logit = base + u @ beta
        p = 1.0 / (1.0 + np.exp(np.clip(-logit, -70.0, 70.0)))
        grad = u.T @ (p - y) + penalty * beta
        hess = u.T @ (u * (p * (1 - p))[:, None]) + np.diag(penalty)
        step = np.linalg.solve(hess, grad)
        if np.max(np.abs(step)) < 1.0e-7:
            break
        for alpha in (0.999, 0.5, 0.25, 0.125, 0.0625, 0.03125, 0.015625):
            candidate = beta - alpha * step
            val = objective(candidate)
            if val <= track[-1]:
                beta = candidate
                track.append(val)
                break
        else:
            break
    require(track[-1] < track[0] and np.isfinite(beta).all())
    return beta, track


def ordered(v, g):
    order = np.lexsort((np.arange(len(g)), -v, g))
    offsets = np.cumsum(np.bincount(g)) - np.bincount(g)
    within = np.arange(len(g)) - offsets[g[order]]
    return order[within < MOBILE_LIMIT]


def threshold(ordered_scores, mean):
    n = mean * FIT
    if len(ordered_scores) <= n:
        return -1.0e5
    if ordered_scores[n] == ordered_scores[n - 1]:
        return round(float(ordered_scores[n]) + 0.00001, 5)
    return float(ordered_scores[n - 1])


def plan(score, ids, y):
    """Use the fixed Hybrid reference, before any test worlds are generated.

    Select the smallest mean target keeping 97% of true proposals in the
    reference's top 24 per episode. This is a schedule, not a grade.
    """
    top = ordered(score, ids)
    descending = np.sort(score[top])[::-1]
    ceiling = int(y[top].sum())
    require(ceiling > 0)
    ladder = []
    for k in range(1, MOBILE_LIMIT + 1):
        t = threshold(descending, k)
        chosen = top[score[top] >= t]
        n = int(y[chosen].sum())
        ladder.append(dict(mean=k, proposals=len(chosen), retained=n, goal=ceiling))
    target = next(r["mean"] for r in ladder if r["retained"] >= RETENTION * ceiling)
    return target, ladder


def grade(score, cut, ids, y, n, truth):
    top = ordered(score, ids)
    selected = top[score[top] >= cut]
    visits = np.bincount(ids[selected], minlength=n)
    total = np.bincount(ids, minlength=n)
    rank = (
        np.arange(len(top))
        - (np.cumsum(np.minimum(total, MOBILE_LIMIT)) - np.minimum(total, MOBILE_LIMIT))[ids[top]]
    )
    return dict(
        episodes=n,
        truth=int(np.sum(truth)),
        exposed=int(y.sum()),
        proposals=len(selected),
        mean=float(len(selected) / n),
        retained=int(y[selected].sum()),
        hitRate=float(y[selected].mean()) if len(selected) else None,
        maxVisits=int(visits.max()),
        byRank={str(k): int(y[top[rank < k]].sum()) for k in (1, 3, 6, 12, MOBILE_LIMIT)},
    )


def dependencies(mode):
    return {
        k: digest((ROOT / k).read_bytes())
        for k in (
            "tools/fit_policy.py",
            "tools/priority_examples.py",
            "app/expert_policy.py",
            "app/fused_rank.py",
            f"data/adaptive/{mode}-priority.npz",
            f"data/adaptive/{mode}-selection.npz",
        )
    }


def fit_mode(mode):
    x, c, y, g, total = episodes(mode)
    mask = g < FIT
    base = evaluate(mode, x)
    beta, curve = fit(x[mask], c[mask], base[mask], y[mask].astype(float))
    adjusted = rank(mode, x, c, base, beta)
    target, ladder = plan(acquisition("hybrid", None, None, base[mask], None), g[mask], y[mask])
    metrics = {}
    grades = {}
    cuts = []
    for arm in ARMS:
        score = acquisition(
            arm,
            np.minimum(x[:, 0].astype(float), np.log1p(500.0)),
            x[:, 6].astype(float),
            base,
            adjusted,
        )
        z = score[mask]
        cut = threshold(np.sort(z[ordered(z, g[mask])])[::-1], target)
        cuts.append(cut)
        metrics[arm] = grade(score[mask], cut, g[mask], y[mask], FIT, total[:FIT])
        grades[arm] = grade(
            score[~mask], cut, g[~mask] - FIT, y[~mask], len(total) - FIT, total[FIT:]
        )
        print(mode, arm, "cut", cut, grades[arm], flush=True)
    output = STUDY / "trained"
    params = output / (mode + "-policy.npz")
    np.savez(params, weights=beta, cuts=np.array(cuts))
    report = dict(
        mode=mode,
        split=SPLITS["calibration"],
        fit=FIT,
        mean=target,
        retention=RETENTION,
        frontier=ladder,
        localCap=MOBILE_LIMIT,
        lambdaRidge=LAMBDA,
        deviance=curve,
        coefficients=len(beta),
        weights=digest(params.read_bytes()),
        sources=dependencies(mode),
        thresholds=dict(zip(ARMS, cuts)),
        calibration=metrics,
        validation=grades,
    )
    (output / (mode + "-policy.json")).write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n"
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=MODES)
    fit_mode(ap.parse_args().mode)
