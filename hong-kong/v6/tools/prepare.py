"""Build the Hong Kong GeoPackage from official, unmodified source layers."""

import numpy as np
import sys
import zipfile
from geo import DATA, RAW, HK, DISTRICTS, dump, ll, read, sh, xy
from collections import Counter


def import_geo():
    dump(
        "district",
        np.array([d[3] for d in DISTRICTS], object),
        {
            "district": np.array([d[1] for d in DISTRICTS], object),
            "code": np.array([d[0] for d in DISTRICTS], object),
        },
    )
    sh.prepare(HK)
    box = HK.buffer(20)
    west, south, east, north = box.bounds
    a, b = ll(west, south)
    c, d = ll(east, north)
    for ly in [
        "pipe",
        "mh",
        "outfall",
        "tube",
        "ch",
        "chamber",
        "catchpit",
        "mpipe",
        "outlet",
        "box",
        "rise",
        "tap",
        "tmh",
        "road",
        "place",
    ]:
        g, cols = read(None, RAW / (ly + ".geojson"), bbox=(a - 0.01, b - 0.01, c + 0.01, d + 0.01))
        g = sh.transform(g, xy, interleaved=False)
        selected = sh.intersects(g, HK)
        print(ly, "source", len(g), "outside", int((~selected).sum()), flush=True)
        dump(
            ly,
            g[selected],
            {
                k: v[selected]
                for k, v in cols.items()
                if k.upper() not in ("OBJECTID", "OBJECTID_1", "SHAPE_LENGTH")
            },
        )
        if ly == "road":
            print(Counter(cols["STREETTYPE"]))


def dem():
    with zipfile.ZipFile(RAW / "DTM.zip").open("Whole_HK_DTM_5m.asc") as f:
        h = {k.lower(): float(v) for k, v in (f.readline().decode().strip().split() for _ in range(6))}
        assert h["cellsize"] == 5
        x0 = h["xllcorner"] + 2.5
        y0 = h["yllcorner"] + h["nrows"] * 5 - 2.5
        lo, bot, hi, top = HK.buffer(150).bounds
        x = min(x0, 5 * int(lo // 5))
        y = max(y0, 5 * (int(top // 5) + 1))
        w = max(int(h["ncols"]), int((hi - x) / 5) + 2)
        rows = max(int(h["nrows"]), int((y - bot) / 5) + 2)
        ix = int((x0 - x) // 5)
        iy = int((y - y0) // 5)
        z = np.full((rows, w), np.nan, dtype="f")
        for k, row in enumerate(f):
            v = np.fromstring(row, dtype="f", sep=" ")
            assert len(v) == h["ncols"]
            v[v == h["nodata_value"]] = np.nan
            z[k + iy, ix : ix + len(v)] = v
        np.savez_compressed(DATA / "elevation.npz", x0=x, y0=y, z=z)
        print("Grid", z.shape, np.nanmin(z), np.nanmax(z), flush=True)


if __name__ == "__main__":
    tasks = {"gis": import_geo, "dem": dem}
    for k in sys.argv[1:] or tasks:
        tasks[k]()
