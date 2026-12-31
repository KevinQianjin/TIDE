"""Portfolio planning conditional on *measured* sites only.

The city forecast is 30 minutes. The independent two-hour local ensemble
is an additional tail-risk term, not another whole-city run. Coefficients
are transparent comparison weights, never a real repair quotation.
"""

import math
import numpy as np


def is_six(report):
    return (report.get("selection") or {}).get("generation") in (6, 7)


def priority(mode, report, level, baseline):
    sites = sorted(report["points"])
    if not sites:
        return []
    a = baseline["arrays"]
    if mode == "drain":
        risk = {
            i: float(a[:, 3, i].max() * 100 + np.sum(np.maximum(0, a[:, 2, i])) + 0.01 * level[i])
            for i in sites
        }
    else:
        risk = {
            i: float(
                np.mean(a[:, 2, i]) * (1.0 + max(0.0, 18.0 - float(a[:, 0, i].min())) / 18.0)
                + 0.001 * level[i]
            )
            for i in sites
        }
    return sorted(sites, key=lambda i: (-risk[i], i))


def portfolio(mode, report, level, baseline):
    if report["status"] not in ("located", "partial") or len(report["points"]) < 2:
        return []
    order = priority(mode, report, level, baseline)
    # A limited first crew treats the highest-impact sites. Unworked sites
    # remain in the actual and hypothetical networks and in the loss score.
    work = order[: min(3, math.ceil(len(order) / 2))]
    delay = round((8 if mode == "drain" else 10) + min(8, (len(work) - 1) * 1.5))
    options = [
        dict(id="priority", work=work, delay=delay, cost=len(work) * (6 if mode == "drain" else 7))
    ]
    if mode == "drain":
        high = {q["i"]: q.get("hi") or q["mu"] for q in report["evidence"] if q.get("positive")}
        heavy = [i for i in order if high[i] > 56.0]
        if 0 < len(heavy) < len(order):
            options.append(
                dict(
                    id="tailored",
                    work=order,
                    heavy=heavy,
                    delay=round(6 + min(8, (len(order) - 1) * 1.5)),
                    cost=3 * len(order) + 3 * len(heavy),
                )
            )
    return options


def compare(plan):
    mode = plan.mode
    base = plan.choices[0]
    local = plan.evolution
    scores = []
    for choice in plan.choices:
        metrics = choice["metrics"]
        upper = spread = 0.0
        if local:
            scenarios = local["plans"][choice["id"]]
            minute = local["times"].index(30)
            bands = np.asarray(scenarios["impact"])
            upper = float(bands[:, minute, 2].max(initial=0.0))
            # Penalise the site with the largest long-horizon uncertainty,
            # without summing overlapping surface storage volumes.
            spread = float((bands[:, -1, 2] - bands[:, -1, 1]).max(initial=0.0))
        weight = 0.35 if mode == "drain" else 1.1
        premium = weight * (0.55 * upper + 0.45 * spread)
        volume = base["metrics"]["volume"] - metrics["volume"]
        amount = "localPeak" if mode == "drain" else "loss"
        change = base["metrics"][amount] - metrics[amount]
        scores.append(
            dict(
                id=choice["id"],
                score=round(choice["score"] + premium, 5),
                marginal=round(volume, 4),
                impact=round(change, 4),
                work=len(choice["work"]),
                delay=choice["delay"],
                cost=choice["cost"],
                upper=round(upper, 4),
                spread=round(spread, 4),
                premium=round(premium, 5),
            )
        )
    options = sorted(scores[1:], key=lambda q: (q["score"], q["cost"], q["delay"], q["id"]))
    best = options[0] if options else None
    plan.recommended = best["id"] if best else None
    benefit = scores[0]["score"] - best["score"] if best else None
    prior = priority(mode, plan.report, plan.world[0], plan.results["wait"])
    return dict(
        horizon=30,
        tail=120,
        criterion="impact-cost-risk-v1",
        alternatives=scores,
        conditional=plan.provisional,
        priority=prior,
        advantage=round(benefit, 5) if best else None,
        monitor=not best or benefit <= 0,
    )
