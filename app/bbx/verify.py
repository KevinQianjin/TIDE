"""`uv run bbx verify` -- what is implemented and what is still a stub. Owner: integrator."""

from __future__ import annotations

import re
from pathlib import Path

from .contracts import Board, Observation, Probe, ProbeSpace, SensorConfig

ROOT = Path(__file__).resolve().parent.parent

MODULES = [
    ("bbx/sim.py", "B physics", "R-01 / R-04"),
    ("bbx/family.py", "B physics", "R-02"),
    ("bbx/changes.py", "B physics", "R-13"),
    ("bbx/belief.py", "O opencode", "R-03"),
    ("bbx/selectors.py", "O opencode", "R-05"),
    ("bbx/identify.py", "O opencode", "R-11 / R-12"),
    ("bbx/loop.py", "G generalist", "R-06"),
    ("bbx/metrics.py", "G generalist", "R-07"),
    ("bbx/evals.py", "G generalist", "R-07"),
    ("bbx/smc.py", "O opencode", "R-16"),
    ("bbx/surrogate.py", "O opencode", "R-17"),
    ("bbx/amortized.py", "O opencode", "R-18"),
    ("bbx/resistors.py", "B physics", "R-21"),
    ("bbx/ui/__init__.py", "G generalist", "R-08"),
]

STUB_RE = re.compile(r'raise NotImplementedError\("([^"]+)"\)')


def _status(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    stubs = STUB_RE.findall(text)
    return "stub" if stubs else "implemented"


def self_check() -> None:
    """Cheap contract sanity: encodings must agree with docs/02-CONTRACTS.md."""
    b = Board()
    assert b.n_slots == b.cols * b.rows
    x, y = b.slot_center(0)
    assert 0 < x < b.width and 0 < y < b.height
    p = ProbeSpace().probes()[0]
    vx, vy = p.launch_velocity()
    assert vy > 0, "y grows downward; a probe must enter moving downward"
    o = Observation(exit_x=3.0, exit_speed=1.0, flight_time=2.0)
    assert o.vector().shape == (3,)
    assert Observation(exit_x=-1.0, exit_speed=0.0, flight_time=1.0, timeout=True).vector().tolist() == [-1.0, 0.0, 1.0]
    assert SensorConfig().corrupt(o, b, __import__("numpy").random.default_rng(0)).flight_time > 0
    assert SensorConfig().mask().shape == (3,)


def verify() -> int:
    self_check()
    print(f"bbx verify -- contracts OK, {len(ProbeSpace())} probes in default space")
    print(f"{'module':22s} {'owner':14s} {'rung':10s} status")
    todo = 0
    for rel, owner, rung in MODULES:
        s = _status(ROOT / rel)
        todo += s == "stub"
        print(f"{rel:22s} {owner:14s} {rung:10s} {s}")
    print(f"\n{todo} module(s) still stubbed. Work queue: docs/03-LADDER.md")
    return 0
