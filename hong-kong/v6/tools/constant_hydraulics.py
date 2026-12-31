"""Controlled synthetic comparisons with matched constant runoff, not field data.

These one-reach fixtures remove the ramp/export confounder. They do not make
the native bounded reservoir and SWMM dynamic-wave equations equivalent.
"""
import argparse
import csv
import ctypes as ct
import hashlib
import json
import math
import os
from pathlib import Path
import numpy as np
from common import ROOT, NATIVE, scratch
from city_rain import simulate, END, WARM
from drain import LOCK, library

# EPA SWMM 5.2.4 src/solver/include/swmm5.h, node properties.
NODE_DEPTH, NODE_VOLUME, NODE_LATFLOW, NODE_INFLOW, NODE_OVERFLOW = 303, 305, 306, 307, 308
LINK_FULLFLOW, LINK_FLOW = 406, 410
CASES = (("dry", 0.0, False), ("open", 0.001, False),
         ("surcharged", 0.2, False), ("blocked", 0.001, True))
INPUT_TOLERANCE = 1e-10


def fixture(q, blocked=False):
    if not math.isfinite(q) or q < 0:
        raise ValueError("Use finite nonnegative constant inflow")
    diameter, length, slope = 0.3, 10.0, 0.01
    area = math.pi * diameter ** 2 / 4
    capacity = area * (diameter / 4) ** (2 / 3) * math.sqrt(slope) / 0.013
    net = dict(m=2, n=1, a=np.array([0], "i"), b=np.array([1], "i"),
               sink=np.array([0, 1], "u1"), links=np.array([0], "i"),
               rate=np.array([37.2, 0.0]), effective=np.array([q * 100000, 0.0]),
               tau=np.full(2, 0.001), shaft=np.full(2, 1.35),
               storage=np.array([area * length]), cap=np.array([capacity]))
    # exp(-2/0.001) underflows exactly to zero: every native step adds q*2.
    if np.exp(-2 / net["tau"])[0] != 0:
        raise RuntimeError("Constant forcing fixture no longer holds")
    actual = float((net["rate"][0] - 1.2) * net["effective"][0] / 3600000)
    level = np.array([100.0 if blocked else 0.0])
    return net, level, actual


def deck(q, blocked, step):
    if not math.isfinite(q) or q < 0 or step not in (0.5, 0.25, 0.125):
        raise ValueError("Use finite nonnegative inflow and a supported fixed routing step")
    limit = "0.00000001" if blocked else "0"
    return f"""[TITLE]
TIDE synthetic constant-inflow control; no surveyed or field-accuracy claim
[OPTIONS]
FLOW_UNITS CMS
FLOW_ROUTING DYNWAVE
LINK_OFFSETS DEPTH
START_DATE 01/01/2025
START_TIME 00:00:00
END_DATE 01/01/2025
END_TIME 00:34:00
REPORT_STEP 00:01:00
ROUTING_STEP {step}
VARIABLE_STEP 0
MIN_SURFAREA 1.35
MIN_SLOPE 0
MAX_TRIALS 28
HEAD_TOLERANCE 0.00005
ALLOW_PONDING NO
[REPORT]
INPUT NO
CONTROLS NO
NODES NONE
LINKS NONE
[JUNCTIONS]
J0 1.0 1.0 0 0 0
[OUTFALLS]
O0 0.9 FREE NO
[CONDUITS]
P0 J0 O0 10 0.013 0 0 0 {limit}
[XSECTIONS]
P0 CIRCULAR 0.3 0 0 0 1
[INFLOWS]
J0 FLOW Q FLOW 1 {q:.17g} 0
[TIMESERIES]
Q 00:00 1
Q 00:34 1
"""


def native_run(net, level, q):
    if not math.isfinite(q) or q < 0:
        raise ValueError("Invalid expected constant inflow")
    spill, state, ledger, error = simulate(net, level, {})
    times = np.arange(WARM, END + 1, 60)
    gap = float(np.max(np.abs(ledger[:, 0] - times * q)))
    if gap > INPUT_TOLERANCE:
        raise ValueError("Native input does not match the declared constant history")
    return dict(inputM3=float(ledger[-1, 0]), outletM3=float(ledger[-1, 1]),
                storedM3=float(ledger[-1, 2]), spillM3=float(spill.sum()),
                nominalCapacityCms=float(net["cap"][0]),
                budgetError=error, maximumInputIntegralErrorM3=gap)


def swmm_run(code, q, step):
    if not math.isfinite(q) or q < 0 or step not in (0.5, 0.25, 0.125):
        raise ValueError("Invalid control input or routing step")
    with LOCK, scratch() as folder:
        folder = Path(folder)
        inp, rpt, out = (folder / name for name in ("control.inp", "control.rpt", "control.out"))
        inp.write_text(code, encoding="ascii")
        dll = library()
        if dll.swmm_getVersion() != 52004:
            raise RuntimeError("Use the released SWMM 5.2.4 engine")
        opened = running = False
        history = []
        maximum_rate_error = maximum_bucket_error = bucket = 0.0
        maximum_link_flow = 0.0

        def check(rc):
            if rc:
                msg = ct.create_string_buffer(512)
                dll.swmm_getError(msg, 512)
                raise RuntimeError("SWMM " + str(rc) + " " + msg.value.decode(errors="replace"))

        try:
            opened = True
            check(dll.swmm_open(*(os.fsencode(os.path.relpath(p)) for p in (inp, rpt, out))))
            check(dll.swmm_start(0))
            running = True
            node, outlet = (dll.swmm_getIndex(2, name) for name in (b"J0", b"O0"))
            link = dll.swmm_getIndex(3, b"P0")
            if min(node, outlet, link) < 0:
                raise RuntimeError("Missing fixture nodes or link")
            elapsed = ct.c_double()
            for k in range(1, round(END / step) + 1):
                check(dll.swmm_step(ct.byref(elapsed)))
                seconds = elapsed.value * 86400
                if not math.isfinite(seconds) or abs(seconds - k * step) > 1e-7:
                    raise RuntimeError("Unexpected SWMM clock")
                value = dll.swmm_getValue
                rate = value(NODE_LATFLOW, node)
                overflow = value(NODE_OVERFLOW, node)
                link_flow = value(LINK_FLOW, link)
                if not all(map(math.isfinite, (rate, overflow, link_flow))):
                    raise RuntimeError("Nonfinite SWMM state")
                if abs(rate - q) > INPUT_TOLERANCE:
                    raise ValueError("SWMM input does not match the declared constant history")
                maximum_rate_error = max(maximum_rate_error, abs(rate - q))
                maximum_link_flow = max(maximum_link_flow, link_flow)
                bucket += rate * step
                if k % round(2 / step) == 0:
                    maximum_bucket_error = max(maximum_bucket_error, abs(bucket - q * 2))
                    bucket = 0.0
                history.append([k * step, rate, overflow, value(NODE_DEPTH, node),
                                value(NODE_VOLUME, node), value(NODE_INFLOW, outlet), link_flow])
                if not all(map(math.isfinite, history[-1])):
                    raise RuntimeError("Nonfinite SWMM trace")
            final_depth, final_link_flow = value(NODE_DEPTH, node), value(LINK_FLOW, link)
            nominal_full_flow = value(LINK_FULLFLOW, link)
            sampled_input = math.fsum(row[1] * step for row in history)
            sampled_spill = math.fsum(max(row[2], 0) * step for row in history)
            warnings = dll.swmm_getWarnings()
            check(dll.swmm_end())
            running = False
            runoff, flow, quality = ct.c_float(), ct.c_float(), ct.c_float()
            check(dll.swmm_getMassBalErr(ct.byref(runoff), ct.byref(flow), ct.byref(quality)))
            if not math.isfinite(flow.value):
                raise RuntimeError("Nonfinite continuity result")
            result = dict(stepSeconds=step, continuityErrorPercent=float(flow.value),
                          passedContinuity=abs(flow.value) < 0.1, warnings=warnings,
                          sampledInputM3=sampled_input, rightEndpointSampledSpillM3=sampled_spill,
                          maximumInputRateErrorCms=maximum_rate_error,
                          maximumTwoSecondInputErrorM3=maximum_bucket_error,
                          nominalFullFlowCms=nominal_full_flow,
                          maximumObservedLinkFlowCms=maximum_link_flow,
                          finalLinkFlowCms=final_link_flow, finalNodeDepthM=final_depth)
        finally:
            try:
                if running:
                    dll.swmm_end()
            finally:
                if opened:
                    dll.swmm_close()
        if (maximum_rate_error > INPUT_TOLERANCE or maximum_bucket_error > INPUT_TOLERANCE
                or abs(sampled_input - q * END) > INPUT_TOLERANCE):
            raise ValueError("SWMM input does not match the declared constant history")
        return result, history, rpt.read_text(errors="replace")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".work/constant-hydraulics")
    parser.add_argument("--verbose", action="store_true", help="print full case results before the final summary")
    opt = parser.parse_args()
    output = opt.output.resolve()
    if output == (ROOT / ".work").resolve() or not output.is_relative_to((ROOT / ".work").resolve()):
        parser.error("output must be a new directory under hong-kong/v6/.work")
    output.mkdir(parents=True, exist_ok=False)
    sources = [Path(__file__).resolve(), ROOT / "app/city_rain.py", ROOT / "native/city.c",
               NATIVE / "city.dll", NATIVE / "swmm5.dll", ROOT / "reports/city/wave-check.json"]
    report = dict(scope="Synthetic one-reach matched-constant-input controls; not field validation",
                  horizonSeconds=END, warmupSeconds=WARM,
                  inputRateToleranceCms=INPUT_TOLERANCE, inputVolumeToleranceM3=INPUT_TOLERANCE,
                  strictContinuityThresholdPercent=0.1,
                  sources={p.relative_to(ROOT).as_posix(): digest(p) for p in sources}, cases=[])
    for name, q, blocked in CASES:
        net, level, actual = fixture(q, blocked)
        case = dict(name=name, inputRateCms=actual, blocked=blocked,
                    native=native_run(net, level, actual), swmm=[])
        for step in (0.5, 0.25, 0.125):
            code = deck(actual, blocked, step)
            result, history, text = swmm_run(code, actual, step)
            tag = f"{name}-{step:g}"
            (output / (tag + ".inp")).write_text(code, encoding="ascii")
            (output / (tag + ".rpt")).write_text(text, encoding="utf8")
            with (output / (tag + ".csv")).open("w", newline="", encoding="utf8") as stream:
                writer = csv.writer(stream)
                writer.writerow(["seconds", "lateralCms", "overflowCms", "depthM", "nodeVolumeM3", "outletInflowCms", "linkFlowCms"])
                writer.writerows(history)
            case["swmm"].append(result)
        report["cases"].append(case)
        if opt.verbose:
            print(json.dumps(case), flush=True)
    if any(digest(p) != report["sources"][p.relative_to(ROOT).as_posix()] for p in sources):
        raise RuntimeError("Source or reference changed during control study")
    report["sourcesUnchanged"] = True
    (output / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    summary = [dict(name=c["name"], nativeSpillM3=c["native"]["spillM3"],
                    swmmRightEndpointSpillM3=[r["rightEndpointSampledSpillM3"] for r in c["swmm"]],
                    swmmContinuityErrorPercent=[r["continuityErrorPercent"] for r in c["swmm"]],
                    swmmPassedContinuity=[r["passedContinuity"] for r in c["swmm"]]) for c in report["cases"]]
    print(json.dumps(dict(cases=summary, output=str(output), sourcesUnchanged=True)))


if __name__ == "__main__":
    main()
