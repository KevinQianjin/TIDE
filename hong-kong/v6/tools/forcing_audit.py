"""Audit native versus exported SWMM runoff inputs; never run the SWMM solver.

Only the elapsed-time, CMS, FLOW-series subset emitted by city_wave.deck is
supported. Unknown syntax or changed forcing assumptions fail explicitly.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import numpy as np


def ramp_volume(rate, tau, horizon, *, discrete=False, step=2.0):
    rate, tau = np.broadcast_arrays(np.asarray(rate, float), np.asarray(tau, float))
    if (not np.isfinite(rate).all() or not np.isfinite(tau).all()
            or np.any(rate < 0) or np.any(tau <= 0)
            or not np.isfinite(horizon) or horizon <= 0):
        raise ValueError("Invalid runoff ramp")
    if discrete:
        if not np.isfinite(step) or step <= 0 or horizon % step:
            raise ValueError("Horizon must contain whole native steps")
        f = np.exp(-step / tau)
        return rate * step * (horizon / step - f * np.expm1(-horizon / tau) / np.expm1(-step / tau))
    return rate * (horizon + tau * np.expm1(-horizon / tau))


def linear_integral(points, horizon):
    points = np.asarray(points, float)
    if (points.ndim != 2 or points.shape[1] != 2 or len(points) < 2
            or not np.isfinite(points).all() or np.any(points[:, 1] < 0)
            or np.any(np.diff(points[:, 0]) <= 0) or points[0, 0] != 0
            or not np.isfinite(horizon) or not 0 < horizon <= points[-1, 0]):
        raise ValueError("Series must start at zero, increase strictly and cover the horizon")
    inside = points[:, 0] < horizon
    times = np.r_[points[inside, 0], horizon]
    values = np.r_[points[inside, 1], np.interp(horizon, points[:, 0], points[:, 1])]
    return float(np.trapezoid(values, times))


def parse_export(code, horizon):
    section = ""
    units = None
    series, inflows = {}, {}
    for raw in code.splitlines():
        line = raw.split(";", 1)[0].strip()
        if not line:
            continue
        if line.startswith("["):
            section = line.upper()
            continue
        fields = line.split()
        if section == "[OPTIONS]" and fields[0] == "FLOW_UNITS":
            units = fields[1:]
        elif section == "[TIMESERIES]":
            if len(fields) != 3 or not re.fullmatch(r"\d+:[0-5]\d", fields[1]):
                raise ValueError("Unsupported exported time-series syntax")
            hour, minute = map(int, fields[1].split(":"))
            series.setdefault(fields[0], []).append((hour * 3600 + minute * 60, float(fields[2])))
        elif section == "[INFLOWS]":
            if (len(fields) != 7 or not re.fullmatch(r"J\d+", fields[0])
                    or fields[1] != "FLOW" or fields[3] != "FLOW"
                    or float(fields[4]) != 1 or float(fields[6]) != 0):
                raise ValueError("Unsupported exported inflow syntax")
            node = int(fields[0][1:])
            scale = float(fields[5])
            if node in inflows or not np.isfinite(scale) or scale < 0:
                raise ValueError("Duplicated or invalid exported inflow")
            inflows[node] = (fields[2], scale)
    if units != ["CMS"]:
        raise ValueError("Only CMS exports are supported")
    for name, _ in inflows.values():
        if name not in series:
            raise ValueError("Missing exported series")
        linear_integral(series[name], horizon)
    return inflows, series


def audit(net, nodes, code, horizon=1980):
    nodes = np.asarray(nodes, int)
    if len(np.unique(nodes)) != len(nodes):
        raise ValueError("Repeated audited node")
    rates = np.maximum(net["rate"][nodes] - 1.2, 0) * net["effective"][nodes] / 3600000
    tau = net["tau"][nodes]
    native = ramp_volume(rates, tau, horizon, discrete=True)
    continuous = ramp_volume(rates, tau, horizon)
    rounded = np.round(tau)
    rounded_volume = ramp_volume(rates, rounded, horizon)
    inflows, series = parse_export(code, horizon)
    if set(inflows) != set(nodes[rates > 0].tolist()):
        raise ValueError("Exported runoff node coverage differs")
    ideal_linear = np.zeros(len(nodes))
    exported = np.zeros(len(nodes))
    for at, node in enumerate(nodes):
        if rates[at] == 0:
            continue
        name, scale = inflows[int(node)]
        points = np.asarray(series[name], float)
        expected = 1 - np.exp(-points[:, 0] / rounded[at])
        if (np.max(np.abs(points[:, 1] - expected)) > 5.001e-9
                or abs(scale - rates[at]) > 5.001e-10):
            raise ValueError("Export no longer matches the rounded-ramp/text-precision assumptions")
        ideal_linear[at] = rates[at] * linear_integral(np.column_stack((points[:, 0], expected)), horizon)
        exported[at] = scale * linear_integral(points, horizon)
    parts = dict(
        discreteToContinuous=float(np.sum(continuous - native)),
        tauRounding=float(np.sum(rounded_volume - continuous)),
        linearSampling=float(np.sum(ideal_linear - rounded_volume)),
        textRounding=float(np.sum(exported - ideal_linear)),
    )
    native_total, exported_total = float(native.sum()), float(exported.sum())
    delta = exported_total - native_total
    if not np.isclose(sum(parts.values()), delta, rtol=1e-10, atol=1e-8):
        raise ValueError("Forcing decomposition did not close")
    return dict(
        representedNodes=len(nodes), runoffNodes=len(inflows), horizonSeconds=horizon,
        nativeRepresentedM3=native_total, continuousUnroundedM3=float(continuous.sum()),
        exportedM3=exported_total, exportedMinusNativeM3=delta,
        relativeDifferencePercent=100 * delta / native_total if native_total else None,
        differenceComponentsM3=parts,
    )


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def native_component_input(net, reaches, level):
    """Cross-check the input integral against the actual native kernel ledger."""
    from city_rain import available, simulate
    nodes = np.unique(np.r_[net["a"][reaches], net["b"][reaches]])
    subset = {key: net[key][nodes] for key in ("rate", "effective", "tau", "shaft", "sink")}
    subset.update(m=len(nodes), n=len(reaches),
                  a=np.searchsorted(nodes, net["a"][reaches]).astype("i"),
                  b=np.searchsorted(nodes, net["b"][reaches]).astype("i"),
                  links=np.arange(len(reaches), dtype="i"),
                  storage=net["storage"][reaches], cap=net["cap"][reaches])
    blocked = 100 * (1 - available(net, level)[reaches] / subset["cap"])
    _, _, ledger, error = simulate(subset, blocked, {})
    return float(ledger[-1, 0]), error


def summarize(cases):
    percent = [row["relativeDifferencePercent"] for row in cases if row["relativeDifferencePercent"] is not None]
    return dict(
        cases=len(cases),
        relativeDifferencePercentRange=[min(percent), max(percent)] if percent else None,
        totalNativeRepresentedM3=sum(row["nativeRepresentedM3"] for row in cases),
        totalExportedM3=sum(row["exportedM3"] for row in cases),
        maximumAdditionalTerminalInputM3=max(row["nativeAdditionalTerminalM3"] for row in cases),
        differenceComponentsM3={key: sum(row["differenceComponentsM3"][key] for row in cases)
                                for key in cases[0]["differenceComponentsM3"]},
    )


def main():
    from common import ROOT, NATIVE
    sys.path.insert(0, str(ROOT / "tools"))
    from convergence import study, records
    from city_wave import deck
    from city_rain import END

    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--case", type=int, nargs="+")
    selection.add_argument("--all", action="store_true")
    parser.add_argument("--native-check", action="store_true", help="also verify component input totals against the released native kernel")
    parser.add_argument("--verbose", action="store_true", help="print every case as well as the final summary")
    parser.add_argument("--output", type=Path, default=ROOT / ".work/forcing-audit")
    opt = parser.parse_args()
    rows, _ = records()
    indices = list(range(len(rows))) if opt.all else opt.case or [7]
    if len(set(indices)) != len(indices) or any(not 0 <= i < len(rows) for i in indices):
        parser.error("use distinct indices from the frozen local-case list")
    output = opt.output.resolve()
    if output == (ROOT / ".work").resolve() or not output.is_relative_to((ROOT / ".work").resolve()):
        parser.error("output must be a new directory under hong-kong/v6/.work")
    kernel = (ROOT / "native/city.c").read_text()
    if not re.search(r"^#define DW 2$", kernel, re.M) or not re.search(rf"^#define FIN {END}$", kernel, re.M):
        raise ValueError("Unsupported native clock; update and verify the audit assumptions")
    evidence = ROOT / "reports/city/wave-check.json"
    source_paths = [evidence, Path(__file__).resolve(), ROOT / "tools/convergence.py", ROOT / "app/city_wave.py",
                    ROOT / "app/city_rain.py", ROOT / "native/city.c", NATIVE / "city.dll",
                    ROOT / "app/city_map.py", ROOT / "data/city/drain.json.gz",
                    ROOT / "data/city/drain.npz", ROOT / "data/city/basins.npz"]
    sources = {p.relative_to(ROOT).as_posix(): digest(p) for p in source_paths}
    output.mkdir(parents=True, exist_ok=False)
    cases = []
    for index in indices:
        world, net = study(index)
        code, reaches, nodes, groups = deck(net, world[0])
        result = audit(net, nodes, code, END)
        all_nodes = np.unique(np.r_[net["a"][reaches], net["b"][reaches]])
        omitted = np.setdiff1d(all_nodes, nodes)
        omitted_rates = np.maximum(net["rate"][omitted] - 1.2, 0) * net["effective"][omitted] / 3600000
        result.update(case=index, site=rows[index]["id"], groups=groups,
                      nativeAdditionalTerminalM3=float(ramp_volume(omitted_rates, net["tau"][omitted], END, discrete=True).sum()))
        if opt.native_check:
            value, error = native_component_input(net, reaches, world[0])
            expected = result["nativeRepresentedM3"] + result["nativeAdditionalTerminalM3"]
            if not np.isclose(value, expected, rtol=1e-10, atol=1e-8):
                raise ValueError("Analytical native forcing differs from the component kernel ledger")
            result.update(nativeKernelInputM3=value, nativeKernelBudgetError=error)
        cases.append(result)
        (output / f"case-{index}.inp").write_text(code, encoding="ascii")
        if opt.verbose:
            print(json.dumps(result), flush=True)
    unchanged = digest(evidence) == sources[evidence.relative_to(ROOT).as_posix()]
    if not unchanged:
        raise RuntimeError("Frozen evidence changed during audit")
    report = dict(scope="Runoff inputs only; no hydraulic, surface, diagnosis or field accuracy claim",
                  swmmSolverRun=False, nativeKernelRun=bool(opt.native_check),
                  frozenEvidenceUnchanged=True, sources=sources, cases=cases, summary=summarize(cases))
    (output / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print(json.dumps(dict(summary=report["summary"], output=str(output), frozenEvidenceUnchanged=True)))


if __name__ == "__main__":
    main()
