"""Build fixed, case-independent supply zones and drain catchment groups.
Uses the public incidence graph. Boundary links remain message-passing edges.
Regenerate with a development Python with scipy. No data/weights from trials.
"""

import json
from pathlib import Path
import sys
from collections import deque
import numpy as np
from scipy.sparse import coo_matrix, csgraph

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from common import DATA, ROOT
from city_map import arrays

GROUP_SIZE = 48


def build(mode):
    d = arrays(mode)
    drain = mode == "drain"
    a, b = d["a"], d["b"]
    n = len(d["ground"])
    m = len(a)
    roots = np.flatnonzero(d["sink"]).astype(np.int32) if drain else d["feed"]
    # Approximate travel time (drain) or hydraulic resistance (supply).
    # The root is fixed from the reference layout, never a fault or sensor location.
    diam = d["height"] if drain else d["diameter"] * 0.001
    cost = d["length"] / (
        (d["cap"] / np.maximum(0.001, d["section"])).clip(0.05, 8)
        if drain
        else ((diam / 0.3).clip(0.1, 6) ** 4.871)
    )
    # Keep the shortest of parallel edges when constructing the distance graph.
    key = np.minimum(a, b) * np.int64(n) + np.maximum(a, b)
    idx = np.lexsort((cost, key))
    idx = idx[np.r_[True, np.diff(key[idx]) != 0]]
    g = coo_matrix((cost[idx], (a[idx], b[idx])), (n, n)).tocsr()
    dist, _, owner = csgraph.dijkstra(
        g, directed=False, indices=roots, min_only=True, return_predecessors=True
    )
    unserved = ~np.isfinite(dist)
    # A recorded closed component has no free discharge. Give it only a
    # partition label, never insert a virtual outfall or an extra graph edge.
    if unserved.any():
        if not drain:
            raise ValueError("Component lacks a feed")
        owner[unserved] = -1 - d["component"][unserved]
        dist[unserved] = 0.0
    prox = np.where(dist[a] <= dist[b], a, b)
    tip = np.where(prox == a, b, a)
    boundary, zones = np.unique(owner[prox], return_inverse=True)
    zones = zones.astype(np.int32)
    # Connected, bounded patches. BFS cannot jump across another drainage component.
    edgelist = coo_matrix(
        (np.ones(2 * m, np.int32), (np.r_[a, b], np.tile(np.arange(m), 2))), (n, m)
    ).tocsr()
    graph = edgelist.T @ edgelist
    graph.setdiag(0)
    graph.eliminate_zeros()
    groups = np.full(m, -1, np.int32)
    groups_count = 0
    for k in np.argsort(dist[prox], kind="stable"):
        if groups[k] >= 0:
            continue
        waiting = deque([k])
        groups[k] = groups_count
        count = 1
        while waiting and count < GROUP_SIZE:
            u = waiting.popleft()
            for v in graph.indices[graph.indptr[u] : graph.indptr[u + 1]]:
                if groups[v] < 0 and zones[v] == zones[k]:
                    groups[v] = groups_count
                    waiting.append(v)
                    count += 1
                    if count >= GROUP_SIZE:
                        break
        groups_count += 1
    # Drain nominal direction from records. Supply direction away from feed.
    u, v = (a, b) if drain else (prox, tip)
    left = coo_matrix((np.ones(m), (np.arange(m), u)), (m, n)).tocsr()
    right = coo_matrix((np.ones(m), (np.arange(m), v)), (m, n)).tocsr()
    down = right @ left.T
    down.setdiag(0)
    down.eliminate_zeros()
    side = graph - (down + down.T)
    side.data = (side.data > 0).astype(int)
    side.eliminate_zeros()
    package = dict(
        zone=zones,
        group=groups,
        boundary=boundary,
        head=u,
        tail=v,
        distance=dist[prox].astype("f4"),
        diam=diam.astype("f4"),
    )
    for name, matrix in [("up", down.T), ("down", down), ("side", side), ("edge", graph)]:
        matrix = matrix.tocsr()
        matrix.sort_indices()
        package[name + "Ptr"] = matrix.indptr.astype("i4")
        package[name + "Idx"] = matrix.indices.astype("i4")
    folder = DATA / "adaptive"
    folder.mkdir(exist_ok=True)
    np.savez_compressed(folder / (mode + "-graph.npz"), **package)
    assert groups.min() >= 0 and np.bincount(groups).max() <= GROUP_SIZE
    result = dict(
        links=m,
        sources=int(len(roots)),
        zones=len(boundary),
        groups=groups_count,
        largest=int(np.bincount(groups).max()),
        interactions=int(graph.nnz),
        sealedLinks=int(unserved[a].sum()),
        separated=int((np.diff(graph.indptr) == 0).sum()),
        boundaryCrossings=int((owner[a] != owner[b]).sum()),
    )
    print(mode, result, flush=True)
    return result


if __name__ == "__main__":
    out = ROOT / "reports/adaptive"
    out.mkdir(parents=True, exist_ok=True)
    (out / "hierarchy.json").write_text(
        json.dumps({m: build(m) for m in ("supply", "drain")}, indent=2) + "\n"
    )
