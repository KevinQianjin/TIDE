"""HK1980 spatial build utilities. The simulator never imports GDAL."""

import sys
import os
import warnings
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / ".work/gis"))
sys.path.insert(0, str(ROOT / "app"))
os.environ.update(PROJ_NETWORK="OFF", GDAL_PAM_ENABLED="NO", CPL_TMPDIR=str(ROOT / ".work/temp"))
# Dependency lookup must use the isolated GIS wheels configured above.
import numpy as np  # noqa: E402
import shapely as sh  # noqa: E402
import pyogrio as pg  # noqa: E402
from pyproj import Transformer  # noqa: E402

warnings.filterwarnings("ignore", message="Measured .*")
warnings.filterwarnings("ignore", message="organizePolygons.*")
DATA = ROOT / "data"
RAW = ROOT.parent / "data" / "raw"
HKRAW = DATA / "raw"
TMP = ROOT / ".work"
DB = DATA / "HongKong.gpkg"
WEB = ROOT / "web"
xy = Transformer.from_crs(4326, 2326, always_xy=True).transform
ll = Transformer.from_crs(2326, 4326, always_xy=True).transform
merc = Transformer.from_crs(2326, 3857, always_xy=True).transform


def packet(points, precision=6):
    return np.round(np.column_stack(ll(*np.array(points).T)), precision).tolist()


def readjson(f):
    return json.loads(Path(f).read_text(encoding="utf-8-sig"))


def save(f, data):
    Path(f).parent.mkdir(parents=True, exist_ok=True)
    Path(f).write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf8"
    )


def district_shapes():
    features = readjson(RAW / "hk-districts.json")["features"]
    districts = []
    for f in features:
        p = f["properties"]
        g = sh.set_precision(sh.transform(sh.geometry.shape(f["geometry"]), xy, interleaved=False), 0.01)
        districts.append((p["地區號碼"], p["地區"], p["District"], g))
    return sorted(districts)


DISTRICTS = district_shapes()
HK = sh.union_all([d[3] for d in DISTRICTS])
assert HK.is_valid and len(DISTRICTS) == 18
YL = HK


def fgdb(name):
    p = RAW / (name + ".zip")
    if not p.exists():
        p = HKRAW / "b5" / (name + ".zip")
    z = zipfile.ZipFile(p)
    g = next(f.split(".gdb/")[0] + ".gdb" for f in z.namelist() if ".gdb/" in f)
    return "/vsizip/" + p.resolve().as_posix() + "/" + g


def read(ly, src=DB, **kw):
    m, f, g, c = pg.raw.read(src, layer=ly, force_2d=True, **kw)
    return sh.from_wkb(g), dict(zip(m["fields"], c))


def dump(ly, g, c, src=DB):
    print(ly, len(g), flush=True)
    if not len(g):
        return
    geo_type = sh.get_type_id(g)
    tp = (
        {
            0: "Point",
            1: "LineString",
            3: "Polygon",
            4: "MultiPoint",
            5: "MultiLineString",
            6: "MultiPolygon",
        }.get(int(geo_type[0]), "Unknown")
        if np.all(geo_type == geo_type[0])
        else "Unknown"
    )
    pg.raw.write(
        src,
        sh.to_wkb(g),
        [np.asarray(v) for v in c.values()],
        list(c),
        layer=ly,
        driver="GPKG",
        geometry_type=tp,
        crs="EPSG:2326",
        nan_as_null=True,
        layer_options={"SPATIAL_INDEX": "YES"},
    )


def terrain():
    d = np.load(DATA / "elevation.npz")
    z = d["z"]

    def grid(x, y):
        ix = np.round((np.array(x) - d["x0"]) / 5).astype(int).clip(0, z.shape[1] - 1)
        iy = np.round((d["y0"] - np.array(y)) / 5).astype(int).clip(0, z.shape[0] - 1)
        return z[iy, ix]

    return grid
