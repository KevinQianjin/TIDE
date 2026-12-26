"""Create map annotations, HKO weather snapshots, and a public asset index."""

import json
import numpy as np
from geo import DATA, HKRAW, WEB, HK, DISTRICTS, packet, read, save, sh, xy
import re
import sqlite3


def title(s):
    if not s:
        return ""
    if any(k.islower() for k in s):
        return s
    return re.sub(
        r"\b(Hk|Mtr|Lrt|Dsd|Ive|Po|Ts|Hkstp|Stt|Ymca)\b",
        lambda a: a[0].upper() if a[0] != "Po" else "Po",
        s.title(),
    )


def clean(s):
    return re.sub(r"\s*－\s*", "・", s.strip()).replace("  ", " ") if s else ""


def street(g, c):
    p = [i for i, n in enumerate(c["CHINESESTREETNAME"]) if n]
    return sh.STRtree(g[p]), [
        (clean(c["CHINESESTREETNAME"][i]), title(c["ENGLISHSTREETNAME"][i])) for i in p
    ]


def focus():
    """Representative search points, not official district seats or pipe positions."""
    centres = {
        "A": (114.15824, 22.28132),
        "B": (114.1731, 22.27898),
        "C": (114.21836, 22.28551),
        "D": (114.15509, 22.25141),
        "E": (114.17149, 22.32010),
        "F": (114.16144, 22.32918),
        "G": (114.18946, 22.32961),
        "H": (114.19407, 22.34178),
        "J": (114.22241, 22.31133),
        "K": (114.10724, 22.37444),
        "L": (113.97523, 22.39381),
        "M": (114.0287, 22.4448),
        "N": (114.12702, 22.50439),
        "P": (114.16541, 22.4502),
        "Q": (114.27352, 22.38215),
        "R": (114.18939, 22.38199),
        "S": (114.12854, 22.36268),
        "T": (113.94081, 22.28873),
    }
    rows = []
    for code, zh, en, shape in DISTRICTS:
        p = centres[code]
        assert shape.contains(sh.Point(xy(*p))), zh
        rows.append([*p, zh, en, 12.4, "admin", code])
    save(WEB / "focus.json", rows)


def labels():
    items = []
    sh.prepare(HK)
    edge = HK.buffer(10)
    sh.prepare(edge)
    for ly in ["PlacePoint", "TransportPoint", "POIPoint", "HydrographyPoly"]:
        gs, c = read(ly)
        for i, g in enumerate(gs):
            k = c["FEATURECODE"][i]
            a, b = clean(c["CHINESENAME"][i]), title(c["ENGLISHNAME"][i])
            if not (a and b) or len(a) > 28:
                continue
            if ly == "POIPoint" and (len(a) < 4 or k in ("TOI", "EES", "TTH", "PAV")):
                continue
            if ly == "TransportPoint" and k == "RDN":
                continue
            v = (
                11
                if k in ("DIS", "TOW")
                else 13
                if k in ("VIL", "MTN", "HIL", "ISL", "BAY", "RIV")
                else 14
                if k in ("EST", "SUS", "LRT", "RTN", "RBN")
                else 16
            )
            if ly == "POIPoint":
                v = 15 if k in ("PAR", "SGD", "SGT") else 16
            x, y = g.centroid.coords[0]
            if not edge.covers(g.centroid):
                continue
            items.append([round(x), round(y), a, b, v, k, 0])
    gs, c = read("road")
    for i in np.argsort(-sh.length(gs)):
        g = gs[i]
        a, b = clean(c["CHINESESTREETNAME"][i]), title(c["ENGLISHSTREETNAME"][i])
        if not (a and b) or g.length < 30:
            continue
        k = c["STREETTYPE"][i]
        for t in np.arange(min(g.length / 2, 230), g.length, 430):
            f = g.interpolate(t)
            a1 = g.interpolate(max(t - 25, 0))
            b1 = g.interpolate(min(t + 25, g.length))
            angle = np.arctan2(a1.y - b1.y, b1.x - a1.x) * 180 / np.pi
            angle = (angle + 90) % 180 - 90
            if not HK.contains(f):
                continue
            items.append(
                [
                    round(f.x),
                    round(f.y),
                    a,
                    b,
                    12 if k == "Highway" else 14 if k == "Main Road" else 15 if g.length > 120 else 16,
                    "rd",
                    round(angle),
                ]
            )
    items.sort(key=lambda x: (x[4], len(x[2])))
    pts = packet([q[:2] for q in items])
    save(WEB / "places.json", [[*p, *i[2:]] for i, p in zip(items, pts)])
    print("annotations", len(items))


def assets():
    db = sqlite3.connect(DATA / "index.sqlite")
    db.executescript(
        "DROP TABLE IF EXISTS asset;CREATE TABLE asset(id TEXT PRIMARY KEY,lon REAL,lat REAL,kind TEXT,feature TEXT) WITHOUT ROWID;"
    )
    roads, names = street(*read("road"))
    total = 0
    for ly in "pipe mh outfall ch tube catchpit chamber outlet tap mpipe tmh box".split():
        gs, c = read(ly)
        cent = sh.centroid(gs)
        ix = roads.nearest(cent)
        coords = packet(sh.get_coordinates(cent))
        rows = []
        for i, g in enumerate(gs):
            d = {}
            id = str(c["FEAT_NUM"][i])
            for f in [
                "FR_PNT",
                "TO_PNT",
                "WIDTH",
                "HEIGHT",
                "CMPU_LEN",
                "US_IL",
                "DS_IL",
                "CL",
                "IL",
                "MATERIAL",
                "SHAPE_DESCRIPTION",
                "CELL_NUM",
                "TYPE",
            ]:
                if f not in c:
                    continue
                v = c[f][i]
                if v is None:
                    continue
                if not isinstance(v, str):
                    if not np.isfinite(v):
                        continue
                    v = round(float(v), 3)
                d[f] = v
            if cent[i].distance(roads.geometries[ix[i]]) < 160:
                d["street"] = names[ix[i]]
            d["pos"] = coords[i]
            if g.geom_type == "LineString":
                d["path"] = packet(g.coords)
            rows.append((id, *coords[i], ly, json.dumps(d, separators=(",", ":"), ensure_ascii=False)))
        db.executemany("INSERT OR IGNORE INTO asset VALUES(?,?,?,?,?)", rows)
        total += len(rows)
    print("indexed", total, db.execute("SELECT count(*) FROM asset").fetchone())
    db.commit()
    db.close()


def weather():
    a = []
    for k in ["HKO", "archive4", "archive", "archive2", "archive3"]:
        import datetime

        d = np.loadtxt(HKRAW / (k + ".csv"), delimiter=",", skiprows=1)
        issued = str(int(d[0, 0]))
        end = (
            datetime.datetime.strptime(issued, "%Y%m%d%H%M") + datetime.timedelta(minutes=30)
        ).strftime("%Y%m%d%H%M")
        d = d[
            (d[:, 1] == int(end))
            & (d[:, 2] > 22.1)
            & (d[:, 2] < 22.61)
            & (d[:, 3] > 113.77)
            & (d[:, 3] < 114.55)
            & (d[:, 4] >= 0)
        ]
        assert len(d) == 1160 and len(set(map(tuple, d[:, 2:4]))) == len(d)
        a.append(dict(name=k, issued=issued, end=end, samples=np.round(d[:, [3, 2, 4]], 4).tolist()))
    save(DATA / "rain.json", a)


if __name__ == "__main__":
    focus()
    labels()
    assets()
    weather()
