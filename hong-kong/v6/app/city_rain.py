"""District-wide dynamic storage routing and a 5 m conservative surface.

All published components, including parallel paths and cycles, participate in
the same simulation clock. This quick district forecast is not a dynamic-wave
or real-time municipal warning. See city_wave for separate SWMM checks.
"""

import numpy as np
from city_map import arrays, X, Y, W, H, cell, lateral
from city_native import lib

from city_surface import WARM, END, PERIOD, run, Replay

BRANCH = 12.0


def inlets(net, rain):
    m = len(net["node"])
    a = net["a"]
    return np.bincount(a, weights=rain, minlength=m) / np.maximum(1, np.bincount(a, minlength=m))


def branches(d, levels, coords, env, local):
    """Any off-network click contributes a distinct hydraulic branch.
    Reassign each 5 m cell to at most one inlet. Unserved land can become
    connected, while existing roofs, streets and grass are never double billed.
    """
    m = len(d["node"])
    n = len(d["a"])
    site = np.flatnonzero(levels)
    offsets = {int(i): lateral("drain", i, coords[i])[0] for i in site}
    attach = np.array([i for i in offsets if offsets[i] > BRANCH], int)
    k = len(attach)
    area = np.r_[d["area"], np.zeros(k)]
    effective = np.r_[d["area"] * d["imperv"], np.zeros(k)]
    rates = np.r_[inlets(d, env), local[attach]]
    positions = np.r_[d["src"], np.array([cell(coords[i]) for i in attach], dtype="i")]
    if k:
        previous = arrays("basins")["basin"]
        flags = arrays("terrain")["flags"]
        candidates = {}
        for ix, i in enumerate(attach):
            x, y = coords[i]
            col = int(round((x - X) / 5))
            row = int(round((Y - y) / 5))
            j, u = np.mgrid[max(1, row - 8) : min(H - 1, row + 9), max(1, col - 8) : min(W - 1, col + 9)]
            r2 = (X + 5 * u - x) ** 2 + (Y - 5 * j - y) ** 2
            mask = (r2 <= 32**2) & (flags[j, u] & 4 == 0)
            for p, dist in zip((j[mask] * W + u[mask]).tolist(), r2[mask].tolist()):
                if p not in candidates or dist < candidates[p][0]:
                    candidates[p] = (dist, ix)
        if candidates:
            flat = np.array(list(candidates), int)
            orig = previous.ravel()[flat].astype(int)
            valid = orig >= 0
            to = m + np.fromiter((v[1] for v in candidates.values()), int)
            wet = 25 * (0.45 + 0.48 * ((flags.ravel()[flat] & 3) > 0))
            np.add.at(area, orig[valid], -25.0)
            np.add.at(effective, orig[valid], -wet[valid])
            np.add.at(area, to, 25.0)
            np.add.at(effective, to, wet)
            if area.min() < 0 or effective.min() < -0.0001:
                raise RuntimeError("Catchment assigned twice")
    distances = np.array([offsets[i] for i in attach])
    # Hypothetical 225 mm service, grade of 0.4%, roughness 0.013.
    section = 0.225**2 * np.pi / 4
    servicecap = section * (0.225 / 4) ** (2 / 3) * np.sqrt(0.004) / 0.013
    physical = np.arange(n, dtype="i")
    physical[attach] = np.arange(n, n + k)
    aa = np.r_[d["a"], np.arange(m, m + k, dtype="i")]
    bb = np.r_[d["b"], d["a"][attach]]
    shaft = np.r_[np.clip(d["top"] - d["inv"], 0.27, 12) * 1.35, np.full(k, 1.25)]
    # Known reaches retain their surveyed direction and full-rate geometry.
    return dict(
        a=aa,
        b=bb,
        component=np.r_[d["component"], d["component"][d["a"][attach]]],
        n=n + k,
        m=m + k,
        src=positions,
        sink=np.r_[d["sink"].astype("u1"), np.zeros(k, "u1")],
        points=site,
        area=area,
        rate=rates,
        added=float(area.sum() - d["area"].sum()),
        effective=effective.clip(0),
        shaft=shaft,
        links=physical,
        extra=attach,
        offsets=offsets,
        sources=aa[physical],
        storage=np.r_[d["gross"], section * distances],
        cap=np.r_[d["cap"], np.full(k, servicecap)],
        tau=110.0 + np.sqrt(area) * 0.65,
    )


def available(net, level):
    capacity = net["cap"].copy()
    capacity[net["links"]] *= 1.0 - np.clip(level, 0, 100) * 0.01
    return capacity


def simulate(net, level, action):
    """Every source, outlet and storage term is included in the volume budget."""
    m, n = net["m"], net["n"]
    lag = WARM + 60 * int(action["delay"]) if action.get("work") else END + 60
    runoff = (net["rate"] - 1.2).clip(0) * net["effective"] / 3600000
    spill = np.zeros((END // PERIOD, m))
    state = np.empty((31, 3, n), "f")
    ledger = np.empty((31, 4))
    peak = np.zeros(m)
    stored = np.empty(n)
    left = available(net, level)
    right = available(net, action.get("after", level))
    assert m == len(net["shaft"]) == len(net["sink"]) == len(runoff) == len(net["tau"])
    assert (
        n
        == len(net["a"])
        == len(net["b"])
        == len(net["storage"])
        == len(net["cap"])
        == len(left)
        == len(right)
    )
    code = lib().route(
        m,
        n,
        lag,
        net["a"],
        net["b"],
        net["sink"],
        runoff,
        np.exp(-2.0 / net["tau"]),
        net["shaft"],
        net["storage"],
        net["cap"],
        left,
        right,
        spill,
        state,
        ledger,
        peak,
        stored,
    )
    if code:
        raise RuntimeError("Network routing failed " + str(code))
    return spill, state, ledger, check_balance(ledger)


def check_balance(ledger):
    error = np.max(np.abs(ledger[:, 0] - ledger[:, 1:].sum(1)) / np.maximum(1.0, ledger[:, 0]))
    if not np.isfinite(error) or error > 1e-6:
        raise RuntimeError("Water budget imbalance")
    return float(error)


def surface(net, action, spill, states, ledger, err, render=True, reuse=None, progress=None):
    """Exchange exact spill volumes every ten seconds across the common terrain."""
    pos = net["src"]
    pumps = np.asarray([pos[net["sources"][i]] for i in action.get("pumps", [])], dtype="i")
    start = WARM + 60 * action.get("pumpDelay", 999)
    archive = None
    if progress:
        progress("surface")
    if render and reuse is not None:
        if reuse.replay is not None:
            archive = reuse.replay.solve(spill, pumps, start, progress=progress)
        elif not action.get("work") and not len(pumps):
            archive = run(pos, spill, pumps, start, pos, trace=True, progress=progress)
            reuse.replay = Replay(pos, spill, archive)
    if archive is None:
        archive = run(pos, spill, pumps, start, pos, render=render, progress=progress)
    if progress:
        progress("combine", 30)
    frames = []
    surfaces = archive.wet
    indices = net["links"]
    active = np.empty((31, 4, len(indices)), dtype="f")
    if np.array_equal(indices, np.arange(len(indices))):
        active[:, :3] = states
    else:
        active[:, :3] = states[:, :, indices]
    active[:, 3] = archive.depths[:, net["sources"]]
    gap = 0.0
    for t, metrics in enumerate(archive.table):
        held, depth, road, deep, soil, bound, pumped, added, running, street = metrics[:10].tolist()
        supply, output, stored, vol = ledger[t].tolist()
        difference = abs(added - soil - bound - pumped - held) + abs(added - vol)
        gap = max(gap, difference / max(added, 1))
        bucket = spill[(WARM + t * 60) // PERIOD - 1]
        frames.append(
            dict(
                t=t,
                depth=round(depth * 100, 2),
                siteDepth=round(float(active[t, 3, net["points"]].max(initial=0)) * 100, 2),
                road=int(road),
                deep=int(deep),
                volume=round(vol, 4),
                held=round(held, 3),
                wet=len(surfaces[t]) * 25 if render else int(metrics[10]) * 25,
                street=round(street * 100, 2),
                pumped=round(pumped, 3),
                incoming=round(supply, 3),
                outlet=round(output, 3),
                stored=round(stored, 3),
                infiltration=round(soil, 4),
                boundary=round(bound, 4),
                flooding=int(np.count_nonzero(bucket > 0)),
            )
        )
    if not np.isfinite(gap) or gap > 1e-6:
        raise RuntimeError("Surface mass imbalance")
    last = frames[-1]
    return dict(
        frames=frames,
        arrays=active,
        surface=surfaces,
        metrics=dict(
            volume=last["volume"],
            waterHeld=last["held"],
            maxDepth=round(running * 100, 2),
            finalDepth=last["depth"],
            road=max(f["road"] for f in frames),
            wet=max(f["wet"] for f in frames),
            street=max(f["street"] for f in frames),
            pumped=last["pumped"],
            areaAdded=net["added"],
            error=max(gap, err),
            networkError=err,
            surfaceError=gap,
            local=round(float(spill[:, np.unique(net["sources"][net["points"]])].sum()), 3),
            localPeak=round(float(active[:, 3, net["points"]].max(initial=0)) * 100, 2),
        ),
    )


class Basin:
    def __init__(self, world):
        self.level, self.coords, env, local = world
        self.net = branches(arrays("drain"), self.level, self.coords, env, local)
        self.existing = None
        self.routing = None
        self.replay = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.existing = None
        self.routing = None
        self.replay = None

    def run(self, action, render=True, *, progress=None):
        key = (
            bool(action.get("work")),
            action.get("delay", 0),
            np.asarray(action.get("after", self.level)).tobytes(),
        )
        if self.existing is None or self.existing[0] != key:
            self.existing = None
            scheduled = action.get("work") and "after" in action
            outcome = self.routing.solve(action) if scheduled and self.routing else None
            if outcome is None:
                outcome = simulate(self.net, self.level, action)
            if not action.get("work") and render and self.routing is None:
                self.routing = LocalRouting(self.net, self.level, outcome)
            self.existing = (key, outcome)
        return surface(self.net, action, *self.existing[1], render=render, reuse=self, progress=progress)


class LocalRouting:
    """Reuse a reference solution outside hydraulically independent components.

    No geographical bounds are imposed. Include every reach and node of any
    component with a changed inlet, including assumed off-network laterals.
    The ground surface is shared and its own dynamic support is checked separately.
    """

    def __init__(self, net, level, baseline):
        self.net = net
        self.base = baseline
        self.initial = np.zeros(net["n"])
        self.initial[net["links"]] = level
        self.components = None

    def select(self, components):
        net = self.net
        self.components = components
        mask = np.isin(net["component"], components)
        if mask.sum() > 0.30 * net["m"] or not mask.any():
            self.sub = None
            return
        self.nodes = np.flatnonzero(mask)
        links = mask[net["a"]]
        if not np.array_equal(links, mask[net["b"]]):
            raise ValueError("Component cut through a conduit")
        self.edges = np.flatnonzero(links)
        local = np.full(net["m"], -1, "i")
        local[mask] = np.arange(len(self.nodes), dtype="i")
        part = {k: net[k][mask] for k in ("rate", "effective", "tau", "shaft", "sink")}
        for k in ("storage", "cap"):
            part[k] = net[k][links]
        for k in ("a", "b"):
            part[k] = local[net[k][links]]
        part.update(m=len(self.nodes), n=len(self.edges), links=np.arange(len(self.edges), dtype="i"))
        self.sub = part
        self.before = self.initial[links]
        cut, state, ledger, _ = simulate(part, self.before, {})
        # Verify the original values locally before accepting this subset.
        if not (
            np.array_equal(cut, self.base[0][:, self.nodes])
            and np.array_equal(state, self.base[1][:, :, self.edges])
        ):
            self.sub = None
            return
        self.partialLedger = ledger

    def solve(self, action):
        net = self.net
        after = np.zeros(net["n"])
        after[net["links"]] = action["after"]
        changed = np.flatnonzero(after != self.initial)
        if not len(changed):
            return self.base
        components = np.unique(net["component"][net["a"][changed]])
        if not np.array_equal(components, self.components):
            self.select(components)
        if self.sub is None:
            return None
        branch = dict(action, after=after[self.edges])
        local, fresh, ledger, _ = simulate(self.sub, self.before, branch)
        # Four additive volumes per frame on the shared clock.
        merged = self.base[2] + (ledger - self.partialLedger)
        err = check_balance(merged)
        spill = self.base[0].copy()
        spill[:, self.nodes] = local
        state = self.base[1].copy()
        state[:, :, self.edges] = fresh
        return spill, state, merged, err
