"""P0. Read the frozen HK graph. No simulator, challenge, generator or learner.

A changed pairing is a different measurement system. The counterfactual here
only counts possible hydraulic paths, never votes, measurements or recoveries.
"""
from collections import Counter, defaultdict
from itertools import product
from math import comb, dist, floor
from pathlib import Path
import gzip
import hashlib
import json
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
LEVELS = (1, 5, 10, 20, 37, 50, 75, 90, 99)


def check(value, message):
    if not value:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def public():
    with np.load(ROOT / "data/city/drain.npz", allow_pickle=False) as src:
        return {k: src[k] for k in src.files}


def partition(a, b, count):
    """Rebuild connected components independently, with no proximity joins."""
    parent = list(range(count))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, j in zip(a.tolist(), b.tolist(), strict=True):
        x, y = find(i), find(j)
        if x != y:
            parent[x] = y
    return np.fromiter((find(i) for i in range(count)), dtype=int)


def outage(n, k, max_s):
    """P(all silent | one specific station silent), without replacement."""
    check(0 <= k < n and 0 < max_s <= n, "Bad station budget")
    j = np.arange(1, max_s)
    return np.r_[1., np.cumprod(np.maximum(0., (n - j - k) / (n - j)))]


def exposure(sizes, stations, n):
    """Uniform link, equal numbers of worlds at each availability.

    The extreme relaxation assigns distinct existing devices to each link
    within each component without a wiring constraint. No changed mask is
    used in the challenge. The fixed per-link outage mask has zero such gain.
    """
    rows = []
    for pct in LEVELS:
        k = (n * pct + 50) // 100
        d = outage(n, k, int(sizes.max()))
        base, best = [(sizes @ d[v - 1]) / sizes.sum() for v in (stations, sizes)]
        rows.append(dict(pct=pct, live=k, conditionalDark=base,
                         relaxation=best, headroom=base - best))
    weighted = np.average([r["headroom"] for r in rows], weights=[n - r["live"] for r in rows])
    return dict(scattered=rows, uniformHeadroom=weighted, fixedLinkMaskGain=0,
                unit="conditional fraction of silent links with some same-component responder")


def unresolved(nodes, comp, labels, size=.35):
    """Flag nearby ends with absent IDs. Even a perfect coincidence is not a join."""
    cells = defaultdict(list)
    for i, (x, y) in enumerate(nodes):
        cells[floor(x / size), floor(y / size)].append(i)
    pairs = set()
    for i in np.flatnonzero(~np.asarray(labels, bool)).tolist():
        x, y = (floor(t / size) for t in nodes[i])
        for dx, dy in product((-1, 0, 1), repeat=2):
            for j in cells.get((x + dx, y + dy), ()):
                if comp[i] != comp[j] and dist(nodes[i], nodes[j]) <= size:
                    pairs.add(tuple(sorted((i, j))))
    return len(pairs), len({int(comp[k]) for pair in pairs for k in pair})


def audit():
    tests = 0
    for n in range(1, 25):
        for k in range(n):
            exact = [comb(n - s, k) / comb(n - 1, k) for s in range(1, n + 1)]
            check(np.allclose(outage(n, k, n), exact, rtol=2e-14, atol=1e-16), "Combinatorics")
            tests += n
    d = public()
    a, b, pairs, groups = d["a"], d["b"], d["pairs"], d["component"]
    count = len(a)
    n = len(pairs)
    check(pairs.shape == (n, 2) and np.array_equal(np.sort(pairs.ravel()), np.arange(count)),
          "Survey is not an exact partition")
    with np.load(ROOT / "data/city/drain_survey.npz", allow_pickle=False) as survey:
        check(np.array_equal(survey["pairs"], pairs), "Survey and map disagree")
    root = partition(a, b, len(groups))
    check(np.array_equal(root[a], root[b]), "Component cross-over")
    g = groups[a].astype(np.int64)
    count_groups = int(groups.max()) + 1
    check(len(np.unique(root)) == count_groups == len(np.unique(groups)) and
          np.array_equal(groups[root], groups), "Published partition mismatch")
    sizes = np.bincount(g)
    keys = np.unique(g[pairs.ravel()] * n + np.arange(n).repeat(2))
    stations = np.bincount(keys // n, minlength=len(sizes))
    check(np.all((stations <= sizes) & (sizes <= 2 * stations)), "Device accounting")
    with gzip.open(ROOT / "data/city/drain.json.gz", "rb") as f:
        doc = json.load(f)
    links = doc["links"]
    check(len(links) == count and len(doc["nodes"]) == len(groups), "Map shape")
    check(all(v["a"] == i and v["b"] == j for v, i, j in zip(links, a, b, strict=True)), "Map endpoints")
    flags = np.array([x["f"] for x in links])
    labels = [x[2] for x in doc["nodes"]]
    repeated = Counter(label for label in labels if label)
    close, affected = unresolved(d["node"], groups, labels)
    audit = dict(unlabelledNodes=labels.count(""), reusedIDs=sum(v > 1 for v in repeated.values()),
                 nearbyUnlabelledPairs=close, reviewComponents=affected, toleranceMetres=.35,
                 incompleteOrFlaggedInvert=int(np.count_nonzero(flags & 12)),
                 invertRise=int(np.count_nonzero(flags & 128)), selfLoops=int((a == b).sum()),
                 estimatedSection=int(np.count_nonzero(flags & 3)),
                 reportedOutlets=doc["summary"]["realOutlets"], linksChanged=0)
    return dict(schema=1, publicFiles={k:sha(ROOT/"data/city"/k) for k in
                ("drain.npz","drain_survey.npz","drain.json.gz")}, checks=tests, links=count,
                nodes=len(groups), components=count_groups, stations=n,
                singlePipe=int((sizes == 1).sum()), maxPipes=int(sizes.max()),
                singleStation=int((stations == 1).sum()),
                singleStationDouble=int(((stations == 1) & (sizes == 2)).sum()),
                crossComponentPairs=int((g[pairs[:, 0]] != g[pairs[:, 1]]).sum()),
                hydraulics=audit, potential=exposure(sizes, stations, n),
                assumptions=["synthetic uniform station loss only", "no placement change",
                             "does not bound localization gain", "no connectivity inferred from coordinates"])


if __name__ == "__main__":
    result = audit()
    (ROOT/"reports/v9").mkdir(parents=True, exist_ok=True)
    (ROOT/"reports/v9/topology.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
    print({k:v for k,v in result.items() if k not in ("potential","publicFiles")})
    print("Scattered structural headroom", result["potential"]["uniformHeadroom"])
