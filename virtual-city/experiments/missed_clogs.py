"""Counterfactual work orders on the two-outfall network. No live policy changes."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path[:0] = [str(HERE), str(HERE.parent / "app")]

import crew_outfalls as study

lab = study.lab
N = study.h.N
LOADS = ("recorded", "rainOnly", "lossOnly", "stress")
RULES = ("together", "path", "missingScan", "falseClear", "outletsOnly")
SNAPSHOT = HERE / "missed-clogs.json"


def schedule(g, at, targets, inspected):
    """Return release clocks from the surviving work order and visible visit list."""
    if not targets or not set(targets) <= set(inspected):
        raise ValueError("Every assigned job needs a visit")
    times = lab.crew.schedules(targets, 0)
    ready = times["ready"]
    capacity = lab.capacity_schedule(g, ready)
    group = np.full(N, at + study.h.HORIZON + 1, dtype=int)
    path = group.copy()
    checked = group.copy()
    outlets = group.copy()
    for i in targets:
        group[i] = at + times["together"][i]
        below = study.downstream(i)
        path[i] = group[i] if any(j in ready for j in below) else at + capacity[i]
        checked[i] = path[i] if all(j in inspected for j in below) else group[i]
        outlets[i] = path[i] if not below else group[i]
    return np.stack((group, path, checked, outlets))


def omit(g, at, targets, inspected, site):
    """Build both visit histories. The omitted pipe stays physically restricted."""
    remaining = tuple(i for i in targets if i != site)
    if site not in targets or site not in inspected:
        raise ValueError("Omission requires a previously visited target")
    absent = schedule(g, at, remaining, inspected - {site})
    visited = schedule(g, at, remaining, inspected)
    if not np.array_equal(absent[[0, 1, 3]], visited[[0, 1, 3]]):
        raise ValueError("A rule without scan access changed its decision")
    return np.stack((absent[0], absent[1], absent[2], visited[2], absent[3]))


def loads(storm):
    heavy = study.stress(storm)
    return (storm, replace(storm, rain=heavy.rain, catchment=heavy.catchment),
            replace(storm, before=heavy.before), heavy)


def replay(g, storm, clocks):
    """An unassigned job never changes capacity. Recompute streets from dry conditions."""
    unique, inverse = np.unique(clocks.reshape(-1, N), axis=0, return_inverse=True)
    outcome = np.where(unique < len(storm.rain), storm.after, storm.before)
    pipes, surface = study.simulate(g, replace(storm, release=unique, after=outcome))
    spill = pipes.spill[storm.at + 1:].sum(axis=0)
    peak = surface.series[storm.at // study.DT:].max(axis=0) * 100
    index = inverse.reshape(clocks.shape[:-1])
    return spill[index], peak[index]


def run_case(row):
    targets = tuple(map(int, row["targets"].split()))
    if len(targets) < 2:
        return None
    visited = set(map(int, row["scans"].split()))
    g = study.geometry()
    source = lab.storm((row, row))
    if set(targets) != set(np.flatnonzero(source.before < 1)):
        raise ValueError("Expected complete diagnosis before removing one job")
    clocks = np.stack([omit(g, source.at, targets, visited, i) for i in targets])
    # Freeze decisions before choosing a load. In particular, do not call stress()
    # on an incomplete order, as it would silently remove the hidden blockage.
    volumes, peaks = zip(*(replay(g, base, clocks) for base in loads(source)))
    return dict(plan=np.full(len(targets), int(row["id"])), missed=np.array(targets),
                at=np.full(len(targets), source.at), release=clocks,
                originalFinish=np.full(len(targets), source.release[0, targets[0]]),
                spill=np.stack(volumes, axis=1), peak=np.stack(peaks, axis=1))


def experiment():
    identity = study.inputs()
    if identity != json.loads(study.SNAPSHOT.read_bytes())["inputs"]:
        raise ValueError("Two-outfall inputs changed")
    rows = list(lab.crew.other_jets(lab.timing.SOURCE.read_bytes()))
    with ProcessPoolExecutor(max_workers=2) as pool:
        cases = [c for c in pool.map(run_case, rows) if c is not None]
    arrays = {name: np.concatenate([c[name] for c in cases]) for name in cases[0]}
    return summarize(identity, len(rows) - len(cases), arrays), arrays


def summarize(identity, no_crew, a):
    """Match each policy with Together on exactly the same shortened work order."""
    release = a["release"]
    early = release < release[:, :1]
    feeder = np.array([bool(study.downstream(i)) for i in range(N)])
    # This diagnostic uses the omitted identity only after all schedules have run.
    exposed = np.array([[site in study.downstream(i) for i in range(N)] for site in a["missed"]])
    shorter = release[:, 0].min(axis=1) < a["originalFinish"]
    result = dict(inputs=identity, noCrew=no_crew, plans=len(np.unique(a["plan"])),
                  omissions=len(release), earlierFinish=int(shorter.sum()), actions={}, loads={})
    for j, name in enumerate(RULES):
        result["actions"][name] = dict(
            early=int(early[:, j].any(axis=1).sum()),
            earlyFeeder=int((early[:, j] & feeder).any(axis=1).sum()),
            earlyAboveMiss=int((early[:, j] & exposed).any(axis=1).sum()))
    at_risk = (early & exposed[:, None]).any(axis=2)
    for k, load in enumerate(LOADS):
        result["loads"][load] = score(a["spill"][:, k], a["peak"][:, k],
                                      shorter, at_risk, a["plan"])
    # Under both overrides these keys determine the entire physical replay.
    # The Together row also identifies the jobs that remain on the order.
    keys = np.column_stack((a["at"], a["missed"], release.reshape(len(release), -1)))
    keep = np.unique(keys, axis=0, return_index=True)[1]
    stress = LOADS.index("stress")
    result["uniqueStress"] = dict(
        trials=len(keep), scores=score(a["spill"][keep, stress], a["peak"][keep, stress],
                                       shorter[keep], at_risk[keep]))
    return result


def score(volume, peak, shorter, at_risk, plans=None):
    scores = {}
    total = volume.sum(axis=-1)
    for j, name in enumerate(RULES):
        delta = total[:, j] - total[:, 0]
        depth = peak[:, j] - peak[:, 0]
        local = (volume[:, j] - volume[:, 0]).max(axis=1)
        higher = delta > lab.crew.spill_map.TOTAL_TOLERANCE
        deeper = depth > lab.crew.PEAK_TOLERANCE
        rise = local >= lab.EVENT_M3
        any_rise = higher | deeper | rise
        scores[name] = dict(
            meanSpillM3=round(float(total[:, j].mean()), 6),
            meanPeakCm=round(float(peak[:, j].mean()), 6),
            higherTotals=int(higher.sum()), higherPeaks=int(deeper.sum()),
            higherInlets=int(rise.sum()), higherByOneMm=int((depth >= .1).sum()),
            worstLocalM3=round(float(local.max(initial=0)), 6),
            worstPeakRiseMm=round(10 * float(depth.max(initial=0)), 6),
            anyRise=int(any_rise.sum()), unchangedFinishRise=int((any_rise & ~shorter).sum()),
            outsideRouteRise=int((any_rise & ~at_risk[:, j]).sum()))
        if plans is not None:
            scores[name]["plansWithRise"] = len(np.unique(plans[any_rise]))
    return scores


def demo_html(result, a):
    """Embed numeric replay outputs locally. Only aggregates go into the snapshot."""
    elapsed = a["release"] - a["at"][:, None, None]
    data = dict(rules=RULES, loads=LOADS, counts=result["loads"],
                plan=a["plan"].tolist(), missed=a["missed"].tolist(),
                finish=(a["originalFinish"] - a["at"]).tolist(),
                seconds=np.where(elapsed <= study.h.HORIZON, elapsed, -1).tolist(),
                links=study.LINKS.tolist(), spill=a["spill"].tolist(),
                peakMm=(a["peak"] * 10).tolist())
    payload = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", r"\u003c")
    template = (HERE / "missed-clogs.template.html").read_text(encoding="utf-8")
    return template.replace("__REPLAY_DATA__", payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--json", action="store_true", help="Print public aggregates")
    mode.add_argument("--check-inputs", action="store_true", help="Verify inputs without replaying")
    mode.add_argument("--demo", action="store_true", help="Save an offline explorer under .work after verifying")
    args = parser.parse_args()
    if args.check_inputs:
        if study.inputs() != json.loads(SNAPSHOT.read_bytes())["inputs"]:
            raise SystemExit("Missed-clog inputs changed")
        print("PASS source data, hydraulic model, layout and stress settings")
        return
    actual, arrays = experiment()
    if args.json:
        print(json.dumps(actual, indent=2, allow_nan=False))
    elif json.loads(SNAPSHOT.read_bytes()) != actual:
        raise SystemExit("Missed-clog results differ from the snapshot")
    else:
        print(f"PASS {actual['omissions']} omissions from {actual['plans']} multi-job plans, "
              f"{actual['noCrew']} without remaining jobs excluded, {len(LOADS)} loads, "
              f"{len(RULES)} rules, basin and street balances")
        if args.demo:
            output = HERE.parent / ".work" / "TIDE-missed-clogs.html"
            output.parent.mkdir(exist_ok=True)
            output.write_text(demo_html(actual, arrays), encoding="utf-8")
            print(output)


if __name__ == "__main__":
    main()
