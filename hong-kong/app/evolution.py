"""Two-hour, observation-only local scenarios.

Condition on confirmed sites. Rebuild a severity filter from the independent
field bursts once, never from a classifier or a previously updated posterior.
Resolve the city for 30 min elsewhere. This module uses its inferred boundary
conditions for parallel local control volumes, not a 120 min city replay.
"""

from dataclasses import dataclass
import numpy as np
from city_map import arrays
from city_meter import design, direct
from protocol import LOCAL_SIGMA

PARTICLES = 500
TIMES = (0, 5, 10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120)
SEED = 721696102


def systematic(weights, u):
    if weights.ndim != 1 or len(weights) < 1 or not 0 <= u < 1 or (weights < 0).any():
        raise ValueError("Invalid particle weights")
    cdf = np.cumsum(weights)
    if not np.isfinite(cdf[-1]) or cdf[-1] <= 0:
        raise ValueError("Empty filter")
    cdf /= cdf[-1]
    return np.searchsorted(cdf, (np.arange(len(weights)) + u) / len(weights), side="right")


class ParticleFilter:
    """Stratified prior on 1..100%, conditional on a confirmed location.
    A small calibration offset is shared by the three readings in a burst.
    Repeated observations update weights in log space. The same data are
    never multiplied by the network diagnosis posterior.
    """

    def __init__(self, mode, i, sparse, seed=SEED):
        self.index = i
        self.rng = np.random.default_rng([seed, int(mode == "drain"), i, 4708])
        self.level = np.tile(np.arange(1.0, 101.0), PARTICLES // 100)
        self.offset = self.rng.normal(0.0, 0.06, PARTICLES)
        self.logw = np.zeros(PARTICLES)
        self.updates = 0
        self.resamples = 0
        self.sparse = sparse
        if sparse:
            from sparse_observer import Confirmation, W

            self.sensor = Confirmation(mode, i)
            self.white = W
        else:
            self.scale = design(mode)[2][i]

    def observe(self, reading):
        y = np.asarray(reading, float)
        if y.shape != (3,) or not np.isfinite(y).all():
            raise ValueError("Invalid local measurement")
        if self.updates:
            # Ageing during repeated use is a sensitivity assumption. Do not
            # fabricate future observations and assimilate them as measurements.
            self.offset += self.rng.normal(0.0, 0.025, PARTICLES)
        if self.sparse:
            z = self.white @ (y / self.sensor.base - self.sensor.reference)
            diff = z - self.sensor.prediction[self.level.astype(int)]
        else:
            diff = (y - direct(self.scale, self.level)) / LOCAL_SIGMA
        err = diff - self.offset[:, None]
        self.logw -= 0.5 * np.sum(err**2, axis=1)
        self.logw -= self.logw.max()
        q = np.exp(self.logw)
        self.weights = q / q.sum()
        self.ess = 1.0 / float(self.weights @ self.weights)
        self.updates += 1
        if self.ess < PARTICLES * 0.40:
            self.resample()

    def resample(self):
        ix = systematic(self.weights, self.rng.random())
        self.level = self.level[ix]
        self.offset = self.offset[ix]
        self.logw.fill(0.0)
        self.weights = np.full(PARTICLES, 1.0 / PARTICLES)
        self.resamples += 1

    def sample(self):
        if not self.updates:
            raise ValueError("Direct verification required")
        ix = systematic(self.weights, self.rng.random())
        return self.level[self.rng.permutation(ix)]


def assimilate(mode, report, ids):
    lookup = {int(i): ParticleFilter(mode, int(i), report.get("profile") == "sparse") for i in ids}
    for h in report["history"]:
        i = h["site"]
        if i in lookup:
            lookup[i].observe(h["reading"])
    return np.stack([f.sample() for f in lookup.values()]), [
        dict(i=i, updates=f.updates, ess=round(f.ess, 2), resamples=f.resamples)
        for i, f in lookup.items()
    ]


def interventions(actions, ids):
    # Each action acts on its own hypothetical state. Zero is the time origin.
    response = []
    for name, a in actions.items():
        if name == "wait":
            continue
        touched = set(a["work"])
        heavy = set(a.get("heavy", []))
        reduction = [
            0
            if i not in touched
            else 56
            if name == "jet"
            else 60
            if name == "clamp" or (name == "mixed" and i not in heavy)
            else 100
            for i in ids
        ]
        response.append(
            (
                name,
                int(a["delay"]),
                np.asarray(reduction)[:, None],
                int(a.get("pumpDelay", 999)),
                np.isin(ids, a.get("pumps", []))[:, None],
            )
        )
    return response


@dataclass
class DrainBoundary:
    capacity: np.ndarray
    alternate: np.ndarray
    shaft: np.ndarray
    area: np.ndarray
    forcing: np.ndarray
    upstream: np.ndarray
    initial: np.ndarray
    depth: np.ndarray
    connected: np.ndarray


def drain_boundary(world, frames, ids):
    """Hold neighbouring branches at the inferred base solution. A branch
    connected at a map pin is its own inlet. Each local scenario has its own
    control volume. Volumes at co-located inlets must not be added together.
    """
    from city_rain import branches, available

    net = branches(arrays("drain"), *world)
    link = net["links"][ids]
    intake = net["a"][link]
    known = available(net, world[0])
    all_out = np.bincount(net["a"], weights=known, minlength=net["m"])
    alternate = np.maximum(0.0, all_out[intake] - known[link])
    public = arrays("drain")
    arrive = np.empty((31, len(ids)))
    # For an off-line service lateral, the public host's flow is unavailable
    # in the map frame. Drop that entry rather than redirecting it as a host.
    values = frames[:, 1, :].copy()
    values[:, net["extra"]] = 0
    for t, v in enumerate(values):
        q = np.bincount(public["b"], weights=np.maximum(v, 0), minlength=net["m"])
        if len(net["extra"]):
            np.add.at(q, public["a"][net["extra"]], frames[t, 1, net["extra"]])
        arrive[t] = q[intake]
    # Approximate ponding area and local storage from the inferred catchment.
    area = np.clip(0.065 * net["area"][intake], 25.0, 760.0)
    shaft = net["shaft"][intake]
    fill = np.clip(frames[0, 0, ids], 0, 1)
    return DrainBoundary(
        net["cap"][link],
        alternate,
        shaft,
        area,
        net["rate"][intake],
        arrive,
        fill * shaft,
        np.maximum(0.0, frames[0, 3, ids]),
        net["effective"][intake],
    )


def band(arr):
    return np.moveaxis(np.quantile(arr, [0.05, 0.5, 0.95], axis=-1), 0, -1)


def route(pool, pond, flow, capacity, shaft, area, pump, dt=60.0):
    """Mass-conserving local compartment. Water exported from the control
    volume is counted independently from any cross-boundary exchange.
    """
    volume = pool + flow * dt
    passed = np.minimum(volume, dt * capacity)
    excess = np.maximum(0.0, volume - passed - shaft)
    retained = volume - passed - excess
    wet = pond + excess
    pumped = np.minimum(wet, pump * dt)
    wet -= pumped
    loss = np.minimum(wet, area * dt * 3.6e-7)
    wet -= loss
    # Linear surface export to neighbouring terrain.
    spread = wet * (-np.expm1(-dt / 480.0))
    return retained, wet - spread, excess, passed + pumped + loss + spread


def exchange_schedule(b, ids, world, frames, actions, alternatives=None):
    """Infer lateral inputs/exports by replaying each public city scenario
    under nominal conditions. Apply that volume boundary to the ensemble
    before updating its local pond. After 30 min persist the last reference
    head, never inject a future observation. Equal conditions reproduce the
    city reference. Perturbed paths can exceed or fall below that boundary.
    """
    weather = np.maximum(0.0, b.forcing - 1.2) * b.connected / 3600000.0
    order = list(actions)
    exchange = np.zeros((121, len(order), len(ids)))
    for k, name in enumerate(order):
        action = actions[name]
        expected = frames if alternatives is None else alternatives[name]
        depth = np.maximum(0.0, expected[:, 3, ids].astype(float))
        desired = depth * b.area
        reservoir = b.initial.copy()
        raw = world[0][ids]
        after = np.array(action["after"])[ids]
        pumping = np.isin(ids, action.get("pumps", [])) * 0.045
        for t in range(1, 121):
            # A public scenario may use the no-action boundary only, e.g.
            # a lightweight validation that has no action-specific map.
            referenceOnly = alternatives is None or name == "wait"
            level = raw if referenceOnly or t < action["delay"] else after
            capacity = b.capacity * (1.0 - 0.01 * level) + b.alternate
            pump = 0.0 if referenceOnly or t < action.get("pumpDelay", 999) else pumping
            reservoir, pond, _, _ = route(
                reservoir,
                desired[min(t - 1, 30)],
                weather + b.upstream[min(t, 30)],
                capacity,
                b.shaft,
                b.area,
                pump,
            )
            exchange[t, k] = desired[min(t, 30)] - pond
    return exchange[:, :, :, None]


def ensemble(mode, ids, start, world, frames, actions, *, seed=SEED, raw=False, alternatives=None):
    """Matched random paths across all interventions. Shape: plan, site,
    particle. Durations 1..120 are minutes after the field inspection.
    """
    is_rain = mode == "drain"
    scenarios = list(actions)
    if not scenarios or scenarios[0] != "wait":
        raise ValueError("Reference must come first")
    works = interventions(actions, ids)
    n, p = start.shape
    shape = (n, p)
    rng = np.random.default_rng([seed, 9494, int(is_rain)])
    severity = np.broadcast_to(start, (len(actions), n, p)).copy()
    totals = np.zeros_like(severity)
    records = []
    balance = 0.0
    effect = rng.beta(16.0, 1.6, shape)
    residual = (rng.random(shape) < 0.14) * rng.uniform(0.015, 0.16, shape)
    drift = np.zeros(shape)
    if is_rain:
        b = drain_boundary(world, frames, ids)
        exchange = exchange_schedule(b, ids, world, frames, actions, alternatives)
        area = b.area[:, None]
        shaft = b.shaft[:, None]
        pool = np.broadcast_to(b.initial[:, None], severity.shape).copy()
        pond = np.broadcast_to((b.depth * b.area)[:, None], severity.shape).copy()
        initial = pool + pond
        supplied = np.zeros_like(severity)
        sent = np.zeros_like(severity)
        debris = rng.lognormal(-0.11, 0.48, shape)
        flush = rng.uniform(0.025, 0.15, shape)
        degraded = rng.uniform(0.00045, 0.0024, shape)
        fail = rng.exponential(1600.0, shape)
        pumps = np.zeros_like(severity)
        pump_active = np.zeros((len(actions), n, 1), bool)
    else:
        emiss = arrays("supply")["emitter"][ids, None]
        pressure = np.maximum(0.0, frames[:, 0, ids]).astype(float)
        growth = rng.lognormal(-6.28, 0.46, shape)

    def record(t, impact):
        if t in TIMES:
            values = np.stack([severity, impact, totals], axis=0)
            records.append(values.copy() if raw else band(values))

    def loss(t):
        # Public EPANET pressures anchor each local emitter. Beyond the map
        # horizon the last boundary persists with gradually increasing error.
        head = pressure[min(t, 30), :, None] * np.exp(0.035 * drift)
        return severity * emiss * np.sqrt(head)

    record(0, 100 * pond / area if is_rain else loss(0))
    for t in range(1, 121):
        drift = 0.97 * drift + 0.205 * rng.normal(size=shape)
        if is_rain:
            rate = b.forcing[:, None]
            # Common bias plus local innovations. A dry forecast stays dry.
            rain = np.clip(rate * np.exp(0.23 * drift - 0.02645), 0.0, 240.0)
            strength = rain / 90.0
            wetting = np.maximum(rain - 1.2, 0.0) * b.connected[:, None] / 3600000.0
            upstream = b.upstream[min(t, 30), :, None] * np.clip(1.0 + 0.20 * drift, 0.35, 1.75)
            inflow = wetting + upstream
            deposition = (0.011 + 0.142 * strength) * debris * np.maximum(0.0, 1.0 - severity * 0.01)
            scour = flush * strength**1.65 * (severity * 0.01)
            events = (rng.random(shape) < 0.0025 * strength) * rng.uniform(1.0, 5.0, shape)
            change = deposition - scour - events + 0.065 * np.sqrt(strength) * rng.normal(size=shape)
            severity = np.clip(severity + change, 0.0, 100.0)
        else:
            before = loss(t - 1)
            fracture = (rng.random(shape) < 0.0008) * rng.uniform(0.005, 0.12, shape)
            severity = np.clip(
                severity * (1.0 + growth + fracture + 0.0024 * rng.normal(size=shape)), 0.0, 100.0
            )
        for k, (_, delay, removal, pdelay, selected) in enumerate(works, 1):
            if t == delay:
                reduced = np.where(removal == 100, severity[k] * (1.0 - residual), removal * effect)
                severity[k] = np.maximum(0.0, severity[k] - reduced)
            if is_rain and t == pdelay:
                pump_active[k] = selected
        if is_rain:
            pumps[:] = pump_active * (0.045 * np.exp(-degraded * t) * (t < fail))
            capacity = b.capacity[:, None] * (1.0 - 0.01 * severity) + b.alternate[:, None]
            pool, pond, spill, out = route(pool, pond, inflow, capacity, shaft, area, pumps)
            totals += spill
            # Charge every imported litre. Clamp exports by actual available
            # water on each path. No direct replacement of simulated depths.
            imported = np.maximum(exchange[t], 0.0)
            exported = np.minimum(pond, np.maximum(-exchange[t], 0.0))
            pond += imported - exported
            supplied += inflow * 60 + imported
            sent += out + exported
            err = np.max(
                np.abs(initial + supplied - sent - pool - pond) / np.maximum(1.0, initial + supplied)
            )
            balance = max(balance, float(err))
            record(t, 100 * pond / area)
        else:
            after = loss(t)
            totals += 0.03 * (before + after)
            record(t, after)
    result = np.stack(records, axis=0)
    if (
        not np.isfinite(result).all()
        or result.min() < -1e-8
        or not np.isfinite(balance)
        or balance > 1e-8
    ):
        raise ArithmeticError("Invalid local water balance")
    return result, balance


def forecast(mode, report, world, frames, actions, alternatives=None):
    if report.get("pending") or report.get("status") not in ("located", "partial"):
        return None
    ids = np.asarray(sorted(set(report["points"])), int)
    if not len(ids):
        return None
    start, filters = assimilate(mode, report, ids)
    table, balance = ensemble(mode, ids, start, world, frames, actions, alternatives=alternatives)
    plans = {}
    # site × time × [5th, median, 95th percentile]
    for k, name in enumerate(actions):
        plans[name] = {
            metric: np.swapaxes(table[:, j, k], 0, 1).round(4).tolist()
            for j, metric in enumerate(("severity", "impact", "volume"))
        }
    return dict(
        version=2,
        surfaceBoundary="inferred city exchange" if mode == "drain" else None,
        scope="conditional-local",
        times=list(TIMES),
        quantiles=[0.05, 0.50, 0.95],
        filters=filters,
        sites=ids.tolist(),
        particles=PARTICLES,
        impactUnit="cm" if mode == "drain" else "L/s",
        volumeUnit="m³",
        plans=plans,
        relativeBalance=balance if mode == "drain" else None,
        limited=report["status"] == "partial",
    )
