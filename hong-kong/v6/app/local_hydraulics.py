"""Portable isolated pressure or drawdown rig. Every observation is charged.
Only the private driver calls the solvers. No state lookup table lives here.
"""

import os
from functools import lru_cache
from pathlib import Path
import ctypes as ct
import numpy as np
from common import scratch
from city_map import arrays
from supply import toolkit
from drain import LOCK, library


@lru_cache(maxsize=4096)
def pressurise(emitter, diameter, severity):
    # Independent 16, 25, 36 m sources. Include service-line head loss.
    heads = (16, 25, 36)
    branch = max(80, min(150, int(diameter)))
    deck = ["[TITLE]", "TIDE isolated pressure challenge", "[JUNCTIONS]"]
    deck.extend(f"J{i} 0 0" for i in range(3))
    deck += ["[RESERVOIRS]"] + [f"R{i} {h}" for i, h in enumerate(heads)]
    deck += ["[PIPES]"] + [f"P{i} R{i} J{i} 32 {branch} 120 0 Open" for i in range(3)]
    if severity > 0:
        deck += ["[EMITTERS]"] + [f"J{i} {emitter * severity:.10f}" for i in range(3)]
    deck += [
        "[OPTIONS]",
        "UNITS LPS",
        "HEADLOSS H-W",
        "EMITTER EXPONENT 0.5",
        "ACCURACY 0.000001",
        "TRIALS 180",
        "UNBALANCED STOP",
        "[TIMES]",
        "DURATION 0",
        "[REPORT]",
        "STATUS NO",
        "SUMMARY NO",
        "[END]",
    ]
    api = toolkit()
    project = ct.c_void_p()

    def check(code):
        if code:
            msg = ct.create_string_buffer(300)
            api.EN_geterror(code, msg, 300)
            raise RuntimeError("EPANET field check failed: " + msg.value.decode(errors="replace"))

    with scratch() as folder:
        base = Path(folder)
        inp = base / "tap.inp"
        inp.write_text("\n".join(deck) + "\n", encoding="ascii")
        check(api.EN_createproject(ct.byref(project)))
        opened = hyd = False
        try:
            check(
                api.EN_open(
                    project,
                    os.fsencode(os.path.relpath(inp)),
                    os.fsencode(os.path.relpath(base / "tap.rpt")),
                    b"",
                )
            )
            opened = True
            check(api.EN_openH(project))
            hyd = True
            check(api.EN_initH(project, 10))
            check(api.EN_runH(project, ct.byref(ct.c_long())))
            signal = []
            for k, h in enumerate(heads):
                v = ct.c_double()
                check(api.EN_getlinkvalue(project, k + 1, 8, ct.byref(v)))
                signal.append(v.value)
            return tuple(signal)
        finally:
            if hyd:
                api.EN_closeH(project)
            if opened:
                api.EN_close(project)
            api.EN_deleteproject(project)


@lru_cache(maxsize=16384)
def drawdown(cap, diameter, severity):
    # Two independent constant-area storage cells. Identical initial heads.
    # Compare reference and in-service spill curves under the same conditions.
    tau = max(40.0, 1.35 * diameter / cap)
    surface = tau * cap / diameter
    deck = [
        "[TITLE]",
        "TIDE isolated outlet challenge",
        "[OPTIONS]",
        "FLOW_UNITS CMS",
        "FLOW_ROUTING DYNWAVE",
        "START_DATE 01/01/2025",
        "END_DATE 01/01/2025",
        "END_TIME 00:01:00",
        "ROUTING_STEP 0.05",
        "NORMAL_FLOW_LIMITED BOTH",
        "VARIABLE_STEP 0",
        "MIN_SURFAREA 0.01",
        "MAX_TRIALS 36",
        "HEAD_TOLERANCE 0.0000002",
        "[STORAGE]",
    ]
    for i in range(2):
        deck.append(f"J{i} 0 {diameter * 1.5:.9f} {diameter * 0.8:.9f} FUNCTIONAL 0 0 {surface:.9f} 0 0")
    deck += ["[OUTFALLS]", "O0 0 FREE NO", "O1 0 FREE NO", "[OUTLETS]"]
    for i, a in enumerate((1.0, 1 - severity * 0.01)):
        deck.append(f"P{i} J{i} O{i} 0 FUNCTIONAL/HEAD {cap * a / diameter:.12f} 1 YES")
    with LOCK, scratch() as folder:
        p = Path(folder)
        inp = p / "test.inp"
        inp.write_text("\n".join(deck) + "\n", encoding="ascii")
        dll = library()

        def check(code):
            if code:
                msg = ct.create_string_buffer(320)
                dll.swmm_getError(msg, 320)
                raise RuntimeError("SWMM field check failed: " + msg.value.decode(errors="replace"))

        opened = running = False
        try:
            rc = dll.swmm_open(
                *[os.fsencode(os.path.relpath(x)) for x in (inp, p / "test.rpt", p / "test.out")]
            )
            opened = True
            check(rc)
            check(dll.swmm_start(0))
            running = True
            elapsed = ct.c_double()
            signal = []
            for k in range(1, 201):
                check(dll.swmm_step(ct.byref(elapsed)))
                if k in (60, 120, 200):
                    ref = dll.swmm_getValue(410, 0)
                    measured = dll.swmm_getValue(410, 1)
                    if ref <= 0 or not np.isfinite(measured):
                        raise ArithmeticError("No discharge reference")
                    signal.append(measured * 1000.0)
            check(dll.swmm_end())
            running = False
            a, b, c = ct.c_float(), ct.c_float(), ct.c_float()
            check(dll.swmm_getMassBalErr(ct.byref(a), ct.byref(b), ct.byref(c)))
            if not abs(b.value) < 0.1:
                raise ArithmeticError("Unqualified isolated SWMM challenge " + str(b.value))
            return tuple(signal)
        finally:
            if running:
                dll.swmm_end()
            if opened:
                dll.swmm_close()


def response(mode, i, value):
    d = arrays(mode)
    if mode == "drain":
        return np.array(drawdown(float(d["cap"][i]), float(d["height"][i]), float(value)))
    return np.array(pressurise(float(d["emitter"][i]), int(d["diameter"][i]), float(value)))
