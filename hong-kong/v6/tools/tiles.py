"""Build an offline, gzip-compressed MVT pyramid. EPSG:2326 -> Web Mercator once.
Each zoom has its own generalisation. Numeric ids of utility records remain queryable.
No GUI, external tiling service or online glyphs are needed.
"""

import json
import numpy as np
import time
from geo import DATA, HK, ll, merc, read, sh
import sqlite3
import gzip
import collections
from mvt import WORLD, EXTENT, layer

lozoom, hizoom = 8, 16


# gpkg, MVT name, geometry type, first zoom, public attributes
specs = [
    ("HD_CartoTransLine", "margin", 2, 15, {"k": "kind"}),
    ("HD_CartoPedLine", "path", 2, 15, {"k": "kind"}),
    ("HD_BuildingAccessoryLine", "ledge", 2, 16, {"k": "kind"}),
    ("HD_Site", "garden", 3, 14, {"k": "kind"}),
    ("HD_HydroPolygon", "pool", 3, 14, {"k": "kind"}),
    ("district", "land", 3, 8, {}),
    ("LandCoverPoly", "fields", 3, 11, {"k": "FEATURECODE"}),
    ("POIPoly", "green", 3, 12, {"k": "FEATURECODE"}),
    ("ContourLine", "contour", 2, 11, {"k": "FEATURECODE"}),
    ("HydrographyPoly", "water", 3, 8, {"k": "FEATURECODE"}),
    ("HydrographyLine", "rill", 2, 13, {"k": "FEATURECODE"}),
    ("RoadPoly", "paved", 3, 14, {"k": "FEATURECODE"}),
    ("PedNBikePoly", "walk", 3, 15, {"k": "FEATURECODE"}),
    (
        "road",
        "road",
        2,
        8,
        {"k": "STREETTYPE", "zh": "CHINESESTREETNAME", "en": "ENGLISHSTREETNAME"},
    ),
    ("RailLine", "rail", 2, 10, {"k": "FEATURECODE"}),
    ("BuildingPoly", "block", 3, 13, {"k": "FEATURECODE"}),
    ("pipe", "drain", 2, 12, {"id": "FEAT_NUM", "w": "WIDTH"}),
    ("tube", "culvert", 2, 12, {"id": "FEAT_NUM", "w": "WIDTH"}),
    ("mpipe", "multi", 2, 13, {"id": "FEAT_NUM", "w": "WIDTH"}),
    ("ch", "channel", 2, 13, {"id": "FEAT_NUM", "w": "WIDTH"}),
    ("mh", "shaft", 1, 15, {"id": "FEAT_NUM"}),
    ("outfall", "mouth", 1, 12, {"id": "FEAT_NUM"}),
    ("chamber", "chamber", 1, 15, {"id": "FEAT_NUM"}),
    ("catchpit", "pit", 1, 15, {"id": "FEAT_NUM"}),
    ("outlet", "outlet", 1, 15, {"id": "FEAT_NUM"}),
    ("box", "box", 3, 14, {"id": "FEAT_NUM"}),
    ("tap", "tap", 1, 15, {"id": "FEAT_NUM"}),
    ("tmh", "terminal", 1, 15, {"id": "FEAT_NUM"}),
]


def prep():
    result = {}
    for key, name, kind, low, fields in specs:
        g, p = read(key)
        if key == "BuildingPoly":
            clip = sh.union_all(read("detailed")[0]).buffer(-0.03)
            mask = sh.intersects(g, clip)
            g[mask] = sh.difference(sh.make_valid(g[mask]), clip)
            sel = ~sh.is_empty(g)
            g = g[sel]
            top, v = read("HD_Building")
            p["FEATURECODE"] = np.r_[p["FEATURECODE"][sel], v["kind"]]
            g = np.r_[g, top]
        if key == "ch":
            print("channels", collections.Counter(p["TYPE"]).most_common(12))
        if key == "district":
            g = sh.boundary(g)
            kind = 2
        g = sh.transform(g, merc, interleaved=False)
        if kind == 3:
            ix = ~sh.is_valid(g)
            if np.any(ix):
                g[ix] = sh.make_valid(g[ix])
        props = [
            {k: (float(p[z][i]) if k == "w" else p[z][i]) for k, z in fields.items()}
            for i in range(len(g))
        ]
        result[name] = (kind, low, g, props)
    print("loaded", len(result))
    return result


def build():
    t0 = time.time()
    b = sh.transform(HK, merc, interleaved=False).bounds
    data = prep()
    loc = DATA / "HongKong.mbtiles"
    cn = sqlite3.connect(loc)
    cn.executescript("""DROP TABLE IF EXISTS tiles;DROP TABLE IF EXISTS metadata;
 CREATE TABLE metadata (name text, value text);
 CREATE TABLE tiles (zoom_level integer,tile_column integer,tile_row integer,tile_data blob,PRIMARY KEY (zoom_level,tile_column,tile_row)) WITHOUT ROWID;""")
    meta = dict(
        name="TIDE · Hong Kong",
        description="Land, water and storm drainage records",
        format="pbf",
        type="baselayer",
        version="3.0",
        minzoom=str(lozoom),
        maxzoom=str(hizoom),
        bounds=",".join(map(str, sh.transform(HK, ll, interleaved=False).bounds)),
        attribution="© HKSAR Government, Lands Department, DSD, HAD • DATA.GOV.HK",
        json=json.dumps(
            {
                "vector_layers": [
                    {"id": k, "fields": {f: ("Number" if f == "w" else "String") for f in fields}}
                    for _, k, _, _, fields in specs
                ]
            }
        ),
    )
    cn.executemany("INSERT INTO metadata VALUES(?,?)", meta.items())
    for z in range(lozoom, hizoom + 1):
        tiles = collections.defaultdict(list)
        size = WORLD / (2**z)
        eps = size / 512
        buf = 10 * eps
        for name, (kind, low, g, attrs) in data.items():
            if z < low:
                continue
            if z <= 12 and name == "contour":
                mask = np.array([a["k"] == "CIS" for a in attrs])
            elif z <= 12 and name == "road":
                mask = np.array([a["k"] in ("Main Road", "Highway") for a in attrs])
            elif z <= 13 and name == "drain":
                mask = np.array([(a["w"] or 0) >= 900 - 300 * (z - 12) for a in attrs])
            elif kind == 3:
                mask = sh.area(g) > (eps * 1.5) ** 2
            elif kind == 2:
                mask = sh.length(g) > eps
            else:
                mask = np.ones(len(g), dtype=bool)
            ids = np.flatnonzero(mask)
            if not len(ids):
                continue
            simp = (
                sh.simplify(
                    g[ids], eps * (0.35 if name != "block" else 0.16), preserve_topology=kind == 3
                )
                if kind != 1
                else g[ids]
            )
            index = sh.STRtree(simp)
            for x in range(
                int((b[0] + WORLD / 2 - buf) / size), int((b[2] + WORLD / 2 + buf) / size) + 1
            ):
                for y in range(
                    int((WORLD / 2 - b[3] - buf) / size), int((WORLD / 2 - b[1] + buf) / size) + 1
                ):
                    mx = x * size - WORLD / 2
                    my = WORLD / 2 - y * size
                    box = (mx - buf, my - size - buf, mx + size + buf, my + buf)
                    hit = index.query(sh.box(*box))
                    if len(hit) == 0:
                        continue
                    clipped = sh.clip_by_rect(simp[hit], *box)
                    stream = layer(
                        name,
                        kind,
                        ((int(ids[j]), v, attrs[ids[j]]) for j, v in zip(hit, clipped)),
                        mx,
                        my,
                        EXTENT / size,
                    )
                    if stream:
                        tiles[x, y].append(stream)
        cn.executemany(
            "INSERT INTO tiles VALUES(?,?,?,?)",
            (
                (z, x, 2**z - 1 - y, gzip.compress(b"".join(seq), compresslevel=6, mtime=0))
                for (x, y), seq in tiles.items()
            ),
        )
        cn.commit()
        print(
            z,
            len(tiles),
            round(time.time() - t0, 1),
            "sec",
            round(loc.stat().st_size / 1e6, 2),
            "MB",
            flush=True,
        )
    cn.close()


if __name__ == "__main__":
    build()
