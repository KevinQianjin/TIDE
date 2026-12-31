"""Bake the public HK1980 elevation grid and CSDI footprints into one offline scene.

Optional build dependencies: NumPy, scipy, Pillow, pyproj, shapely and pyogrio.
Pass a copy of the public Building GeoJSON in Adaptive/.work/HK-Building.source.
No private challenge or region-of-interest input participates in this build.
"""

from __future__ import annotations

import gzip
import hashlib
import io
import itertools
import json
import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work"
PUBLIC = ROOT / "data" / "city"
SOURCE = WORK / "HK-Building.source"
URL = "https://portal.csdi.gov.hk/csdi-webpage/file-api?dataset_id=landsd_rcd_1637211194312_35158&format=geojson&layer_name=Building"
REFERENCE = "d28c99c30a1a696ed23f4d762d1c4a71e5646cfcb9a89b99bc027ad36de67562"
TILE = 256
BOUNDS = [113.80, 22.12, 114.53, 22.59]
os.environ.update(PROJ_NETWORK="OFF", GDAL_PAM_ENABLED="NO", CPL_TMPDIR=str(WORK / "temp"))
sys.path.insert(0, str(ROOT.parent / ".work/gis"))
sys.path.insert(0, str(ROOT / "tools"))
import numpy as np  # noqa: E402
import pyogrio as pg  # noqa: E402
from pyproj import Transformer  # noqa: E402
import shapely as sh  # noqa: E402
from PIL import Image  # noqa: E402
from scipy.ndimage import map_coordinates  # noqa: E402
from mvt import EXTENT, WORLD, layer  # noqa: E402
from cast_light import masks  # noqa: E402


def sha(name):
    with name.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def tilebounds(z):
    bounds = Transformer.from_crs(4326, 3857, always_xy=True).transform_bounds(*BOUNDS)
    u = 2**z
    x0, x1 = [int((v / WORLD + 0.5) * u) for v in (bounds[0], bounds[2])]
    y0, y1 = [int((0.5 - v / WORLD) * u) for v in (bounds[3], bounds[1])]
    return itertools.product(range(x0, x1 + 1), range(y0, y1 + 1))


def entry(buf, kind, z, x, y, body):
    buf.write(struct.pack("<BBHHI", kind, z, x, y, len(body)))
    buf.write(body)


def png(height):
    # Terrain RGB encodes signed metres in decimetres with a -10000 m offset.
    raw = np.rint(np.clip(height, -10, 1490) * 10).astype(np.int32) + 100000
    color = np.stack([raw >> 16, raw >> 8, raw], axis=-1).astype(np.uint8)
    data = io.BytesIO()
    Image.fromarray(color).save(data, format="PNG", compress_level=5)
    return data.getvalue()


def ground(buf):
    q = json.loads((PUBLIC / "projection.json").read_text(encoding="utf-8"))
    x0, y0, w, h = q["grid"]
    with np.load(PUBLIC / "terrain.npz") as raw:
        heights = raw["elevation"].astype(np.float32)
    heights *= 0.01
    heights -= 10
    np.maximum(heights, 0, out=heights)
    if heights.shape != (h, w) or not 900 < heights.max() < 1100:
        raise ValueError("Unexpected HK1980 grid")

    # Use the hydraulic model's own polynomial to avoid a second datum shift.
    def at(u, v, coeff):
        c = np.asarray(coeff, float)
        return (
            c[0]
            + u * (c[1] + u * (c[3] + u * c[6]))
            + v * (c[2] + v * (c[5] + v * c[9]))
            + u * v * (c[4] + u * c[7] + v * c[8])
        )

    inv = np.asarray(q["inv"], float)
    pos = (np.arange(TILE, dtype=float) + 0.5) / TILE
    entry(buf, 0, 0, 0, 0, png(np.zeros((TILE, TILE), np.float32)))
    counts = {}
    # A low pass pyramid suppresses single peak aliasing in distant views.
    for z in range(14, 6, -1):
        factor = 2 ** (14 - z)
        n = 0
        for x, y in tilebounds(z):
            lng = (x + pos[None, :]) * 360 / (2**z) - 180
            lat = np.degrees(np.arctan(np.sinh(np.pi * (1 - 2 * (y + pos[:, None]) / (2**z)))))
            a = lng - q["geo"][0]
            b = lat - q["geo"][1]
            u = (q["origin"][0] - x0 + at(a, b, inv[:, 0])) / 5
            v = (y0 - q["origin"][1] - at(a, b, inv[:, 1])) / 5
            offset = (factor - 1) * 0.5
            m = map_coordinates(
                heights,
                [(v - offset) / factor, (u - offset) / factor],
                order=1,
                cval=0,
                prefilter=False,
            )
            if m.max() < 0.05:
                continue
            entry(buf, 1, z, x, y, png(m))
            n += 1
        counts[str(z)] = n
        print("Ground", z, n, buf.tell(), flush=True)
        h2, w2 = (np.array(heights.shape) // 2) * 2
        heights = (
            heights[:h2:2, :w2:2]
            + heights[1:h2:2, :w2:2]
            + heights[:h2:2, 1:w2:2]
            + heights[1:h2:2, 1:w2:2]
        ) * 0.25
    return counts


def readbuildings():
    if sha(SOURCE) != REFERENCE:
        raise ValueError(
            "Reference Building GeoJSON does not match. Check its date before refreshing."
        )
    fields = ["Status", "BuildingBlockType", "BaseHeight", "TopHeight", "OBJECTID"]
    meta, _, wkb, col = pg.raw.read(str(SOURCE), columns=fields)
    if meta["crs"] != "EPSG:4326":
        raise ValueError("Unexpected CRS")
    src = dict(zip(meta["fields"], col, strict=True))
    if len(wkb) != 341716 or not np.all(src["Status"] == "Active"):
        raise ValueError("Unexpected CSDI snapshot")
    geoms = sh.from_wkb(wkb)
    bounds = sh.total_bounds(geoms)
    if not (
        BOUNDS[0] < bounds[0] < bounds[2] < BOUNDS[2]
        and BOUNDS[1] < bounds[1] < bounds[3] < BOUNDS[3]
    ):
        raise ValueError("Geometry outside Hong Kong")
    merc = Transformer.from_crs(4326, 3857, always_xy=True).transform
    geoms = sh.transform(geoms, merc, interleaved=False)
    invalid = ~sh.is_valid(geoms)
    geoms[invalid] = sh.make_valid(geoms[invalid])
    kind = src["BuildingBlockType"]
    h = src["TopHeight"] - src["BaseHeight"]
    valid = np.isfinite(h) & (h > 0) & (h < 600)
    # Height is never guessed. Leave unmeasured structures as flat footprints.
    dm = np.rint(np.where(valid, h, 0) * 10).astype(int)
    tower = (kind == "Tower") & valid
    pod = (kind == "Podium") & valid
    # Support towers whose recorded base is on the roof of a documented podium.
    # Use only containing podiums with matching levels (within 1.5 metres).
    lift = np.zeros(len(h), int)
    baseids, topids = np.flatnonzero(pod), np.flatnonzero(tower)
    ix = sh.STRtree(geoms[baseids])
    a, b = ix.query(sh.point_on_surface(geoms[topids]), predicate="within")
    top, base = topids[a], baseids[b]
    match = np.abs(src["BaseHeight"][top] - src["TopHeight"][base]) <= 1.5
    np.maximum.at(lift, top[match], dm[base[match]])
    typ = np.where(tower, 1, np.where(pod, 2, 3))
    stats = dict(
        records=len(h),
        measured=int(valid.sum()),
        flat=int((~valid).sum()),
        towers=int(tower.sum()),
        podiums=int(pod.sum()),
        onPodium=int((lift > 0).sum()),
        heightMaxDM=int(dm.max()),
        repaired=int(invalid.sum()),
    )
    print("CSDI", stats, flush=True)
    return stats, geoms, dm, lift, typ, src["OBJECTID"]


def buildings(buf):
    stats, g, dm, pads, typ, ids = readbuildings()
    stats["zooms"] = {}
    for z, threshold in [(9, 1150), (10, 820), (11, 460), (12, 180), (13, 65), (14, 0)]:
        size = WORLD / (2**z)
        keep = np.flatnonzero(dm + pads >= threshold)
        shapes = sh.simplify(g[keep], min(10, size / 3100), preserve_topology=True)
        tree = sh.STRtree(shapes)
        count = 0
        emitted = set()
        for x, y in tilebounds(z):
            left = x * size - WORLD * 0.5
            top = WORLD * 0.5 - y * size
            bounds = (left, top - size, left + size, top)
            found = np.sort(tree.query(sh.box(*bounds)))
            if not len(found):
                continue
            clipped = sh.clip_by_rect(shapes[found], *bounds)

            def items():
                for i, s in zip(keep[found], clipped, strict=True):
                    if s.is_empty:
                        continue
                    tags = {"h": int(dm[i]), "k": int(typ[i])}
                    if pads[i]:
                        tags["p"] = int(pads[i])
                    emitted.add(int(i))
                    yield int(ids[i]) - 1, s, tags

            body = layer("city", 3, items(), left, top, EXTENT / size)
            if body:
                entry(buf, 2, z, x, y, gzip.compress(body, compresslevel=6, mtime=0))
                count += 1
        stats["zooms"][str(z)] = dict(tiles=count, minimumDM=threshold, records=len(emitted))
        print("Buildings", z, len(emitted), count, buf.tell(), flush=True)
    return stats, masks(buf, g, dm + pads, tilebounds, entry)


def main():
    WORK.mkdir(exist_ok=True)
    stage = WORK / "hk-scene.pending"
    preview = "--preview" in sys.argv
    report = {
        "source": URL,
        "inputSHA256": REFERENCE,
        "terrainSHA256": sha(PUBLIC / "terrain.npz"),
        "projectionSHA256": sha(PUBLIC / "projection.json"),
        "tile": TILE,
        "bounds": BOUNDS,
    }
    with stage.open("wb") as buf:
        buf.write(b"TIDE3D02")
        report["terrain"] = ground(buf)
        report["buildings"], report["light"] = buildings(buf)
    report["bytes"] = stage.stat().st_size
    report["sha256"] = sha(stage)
    if report["buildings"]["zooms"]["14"]["records"] != 341716:
        raise ValueError("Building coverage incomplete")
    stage.replace((WORK if preview else ROOT / "web") / "hk-scene.bin")
    ((WORK if preview else ROOT / "reports/adaptive") / "scene.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(report["bytes"], report["sha256"], flush=True)


if __name__ == "__main__":
    main()
