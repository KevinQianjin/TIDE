"""Compact, deterministic geometry, independent of any user's faults."""

import numpy as np
from city_map import CITY, MODES, catalogue, east, X, Y, H, W

SIZE = 256


def build(mode):
    links = catalogue(mode)["links"]
    widths = np.fromiter((len(v["g"]) for v in links), int)
    assert widths.min() >= 2
    start = np.cumsum(widths) - widths
    u = np.delete(np.arange(widths.sum()), start + widths - 1)
    p = east(np.array([coord for e in links for coord in e["g"]], dtype=float))
    left, right = p[u], p[u + 1]
    index = np.repeat(np.arange(len(links), dtype="i"), widths - 1)
    first = np.r_[start - np.arange(len(start)), len(u)].astype("i")
    cols = (5 * W + SIZE - 1) // SIZE
    rows = (5 * H + SIZE - 1) // SIZE
    bins = [[] for _ in range(rows * cols)]
    ij = np.floor((p - [X, Y]) / [SIZE, -SIZE]).astype(int)
    ij = ij.clip(0, [cols - 1, rows - 1])
    for i, ((x1, y1), (x2, y2)) in enumerate(
        zip(np.minimum(ij[u], ij[u + 1]).tolist(), np.maximum(ij[u], ij[u + 1]).tolist())
    ):
        for y in range(y1, y2 + 1):
            for x in range(x1, x2 + 1):
                bins[y * cols + x].append(i)
    offsets = np.cumsum(np.array([0] + [len(b) for b in bins]), dtype="i")
    blocks = np.array([j for q in bins for j in q], "i")
    np.savez_compressed(
        CITY / (mode + "_spatial.npz"),
        u=left,
        v=right,
        ix=index,
        start=first,
        keys=blocks,
        offset=offsets,
        size=np.array([SIZE, cols, rows], dtype="i"),
    )
    print(mode, len(u), len(blocks), len(bins), flush=True)


if __name__ == "__main__":
    for mode in MODES:
        build(mode)
