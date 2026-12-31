"""Private, solver-backed research instruments. No policy code in this module.

Remote observations compare three hydraulic epochs with a healthy reference,
equivalent to a stored commissioning trace. The raw traces never cross the
measurement boundary. Field checks are separate, isolated physical tests.
"""

from functools import lru_cache
import numpy as np
from common import DATA
from city_map import arrays
from city_rain import branches
from city_water import Grid
from storage_wave import solve

TICKS = (60, 180, 360)


def water_trace(level, coords, load=100.0, diam=None):
    """Same fixed public taps in the two states. Never use private branch
    pressure or the EPANET emitter label as the reading at a public station.
    """
    g = Grid((level, coords, [load], None))
    if diam is not None:
        g.net = dict(g.net, diameter=np.rint(g.net["diameter"] * diam).clip(50).astype(int))
    d = g.net
    error = []
    trace = []
    with g:
        for t in (0, 15, 30):
            states = []
            for severity in (np.zeros_like(level), level):
                m, _, flow, _ = g.solve(t, severity)
                pressure = g.get(g.j, 11)
                head = (pressure[d["a"]] + pressure[d["b"]]) * 0.5
                states.append(np.stack([head, flow], axis=1))
                error.append(m["error"] * 100)
            trace.append(np.stack(states, axis=1))
    return np.asarray(trace, "f4"), dict(
        engine="EPANET 2.2", maxError=max(error), ok=max(error) < 0.1, epochs=3
    )


@lru_cache(maxsize=1)
def clear_trace():
    with np.load(DATA / "adaptive/drain-reference.npz", allow_pickle=False) as f:
        assert tuple(f["times"]) == TICKS
        raw = f["samples"]
    raw.flags.writeable = False
    return raw


def constant_challenge(level, coords, scale=None, reference=None):
    """Controlled uniform ramp. The selected weather is measured separately
    by sparse gauges and drives the geographic forecast and particle filter.
    Components have no connecting boundaries. Reuse a healthy response for
    untouched components only. All affected components are solved in full.
    """
    d = arrays("drain")
    if reference is None:
        reference = clear_trace()
    trace = np.repeat(reference[:, :, None, :], 2, axis=2)
    ids = np.flatnonzero(level)
    comp = d["component"][d["a"]]
    labels = np.unique(comp[ids])
    present = comp == (-1)
    if len(labels):
        present = np.isin(comp, labels)
    active = np.flatnonzero(present)
    errors = []
    passes = []
    refines = 0
    if len(labels):
        # The complete recorded closed cycle can share a deck with one
        # disconnected open component. No flow between them is introduced.
        sealed = np.setdiff1d(labels, np.unique(d["component"][d["sink"]]))
        if len(sealed) == len(labels):
            labels = np.union1d(labels, [d["component"][d["a"][0]]])
        r = np.full(len(level), 90.0)
        world = (level, coords, r, r)
        net = branches(d, *world)
        for dt in (0.5, 0.25, 0.125, 0.0625):
            info, raw = solve(
                world,
                components=labels,
                prepared=net,
                step=dt,
                scale=scale,
                stop=TICKS[-1],
                stamps=TICKS,
                sample=active,
                integrate=False,
            )
            if info["ok"]:
                break
            refines += 1
        # If a finer step or a different physical diameter is used, recompute
        # the healthy trace with the same geometry and time grid. This avoids a
        # spurious component-membership signal from discretisation differences.
        if dt != 0.5 or scale is not None:
            base, ref = solve(
                (level * 0, coords, r, r),
                components=labels,
                prepared=net,
                step=dt,
                scale=scale,
                stop=TICKS[-1],
                stamps=TICKS,
                sample=active,
                integrate=False,
            )
            errors.append(abs(base["error"]))
            passes.append(base["ok"])
            trace[:, active, 0, :] = ref
        errors.append(abs(info["error"]))
        passes.append(info["ok"])
        trace[:, active, 1, :] = raw
    return trace, dict(
        engine="SWMM 5.2.4 storage",
        ok=all(passes),
        maxError=max(errors, default=0.0),
        refinements=refines,
        epochs=3,
    )


def physical(mode, levels, coords, band, seed=None):
    # Random errors in the hidden pipe diameters are not supplied to the AI.
    rng = np.random.default_rng(seed)
    diam = rng.lognormal(-0.5 * 0.025**2, 0.025, len(levels)).clip(0.90, 1.10)
    if mode == "supply":
        return water_trace(levels, coords, band, diam)
    return constant_challenge(levels, coords, diam)
