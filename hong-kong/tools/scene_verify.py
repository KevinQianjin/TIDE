"""Check the packaged 3D archive without WebGL or external geospatial tools."""

from collections import Counter
import gzip
import hashlib
import json
import struct
from pathlib import Path
import zlib

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "reports" / "adaptive"
HEADER = struct.Struct("<BBHHI")


def check(ok, problem):
    if not ok:
        raise ValueError("Scene: " + problem)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def png(buf, side):
    check(buf[:8] == b"\x89PNG\r\n\x1a\n", "PNG signature")
    check(buf[12:16] == b"IHDR" and struct.unpack_from(">II", buf, 16) == (side, side), "PNG size")
    check(buf[24:26] == (b"\x08\x02" if side == 256 else b"\x04\x03"), "PNG format")
    pos = 8
    while pos < len(buf):
        n = int.from_bytes(buf[pos : pos + 4], "big")
        tail = pos + 8 + n
        check(
            zlib.crc32(buf[pos + 4 : tail]) == int.from_bytes(buf[tail : tail + 4], "big"),
            "PNG checksum",
        )
        pos = tail + 4
    check(pos == len(buf) and buf[-8:-4] == b"IEND", "PNG end")


def varint(data, pos):
    value = 0
    for shift in range(0, 70, 7):
        b = data[pos]
        pos += 1
        value |= (b & 127) << shift
        if b < 128:
            return value, pos
    raise ValueError("Invalid MVT integer")


def fields(data):
    pos = 0
    while pos < len(data):
        code, pos = varint(data, pos)
        val, pos = varint(data, pos)
        if code & 7 == 2:
            end = pos + val
            check(end <= len(data), "truncated MVT")
            yield code >> 3, data[pos:end]
            pos = end
        elif code & 7 == 0:
            yield code >> 3, val
        else:
            raise ValueError("Unexpected MVT field")


def buildings(buf, minimum, counts):
    [(key, tile)] = fields(gzip.decompress(buf))
    check(key == 3, "MVT tile")
    items, keys, values = [], [], []
    types = {}
    for field, val in fields(tile):
        if field == 2:
            items.append(val)
        elif field == 3:
            keys.append(val)
        elif field == 4:
            [(t, v)] = fields(val)
            check(t == 5, "numeric building attribute")
            values.append(v)
        else:
            types[field] = val
    check(types == {15: 2, 1: b"city", 5: 8192} and items, "city layer")
    check({b"h", b"k"} <= set(keys) <= {b"h", b"k", b"p"}, "attribute allowlist")
    for item in items:
        obj = dict(fields(item))
        geometry = obj[4]
        check(obj[3] == 3 and geometry[0] == 9 and geometry[-1] == 15, "closed polygon")
        tags = obj[2]
        info = {}
        pos = 0
        while pos < len(tags):
            k, pos = varint(tags, pos)
            v, pos = varint(tags, pos)
            info[keys[k]] = values[v]
        h, k, p = info[b"h"], info[b"k"], info.get(b"p", 0)
        check(k in (1, 2, 3) and minimum <= h + p <= 6000 and (not p or (k == 1 and h)), "height")
        check(counts.setdefault(obj[1], (h, k, p)) == (h, k, p), "inconsistent split structure")


def verify(preview=False):
    report = json.loads(((ROOT / ".work" if preview else EVIDENCE) / "scene.json").read_bytes())
    path = (ROOT / ".work" if preview else ROOT / "web") / "hk-scene.bin"
    check(report["bytes"] == path.stat().st_size and sha(path) == report["sha256"], "archive hash")
    check(
        report["inputSHA256"] == "d28c99c30a1a696ed23f4d762d1c4a71e5646cfcb9a89b99bc027ad36de67562",
        "CSDI input",
    )
    for name, key in [("terrain.npz", "terrainSHA256"), ("projection.json", "projectionSHA256")]:
        check(sha(ROOT / "data" / "city" / name) == report[key], "hydraulic source " + name)
    tiles = set()
    totals = Counter()
    seen = {str(z): {} for z in range(9, 15)}
    block = report["buildings"]
    with path.open("rb") as stream:
        check(stream.read(8) == b"TIDE3D02", "version")
        while raw := stream.read(HEADER.size):
            kind, z, x, y, n = HEADER.unpack(raw)
            key = (kind, z, x, y)
            check(key not in tiles and x < 2**z and y < 2**z and kind in (0, 1, 2, 3), "tile key")
            tiles.add(key)
            totals[kind, z] += 1
            buf = stream.read(n)
            check(n and len(buf) == n, "tile length")
            if kind == 2:
                buildings(buf, block["zooms"][str(z)]["minimumDM"], seen[str(z)])
            else:
                png(buf, 1024 if kind == 3 else 256)
    check((0, 0, 0, 0) in tiles and (3, 0, 0, 0) in tiles, "fallback tiles")
    actual = {}
    for z, r in seen.items():
        spec = block["zooms"][z]
        actual[z] = len(r)
        check(
            totals[2, int(z)] == spec["tiles"] and len(r) <= spec["records"], "city tile coverage"
        )
    check(all(totals[1, int(z)] == n for z, n in report["terrain"].items()), "terrain pyramid")
    check(totals[3, 14] == report["light"]["tiles"] == 324 and len(tiles) == 1354, "tile coverage")
    check(
        actual == {"9": 1776, "10": 5924, "11": 12886, "12": 33119, "13": 143497, "14": 341716},
        "visible IDs",
    )
    leaf = seen["14"]
    check(
        all(leaf.get(i) == v for part in seen.values() for i, v in part.items()), "zoom consistency"
    )
    check(sum(p > 0 for h, k, p in leaf.values()) == block["onPodium"] == 11206, "podium support")
    tall = sum(h > 0 for h, k, p in leaf.values())
    print("Scene", len(tiles), "tiles. Unique building IDs by zoom", actual)
    print(
        "Measured",
        tall,
        "flat",
        len(leaf) - tall,
        "supported",
        sum(p > 0 for h, k, p in leaf.values()),
    )
    check(max(h for h, k, p in leaf.values()) == block["heightMaxDM"], "height peak")
    check(block["measured"] + block["flat"] == block["records"] == 341716, "source size")
    check(len(leaf) == block["records"] and tall == block["measured"], "geometry coverage")

    if not preview:
        check_rendering()


def check_rendering():
    """Check the public browser evidence and pin it to the delivered UI."""
    case = json.loads((EVIDENCE / "scene-check.json").read_bytes())
    files = case["sources"]
    check(
        {
            "web/hk-scene.bin",
            "web/tide.js",
            "ui/terrain.js",
            "ui/stationMap.js",
            "ui/mapProjection.js",
            "ui/cityMaterials.js",
            "tools/scene_check.cjs",
        }.issubset(files),
        "render source coverage",
    )
    for name, digest in files.items():
        path = (ROOT / name).resolve()
        check(
            path.is_relative_to(ROOT) and sha(path) == digest, "changed render dependency " + name
        )
    check(case["errors"] == [] and case["sceneLoads"] == 1, "fixed public scene download")
    views = case["views"]
    check(
        [v["id"] for v in views]
        == ["harbour", "central", "flat", "restored", "dark", "yuen-long", "sha-tin", "territory"],
        "view list",
    )
    for view in views:
        flat = view["id"] == "flat"
        check(view["up"] == (not flat) and not view["errors"] and view["layers"], "depth state")
        check(
            view["cached"] and view["count"] == 88 and 0 <= view["peak"] < 0.005, "ground transform"
        )
        check(view["ring"] >= 28 and 0 <= view["distance"] < 2, "rain cell projection")
        check(view["textures"] >= 16 and (view["walls"] == 0) == flat, "walls and materials")
        check((view["pitch"] == 0) == flat, "pitch")
    check(views[1]["highest"] > 200 and views[1]["peakHeight"] > 400, "central elevation")
    check(views[0]["theme"] == "day" and views[4]["theme"] == "night", "theme pair")
    parts = {n["mode"]: n for n in case["networks"]}
    check(len(case["networks"]) == 2, "survey test cases")
    for mode, links in (("supply", 62709), ("drain", 135248)):
        row = parts[mode]
        check(
            row["links"] == links
            and row["stations"] == (links + 1) // 2
            and 0 <= row["maxMetres"] < 0.02,
            "station anchoring",
        )
    print("Eight camera checks and both survey partitions verified")


if __name__ == "__main__":
    import sys

    verify("--preview" in sys.argv)
