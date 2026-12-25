"""Six-terminal DC networks using the existing simulator and observation seam.

Probe.entry sources current, angle selects the return terminal (3, 4, 5 in
ProbeSpace order), and speed is current in mA. The three observation channels
are potentials at nodes 0, 1, 2 in volts relative to the return. The network
label is a judge-side lookup key only. Inference sees anonymous candidate IDs.
"""

from functools import lru_cache
from itertools import combinations
from math import isfinite

import numpy as np

from .contracts import Board, Observation, Probe, ProbeSpace, WorldSpec


_CHAIN = tuple((i, i + 1) for i in range(5))
_EDGES = {
    "chain": _CHAIN,
    "ring": _CHAIN + ((5, 0),),
    "star": tuple((i, 6) for i in range(6)),  # internal hub
    "mesh": tuple(combinations(range(6), 2)),
}
# Eliminating the hub of a uniform six-arm star gives a complete graph with
# edge resistance 6R. This creates genuine terminal ambiguity at each scale.
_FAMILY = {
    WorldSpec(label=f"{kind}:{scale}"): (edges, scale * (6 if kind == "mesh" else 1))
    for kind, edges in _EDGES.items()
    for scale in (0.2, 0.35, 0.5)
}


def networks() -> list[WorldSpec]:
    return list(_FAMILY)


@lru_cache(maxsize=len(_FAMILY))
def _responses(world: WorldSpec) -> np.ndarray:
    """Unit-current transfer voltages for all source/return pairs."""
    edges, resistance = _FAMILY[world]
    size = 1 + max(max(edge) for edge in edges)
    laplacian = np.zeros((size, size))
    for a, b in edges:
        g = 1 / resistance
        laplacian[a, a] += g
        laplacian[b, b] += g
        laplacian[a, b] -= g
        laplacian[b, a] -= g
    # Ground terminal 5 to remove the arbitrary common voltage, then subtract
    # each probe's return potential. Each column is one balanced injection.
    currents = np.zeros((size, 9))
    currents[np.repeat(np.arange(3), 3), np.arange(9)] = 1
    returns = np.tile(np.arange(3, 6), 3)
    currents[returns, np.arange(9)] = -1
    voltage = np.zeros_like(currents)
    voltage[:-1] = np.linalg.solve(laplacian[:-1, :-1], currents[:-1])
    relative = voltage[:3] - voltage[returns, np.arange(9)]
    return relative.T.reshape(3, 3, 3)


class ResistorSimulator:
    # SensorConfig.corrupt uses width as the first channel's full scale.
    # The largest noiseless drop is 4 mA * 5 * 0.5 kOhm = 10 V.
    board = Board(width=12.0)

    def run(self, world: WorldSpec, probe: Probe) -> Observation:
        if probe.entry not in range(3) or not isfinite(probe.speed) or probe.speed <= 0:
            raise ValueError("expected source 0..2 and positive finite current")
        sink = ProbeSpace().angles.index(probe.angle)
        volts = _responses(world)[probe.entry, sink] * probe.speed
        return Observation(*volts.tolist())

    def simulate_grid(self, worlds, probes) -> np.ndarray:
        grid = np.empty((len(worlds), len(probes), 3))
        for i, world in enumerate(worlds):
            for j, probe in enumerate(probes):
                grid[i, j] = self.run(world, probe).vector()
        return grid
