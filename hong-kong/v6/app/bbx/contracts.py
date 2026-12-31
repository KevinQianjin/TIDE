"""Frozen contracts for BLACK BOX. Owner: integrator (deepseek).

Change these only through an ADR (docs/adr/) that the integrator lands first.

The system is three things:
    WorldSpec   -- the judge's hidden world (the secret)
    Probe       -- an allowed action (launch the ball)
    Observation -- what the sensors return

The inference path (belief, selectors, identify, advisor) never receives the hidden
WorldSpec. Its only channel is Observation. The one place a hidden WorldSpec is passed
around is the judge side of bbx/loop.py and the reveal view.

Encoding rules (these are the contract; every module uses them):
    * y grows downward. Top edge y=0 is where probes enter; bottom edge y=height is the exit.
    * Probe.angle is degrees from straight down, positive to the right.
      launch velocity = (speed * sin(angle), speed * cos(angle)).
    * Observation vector = [exit_x, exit_speed, flight_time]; a timeout is encoded as
      exit_x = -1.0, exit_speed = 0.0, flight_time = time of the last step.
    * Noiseless predictions (the predictor array) use the same 3-vector encoding and
      no timeout => exit_x >= 0.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field, replace
from typing import Any, Literal, Protocol, Sequence, runtime_checkable

import numpy as np

FeatureKind = Literal["peg", "wall", "friction"]
VEC_FIELDS = ("exit_x", "exit_speed", "flight_time")


# --------------------------------------------------------------------------- board
@dataclass(frozen=True)
class Board:
    """Geometry of the box. The interior is a cols x rows lattice of feature slots."""

    width: float = 12.0
    height: float = 8.0
    cols: int = 4
    rows: int = 3
    margin: float = 0.0  # inset of the slot lattice from the board edge

    @property
    def n_slots(self) -> int:
        return self.cols * self.rows

    def slot_center(self, slot: int) -> tuple[float, float]:
        """Centre (x, y) of a slot. Slots are row-major: slot = row * cols + col."""
        if not 0 <= slot < self.n_slots:
            raise IndexError(f"slot {slot} outside 0..{self.n_slots - 1}")
        row, col = divmod(slot, self.cols)
        cw = (self.width - 2 * self.margin) / self.cols
        ch = (self.height - 2 * self.margin) / self.rows
        return (self.margin + (col + 0.5) * cw, self.margin + (row + 0.5) * ch)

    def slot_of(self, x: float, y: float) -> int | None:
        """Slot containing the point, or None if outside the lattice."""
        if not (self.margin <= x <= self.width - self.margin and self.margin <= y <= self.height - self.margin):
            return None
        cw = (self.width - 2 * self.margin) / self.cols
        ch = (self.height - 2 * self.margin) / self.rows
        col = int((x - self.margin) / cw)
        row = int((y - self.margin) / ch)
        if 0 <= row < self.rows and 0 <= col < self.cols:
            return row * self.cols + col
        return None

    def exit_bin(self, exit_x: float, n_bins: int = 6) -> int:
        """Display bin for an exit position. Bins are not part of the observation."""
        if exit_x < 0:
            return -1
        return int(min(n_bins - 1, max(0, math.floor(exit_x / self.width * n_bins))))


# --------------------------------------------------------------------------- world
@dataclass(frozen=True)
class Feature:
    """One hidden object. param is kind-specific: peg radius, wall half-size, friction mu."""

    kind: FeatureKind
    slot: int
    param: float = 0.0

    def __post_init__(self) -> None:
        if self.kind not in ("peg", "wall", "friction"):
            raise ValueError(f"unknown feature kind {self.kind!r}")
        if self.slot < 0:
            raise ValueError("slot must be >= 0")


@dataclass(frozen=True)
class WorldSpec:
    """A complete hidden world: the list of features, nothing else."""

    features: tuple[Feature, ...] = ()
    label: str = ""

    def canonical(self) -> "WorldSpec":
        """Same world, features in a deterministic order (slot, kind, param)."""
        return replace(self, features=tuple(sorted(self.features, key=lambda f: (f.slot, f.kind, f.param))))

    def to_dict(self) -> dict[str, Any]:
        return {"features": [asdict(f) for f in self.features], "label": self.label}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "WorldSpec":
        return cls(features=tuple(Feature(**f) for f in d["features"]), label=d.get("label", ""))


# --------------------------------------------------------------------------- probe
@dataclass(frozen=True)
class Probe:
    """One allowed action: launch the ball through an entry at an angle and speed."""

    entry: int
    angle: float  # degrees from straight down, + to the right
    speed: float

    def launch_velocity(self) -> tuple[float, float]:
        rad = math.radians(self.angle)
        return (self.speed * math.sin(rad), self.speed * math.cos(rad))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Probe":
        return cls(entry=int(d["entry"]), angle=float(d["angle"]), speed=float(d["speed"]))


@dataclass(frozen=True)
class ProbeSpace:
    """The full set of allowed probes. This defines what the judge can ask and what the
    agent may do; enlarging it enlarges the experiment design space (R-12, R-19)."""

    n_entries: int = 3
    angles: tuple[float, ...] = (-30.0, 0.0, 30.0)
    speeds: tuple[float, ...] = (2.0, 3.0, 4.0)

    def probes(self) -> tuple[Probe, ...]:
        return tuple(
            Probe(entry=e, angle=a, speed=s)
            for e in range(self.n_entries)
            for a in self.angles
            for s in self.speeds
        )

    def __len__(self) -> int:
        return self.n_entries * len(self.angles) * len(self.speeds)

    def index(self, probe: Probe) -> int:
        return list(self.probes()).index(probe)

    def entry_x(self, board: Board, entry: int) -> float:
        """x position of an entry on the top edge."""
        if not 0 <= entry < self.n_entries:
            raise IndexError(f"entry {entry} outside 0..{self.n_entries - 1}")
        return board.width * (entry + 0.5) / self.n_entries


# ----------------------------------------------------------------------- observation
@dataclass(frozen=True)
class Observation:
    """What the sensors return. This is the ONLY thing the agent ever sees."""

    exit_x: float
    exit_speed: float
    flight_time: float
    timeout: bool = False

    def vector(self) -> np.ndarray:
        """3-vector in the frozen encoding (timeout => exit_x = -1, exit_speed = 0)."""
        if self.timeout:
            return np.array([-1.0, 0.0, float(self.flight_time)], dtype=np.float64)
        return np.array([float(self.exit_x), float(self.exit_speed), float(self.flight_time)], dtype=np.float64)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Observation":
        return cls(**d)


@dataclass(frozen=True)
class SensorConfig:
    """Sensor noise + which channels are observed. Shared by the judge and the likelihood."""

    sigma_x: float = 0.05
    sigma_speed: float = 0.05
    sigma_time: float = 0.03
    observe: tuple[bool, bool, bool] = (True, True, True)

    def sigma(self) -> np.ndarray:
        return np.array([self.sigma_x, self.sigma_speed, self.sigma_time], dtype=np.float64)

    def mask(self) -> np.ndarray:
        return np.array(self.observe, dtype=bool)

    def corrupt(self, obs: Observation, board: Board, rng: np.random.Generator) -> Observation:
        """Add sensor noise to the observed channels. Timeouts pass through unchanged."""
        if obs.timeout:
            return obs
        noise = rng.normal(0.0, self.sigma()) * self.mask()
        x = float(np.clip(obs.exit_x + noise[0], 0.0, board.width))
        sp = float(max(0.0, obs.exit_speed + noise[1]))
        t = float(max(1e-6, obs.flight_time + noise[2]))
        return Observation(exit_x=x, exit_speed=sp, flight_time=t, timeout=False)


# --------------------------------------------------------------------- trace objects
@dataclass(frozen=True)
class Selection:
    """What a selector returns: the probe it chose and why (shown in the UI)."""

    probe: Probe
    rationale: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class StepRecord:
    step: int
    probe: Probe
    observation: Observation
    selector: str
    rationale: dict[str, Any] = field(default_factory=dict)
    entropy_after: float = float("nan")


@dataclass(frozen=True)
class EpisodeTrace:
    """One closed-loop episode. The UI and the evaluator read only this object."""

    scenario: str
    seed: int
    steps: tuple[StepRecord, ...] = ()
    truth_label: str = ""  # opaque id of the hidden world; features stay out of the trace
    changed_at: int | None = None
    detected_at: int | None = None
    recovered_at: int | None = None
    meta: dict[str, Any] = field(default_factory=dict)

    def to_json(self, indent: int = 2) -> str:
        def conv(o: Any) -> Any:
            if isinstance(o, Probe):
                return o.to_dict()
            if isinstance(o, Observation):
                return o.to_dict()
            if isinstance(o, np.generic):
                return o.item()
            if isinstance(o, np.ndarray):
                return o.tolist()
            raise TypeError(f"not JSON-serialisable: {type(o)!r}")

        return json.dumps(asdict(self), default=conv, indent=indent)

    @classmethod
    def from_json(cls, text: str) -> "EpisodeTrace":
        d = json.loads(text)
        steps = tuple(
            StepRecord(
                step=s["step"],
                probe=Probe.from_dict(s["probe"]),
                observation=Observation.from_dict(s["observation"]),
                selector=s["selector"],
                rationale=s.get("rationale", {}),
                entropy_after=s.get("entropy_after", float("nan")),
            )
            for s in d.get("steps", [])
        )
        return cls(
            scenario=d["scenario"],
            seed=d["seed"],
            steps=steps,
            truth_label=d.get("truth_label", ""),
            changed_at=d.get("changed_at"),
            detected_at=d.get("detected_at"),
            recovered_at=d.get("recovered_at"),
            meta=d.get("meta", {}),
        )


@dataclass(frozen=True)
class ChangeEvent:
    """A secret change to the hidden world, applied after step `at_step`."""

    at_step: int
    world_after: WorldSpec
    note: str = ""


# --------------------------------------------------------------------------- protocols
@dataclass(frozen=True)
class GridSpec:
    """Documentation of the predictor array: (n_worlds, n_probes, 3), noiseless."""

    axis_names: tuple[str, ...] = ("world", "probe", "channel")


@runtime_checkable
class Predictor(Protocol):
    """Callable (worlds, probes) -> np.ndarray (W, P, 3) noiseless observation vectors."""

    def __call__(self, worlds: Sequence[WorldSpec], probes: Sequence[Probe]) -> np.ndarray: ...


@runtime_checkable
class Simulator(Protocol):
    """Ground-truth physics; also used to roll out hypothetical candidate worlds."""

    board: Board

    def run(self, world: WorldSpec, probe: Probe) -> Observation: ...

    def simulate_grid(self, worlds: Sequence[WorldSpec], probes: Sequence[Probe]) -> np.ndarray: ...


@runtime_checkable
class ParallelSimulator(Simulator, Protocol):
    """Optional capability (ADR-0008, R-25): two independent launches, one start instant.

    `run_parallel` returns the observations in input order (not exit order); each must equal
    the scalar `run(world, probe)` result exactly, including the timeout encoding.  Any arity
    other than two raises ValueError before simulation.  No ball-to-ball collision, no world
    mutation: the pair is two independent point-ball launches against the same WorldSpec.
    A simulator without `run_parallel` is still a valid `Simulator`.
    """

    def run_parallel(
        self, world: WorldSpec, probes: tuple[Probe, Probe]
    ) -> tuple[Observation, Observation]: ...


def check_parallel_batches(trace: EpisodeTrace) -> None:
    """Check the optional parallel-mode metadata of a trace (ADR-0008).

    Does nothing when `trace.meta` has no `probe_mode` (a scalar episode).  Otherwise
    `probe_mode` must be `"parallel"` and `probe_batches` must list every step of the trace
    exactly once, in ordered contiguous pairs; `selection_after_step` is the last observation
    available when both choices of the pair were made (the step just before the pair's first
    member; 0 before the first pair).  When `posteriors` is present it has one entry per step.
    Raises ValueError on any violation.
    """
    meta = trace.meta or {}
    mode = meta.get("probe_mode")
    if mode is None:
        return
    if mode != "parallel":
        raise ValueError(f"unknown probe_mode: {mode!r}")
    ids = [s.step for s in trace.steps]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate step ids in a parallel trace")
    batches = meta.get("probe_batches")
    if not isinstance(batches, list):
        raise ValueError("probe_batches must be a list")
    seen: list[int] = []
    for i, batch in enumerate(batches):
        if not isinstance(batch, dict):
            raise ValueError(f"batch {i} is not an object")
        pair = batch.get("steps")
        after = batch.get("selection_after_step")
        if not (isinstance(pair, list) and len(pair) == 2
                and all(isinstance(x, int) and not isinstance(x, bool) for x in pair)):
            raise ValueError(f"batch {i} must name exactly two step ids")
        a, b = pair
        if b != a + 1:
            raise ValueError(f"batch {i} steps are not contiguous: {pair}")
        if a not in ids or b not in ids:
            raise ValueError(f"batch {i} names a step not in the trace: {pair}")
        if after != a - 1:
            raise ValueError(f"batch {i} selection_after_step {after!r} != {a - 1}")
        seen.extend(pair)
    if len(seen) != len(set(seen)):
        raise ValueError("a step appears in more than one batch")
    if sorted(seen) != sorted(ids):
        raise ValueError("parallel batches must cover every step exactly once")
    post = meta.get("posteriors")
    if post is not None and len(post) != len(ids):
        raise ValueError("posteriors must have one entry per step")


@runtime_checkable
class Belief(Protocol):
    """Posterior over an explicit candidate set (seat O owns implementations)."""

    worlds: Sequence[WorldSpec]

    def posterior(self) -> np.ndarray: ...

    def entropy(self) -> float: ...

    def update(self, probe: Probe, obs: Observation, sensor: SensorConfig) -> "Belief": ...

    def map_index(self) -> int: ...


@runtime_checkable
class Selector(Protocol):
    """Chooses the next probe from the belief. Own implementations in bbx/selectors.py."""

    name: str

    def select(
        self,
        belief: Belief,
        probes: Sequence[Probe],
        sensor: SensorConfig,
        predictor: Predictor,
    ) -> Selection: ...
