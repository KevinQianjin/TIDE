"""Explain the stop from the public trace, before any answer is released.

This module takes no world, seal, seed or settings. Both clients render the
same small human-readable explanation from the facts in the signed lock.
"""

from collections import defaultdict
import math

import numpy as np

from active_observer import MAX_MISS
from city_map import MAX_SITES
from city_meter import design, direct
from protocol import LOCAL_SIGMA, PAIRED_SIGMA, MAXIMUM_VISITS
from station_feed import sizes


def negative_checks(mode, rows, points):
    """Reproduce the one-sided repeat veto for observed sites only.

    Report only an unresolved negative that has used all its visits. A
    completed third visit alone does not imply a disagreement.
    """
    checks = defaultdict(list)
    clocks = defaultdict(list)
    for row in rows:
        site = row["request"]["site"]
        if site >= 0 and site not in points and row["values"]:
            checks[site].append(row["values"][:3])
            clocks[site].append((row["request"].get("ask") or [0])[0])
    if not any(len(r) == MAXIMUM_VISITS for r in checks.values()):
        return []
    pairs, _, scales, _ = design(mode)
    survey = rows[0]["values"]
    count, _, _ = sizes(mode, len(pairs), survey)
    z = -np.quantile(np.asarray(survey[-3 * count :], float) / 10.0, 0.158655254) / PAIRED_SIGMA
    factor = min((1.0, 1.5, 2.0), key=lambda w: abs(z - w))
    nominal = LOCAL_SIGMA * factor
    minimum = scales.min()
    failures = []
    for i, samples in sorted(checks.items()):
        if len(samples) != MAXIMUM_VISITS:
            continue
        pattern = direct(scales[i], 1.0)
        root = math.sqrt(len(samples))
        fit = (
            np.asarray(samples, float).sum(0)
            / 10.0
            @ pattern
            / (np.linalg.norm(pattern) * nominal * root)
        )
        weak = np.linalg.norm(direct(minimum if factor == 1.0 else scales[i], 1.0))
        limit = min(3.0, (weak - math.sqrt(3.0) * 0.05) * root / nominal - 4.95)
        if any(clocks[i]):
            from six_probe import contrast

            records = [
                (code, np.asarray(q, float) / 10.0)
                for code, q in zip(clocks[i], samples, strict=True)
            ]
            fit, limit = contrast(scales[i], factor, records, minimum if factor == 1.0 else None)
        if fit > limit:
            failures.append(
                dict(
                    site=i,
                    visits=len(samples),
                    score=round(float(fit), 6),
                    limit=round(float(limit), 6),
                )
            )
    return failures


def explain(mode, profile, report, observations):
    """Lock evidence for unavailable, incomplete or inconclusive reports."""
    if report["status"] not in ("partial", "uncertain"):
        return []
    if not observations or not observations[0]["values"]:
        return [dict(kind="no-data")]
    conditions = []
    if not observations[-1]["values"]:
        conditions.append(dict(kind="interrupted"))
    missing = report.get("unknown") or 0
    if missing:
        if profile == "sparse":
            conditions.append(dict(kind="sparse", links=missing))
        else:
            conditions.append(
                dict(kind="coverage", stations=report["meters"] - report["available"], links=missing)
            )
    selection = report.get("selection") or {}
    if selection.get("extra", 0) and missing:
        if selection["extra"] >= selection["limit"]:
            conditions.append(
                dict(kind="mobile-cap", limit=selection["limit"], count=selection.get("checked", 0))
            )
        if report.get("ambiguous"):
            conditions.append(
                dict(kind="mobile-open", count=len(report["ambiguous"]), site=report["ambiguous"][0])
            )
    if conditions and (
        report["status"] == "partial" or not observations[-1]["values"] or profile == "sparse"
    ):
        return conditions
    points = set(report.get("points", ()))
    seen = {r["request"]["site"] for r in observations if r["request"]["site"] >= 0 and r["values"]}
    if len(points) > MAX_SITES:
        conditions.append(dict(kind="too-many", count=len(points), limit=MAX_SITES))
    if not report.get("evaluated") and report.get("sweeps", 0) >= 2:
        conditions.append(dict(kind="screen"))
        return conditions
    if profile != "sparse":
        failures = negative_checks(mode, observations, points)
        if failures:
            conditions.append(dict(kind="repeat", count=len(failures), **failures[0]))
    if report.get("steps", 0) >= (report.get("budget") or 204):
        conditions.append(dict(kind="budget", limit=report.get("budget", 204)))
    if points - seen:
        conditions.append(dict(kind="unconfirmed", count=len(points - seen)))
    if report.get("omitted") is not None and report["omitted"] > MAX_MISS:
        conditions.append(dict(kind="risk", estimate=report["omitted"], limit=MAX_MISS))
    if report.get("confidence") is not None and report["confidence"] < 0.95:
        conditions.append(dict(kind="confidence", estimate=report["confidence"], limit=0.95))
    if points and not (seen - points):
        conditions.append(dict(kind="control"))
    if not conditions:
        conditions.append(dict(kind="consistency"))
    return conditions
