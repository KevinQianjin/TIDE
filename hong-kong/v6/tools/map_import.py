"""Assemble the full territory iB5000 map, retaining the earlier detail in its actual footprint."""

from geo import HKRAW, HK, RAW, fgdb, readjson, read, sh, dump, ROOT, pg, DATA, save
import numpy as np
import time
from collections import defaultdict, Counter
import sys

LAYERS = (
    "BuildingPoly",
    "HydrographyPoly",
    "HydrographyLine",
    "LandCoverPoly",
    "POIPoly",
    "POIPoint",
    "PlacePoint",
    "PlacePoly",
    "SpotPoint",
    "PedNBikePoly",
    "RailPoly",
    "RailLine",
    "RoadPoly",
    "ContourLine",
    "TransportPoint",
)
FIELDS = (
    "FEATURECODE",
    "CHINESENAME",
    "ENGLISHNAME",
    "SPOTHEIGHT",
    "CONTOURVALUE",
    "CONTOUR",
    "DATALEVEL",
    "DATASTATUS",
)


def add_detail():
    # Existing high-resolution Land Department sheets apply only at Yuen Long.
    former = ROOT.parent / "data" / "YuenLong.gpkg"
    for name, typ in pg.list_layers(former):
        if not (name == "detailed" or name.startswith("HD_")):
            continue
        data, columns = read(name, former)
        dump(name, data, columns)
    (DATA / "raw" / "TungShingLei-trace.json").write_bytes(
        (ROOT.parent / "data/zones/w000.json").read_bytes()
    )


def collect(wait=False):
    cat = readjson(HKRAW / "b5.json")
    names = sorted(q["attributes"]["SHEETNO"] for q in cat["features"])
    assert len(names) == len(set(names)) == 193
    missing = set(names)
    rim = HK.buffer(210)
    sh.prepare(rim)
    chunks = defaultdict(dict)
    start = time.monotonic()
    while missing:
        available = [
            q
            for q in sorted(missing)
            if (RAW / (q + ".zip")).is_file() or (HKRAW / "b5" / (q + ".zip")).is_file()
        ]
        if not available:
            if not wait or time.monotonic() - start > 2700:
                raise RuntimeError(f"Missing sheets {sorted(missing)}")
            time.sleep(3)
            continue
        for name in available:
            path = fgdb(name)
            layers = set(v[0] for v in pg.list_layers(path))
            for k in LAYERS:
                if k not in layers:
                    continue
                g, c = read(k, path)
                if len(g) == 0:
                    continue
                mask = ~sh.is_empty(g) & ~sh.is_missing(g) & sh.intersects(rim, g)
                if not mask.any():
                    continue
                chunks[k][name] = (g[mask], {key: v[mask] for key, v in c.items() if key in FIELDS})
            missing.remove(name)
            if not len(missing) % 10:
                print(
                    "Sheets read",
                    len(names) - len(missing),
                    len(names),
                    round(time.monotonic() - start, 1),
                    flush=True,
                )
    result = {}
    for layer in LAYERS:
        parts = chunks.pop(layer)
        pairs = [parts[k] for k in sorted(parts)]
        features = np.concatenate([a[0] for a in pairs])
        fields = sorted(set.intersection(*(set(q[1]) for q in pairs)))
        fields = {name: np.concatenate([v[1][name] for v in pairs]) for name in fields}
        if layer == "BuildingPoly" or layer == "HydrographyPoly":
            print(layer, Counter(fields["FEATURECODE"]).most_common(12), flush=True)
        dump(layer, features, fields)
        result[layer] = dict(features=len(features), sheetsWithFeatures=len(parts))
    save(ROOT / "reports/city/map-layers.json", result)
    print("Map layers complete", round(time.monotonic() - start, 1), flush=True)


if __name__ == "__main__":
    if "--no-detail" not in sys.argv:
        add_detail()
    if "--detail-only" not in sys.argv:
        collect("--wait" in sys.argv)
