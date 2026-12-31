"""Evaluate two frozen projections over every fresh case after opening.

Run from an installed V9 directory after nine_reproduce.py --through fresh.
No controller, generator or sensor is called. This is an exploratory check
of the effect size. It has no effect on the registered trials or release.
"""
from pathlib import Path
import sys
import json
import numpy as np

ROOT = Path.cwd().resolve()
if not (ROOT / "tools/nine_impact.py").is_file():
    raise RuntimeError("Run from the installation containing the completed study")
sys.path.insert(0, str(ROOT / "tools"))
from nine_impact import network, subgraph, RAIN, simulate, WARM, PERIOD, selftest
from nine_score import records
from nine_stages import PUBLIC, read, export, verify
from nine_topology import sha
from receipts import require


def template(rain):
    """The no-incident projection is known before reading any case."""
    net = network(rain)
    flow, state, _, balance = simulate(net, np.zeros(net["n"]), {})
    return net, flow[WARM // PERIOD:], state[:, 1], balance


def route(sub, levels):
    flow, state, _, balance = simulate(sub, levels, {})
    return flow[WARM // PERIOD:], state[:, 1], balance


def predict(net, locked):
    """Project certified locations only. No access to scoring inputs."""
    direct = {s["i"]: s["level"] for s in locked["sites"]}
    fits = locked["selection"]["hydraulicSearch"]["analysis"]["v9"]["severity"]
    if not direct:
        require(not fits)
        return None
    nodes, edges, sub = subgraph(net, np.array(sorted(direct), int))
    plain = np.array([direct.get(int(i), 0.) for i in edges], dtype=float)
    changed = plain.copy()
    for row in fits:
        j = np.searchsorted(edges, row["link"])
        require(edges[j] == row["link"] and plain[j] == row["measured"] > 0)
        changed[j] = row["estimate"]
    require(np.array_equal(plain > 0, changed > 0))
    base = route(sub, plain)
    v9 = base if np.array_equal(plain, changed) else route(sub, changed)
    affected = [s["link"] for s in fits]
    return nodes, edges, base, v9, affected


def grade(background, projection, labels):
    """Score every component. Identical components contribute exactly zero.

    Every trial used here has zero false positives. Thus the true affected
    components contain every changed prediction. In all other components
    both predictions and the reference equal the public zero-fault run.
    """
    net, healthy, discharge, worst = background
    count = len(labels)
    if count == 0:
        require(projection is None)
        return [0.] * 7, worst
    sites = np.array(sorted(labels), dtype=int)
    nodes, edges, sub = subgraph(net, sites)
    affected = np.searchsorted(edges, sites)
    require(np.array_equal(edges[affected], sites))
    levels = np.zeros(len(edges))
    levels[affected] = [labels[i] for i in sites]
    ref, flow, err = route(sub, levels)
    worst = max(worst, err)
    f = healthy[:, nodes].copy()
    q = discharge[:, edges].copy()
    selected = np.zeros(len(nodes), dtype=bool)
    if projection is not None:
        pn, pe, base, v9, affected_links = projection
        preds = (base, v9)
        if affected_links:
            ids = net["component"][net["a"][affected_links]]
            selected = np.isin(net["component"][nodes], ids)
        ni = np.searchsorted(nodes, pn)
        ei = np.searchsorted(edges, pe)
        require(np.array_equal(nodes[ni], pn) and np.array_equal(edges[ei], pe))
    # Accumulate the paired change before adding the common background.
    # Otherwise a small nonzero change can round to zero in two large totals.
    result = [count]
    parts = []
    for col in range(2):
        if projection is not None:
            f[:, ni], q[:, ei], err = preds[col]
            worst = max(worst, err)
        if col == 0:
            fixed = f[:, ~selected]
        else:
            require(np.array_equal(fixed, f[:, ~selected]), "Forecast changed in an unrelated component")
        subset = np.ascontiguousarray(f[:, selected]) - np.ascontiguousarray(ref[:, selected])
        parts.append(float(np.abs(subset).sum()))
        spill = float(np.abs(f - ref).sum())
        delta = q[:, affected].astype(float) - flow[:, affected].astype(float)
        result.extend([spill, float(np.abs(delta).sum() / 31)])
    require(abs((result[3]-result[1]) - (parts[1]-parts[0])) < 1.e-8, "Unexplained spill difference")
    return result + parts, worst


def summarize(samples, subset):
    """4,096 complete-world paired bootstrap draws. No site resampling."""
    a = np.array(samples, dtype=float)
    require(np.isfinite(a).all() and np.all(a >= 0.))
    n = len(a)
    total = a.sum(axis=0)
    require(n == subset["allWorlds"] and total[0] > 0.)
    rng = np.random.default_rng(9856223)
    intervals = []
    for _ in range(64):
        draw = a[rng.integers(n, size=(64, n))].sum(1)
        require(np.all(draw[:, 0] > 0.))
        intervals.append(np.column_stack([(draw[:, 6]-draw[:, 5])/n, (draw[:, 4]-draw[:, 2])/draw[:, 0]]))
    band = np.percentile(np.concatenate(intervals), [2.5, 97.5], axis=0)
    stats = dict(cases=n, allBlockages=int(total[0]), clear=int((a[:, 0] == 0).sum()))
    for i, key in enumerate(("spillAbsoluteError", "linkDischargeMAE")):
        u, v = total[i+1], total[i+3]
        div = (n, total[0])[i]
        direct = a[:, i+3] - a[:, i+1]
        d = a[:, 6] - a[:, 5] if i == 0 else direct
        stats[key] = dict(original=round(float(u/div), 12), conditional=round(float(v/div), 12),
                          change=round(float((v-u)/div), 12), paired95=band[:, i].round(12).tolist(),
                          relativeReductionPct=round(100.*float((u-v)/u), 7) if u else None,
                          signDifferencesFromSummingBackgroundFirst=int((np.sign(d) != np.sign(direct)).sum()),
                          better=int((d < 0).sum()), worse=int((d > 0).sum()), equal=int((d == 0).sum()))
    # Outside the original eligible components, estimates never change.
    # The total delta must therefore agree with the independent subset run.
    orig = subset["spillAbsoluteError"]
    full = stats["spillAbsoluteError"]
    require(abs(orig["delta"] * subset["eligibleWorlds"] - full["change"] * n) < 1.e-6)
    for col, key in enumerate(("original", "conditional")):
        require(abs(orig[key]*subset["eligibleWorlds"] - total[5+col]) < 1.e-6, "Component totals disagree")
    for key in ("better", "worse"):
        require(full[key] == orig[key+"Worlds"], "Inconsistent counts "+str((full, orig)))
    return stats


def main():
    verify()
    fresh = read(PUBLIC / "fresh.json")
    impact = read(PUBLIC / "impact.json")
    require(fresh["totals"]["falsePositives"] == 0)
    require(impact["fresh"] == sha(PUBLIC / "fresh.json"))
    selftest()
    templates = {r: template(r) for r in RAIN}
    trials = {r: [] for r in RAIN}
    worst = 0.
    unique = set()
    for _, block, _ in records("fresh", deep=True):
        for w in block:
            require(w["identity"] not in unique)
            unique.add(w["identity"])
            arm = w["arms"]["v8"]
            forecasts = {r: predict(t[0], arm["decision"]) for r, t in templates.items()}
            # Only the referee reads the opened targets after both forecasts.
            actual = dict(zip(w["truth"], w["levels"], strict=True))
            require(not arm["false"] and set(arm["detected"]) <= actual.keys())
            require(set(arm["detected"]) == {s["i"] for s in arm["decision"]["sites"]})
            for r, t in templates.items():
                row, err = grade(t, forecasts[r], actual)
                trials[r].append(row)
                worst = max(worst, err)
        if len(unique) % 432 == 0:
            print(len(unique), "paired cases", flush=True)
    by_rain = {str(r): summarize(trials[r], impact["rain"][str(r)]) for r in RAIN}
    for data in by_rain.values():
        require(data["cases"] == len(unique) == fresh["totals"]["cases"])
        require(data["allBlockages"] == fresh["totals"]["allFaults"])
    doc = dict(source=sha(Path(__file__)), postHoc=True, controlChanged=False, rain=by_rain,
               fresh=impact["fresh"], subset=sha(PUBLIC / "impact.json"), maxBalanceFraction=worst,
               scope="All fresh cases, including misses, silent components and no-incident worlds. "
                     "30-minute sum of absolute spill differences over junctions and ten-second bins "
                     "averaged per world. Discharge MAE at every true restriction over 31 timestamps. "
                     "Synthetic on-network routing only. No surface model or real observations.")
    export(PUBLIC / "network-effect.json", doc)
    print(json.dumps(doc, indent=2))


if __name__ == "__main__":
    main()
