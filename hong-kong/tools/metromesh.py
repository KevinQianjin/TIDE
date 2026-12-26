"""Offline Hong Kong hydraulic network. All spatial operations use the actual HK1980 grid.
No dependency on the old 49 drainage windows. The only plan registration reused
is the reference alignment of Figure 3 at Tung Shing Lei.
"""

from collections import Counter, defaultdict
import json
import gzip
import math
import sys
import time
import numpy as np
from geo import read, sh, xy, ll, HK, DATA, ROOT, save, DISTRICTS, HKRAW, readjson, WEB
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
import networkx as nx
from shapely.ops import substring
from places import clean, title, street

D = DATA / "city"
D.mkdir(exist_ok=True)
REPORT = ROOT / "reports" / "city"
REPORT.mkdir(exist_ok=True, parents=True)
TMP = ROOT / ".work"
dem = np.load(DATA / "elevation.npz")
X, Y = float(dem["x0"]), float(dem["y0"])
H, W = dem["z"].shape
roads, rc = read("road")
roadtree, roadnames = street(roads, rc)
settles, sc = read("PlacePoint")
valid = [
    j
    for j, v in enumerate(sc["FEATURECODE"])
    if v in ("VIL", "EST", "DIS", "SUS") and sc["CHINESENAME"][j] and sc["ENGLISHNAME"][j]
]
settlements = sh.STRtree(settles[valid])


def places(coords):
    pts = sh.points(coords)
    r, e = roadtree.nearest(pts), settlements.nearest(pts)
    near = sh.distance(pts, roadtree.geometries[r]) < 155
    return [
        roadnames[i] if ok else (clean(sc["CHINESENAME"][valid[j]]), title(sc["ENGLISHNAME"][valid[j]]))
        for ok, i, j in zip(near, r, e)
    ]


def snapgrid(pts):
    x, y = np.asarray(pts).T
    u = np.rint((x - X) / 5).astype(int).clip(1, W - 2)
    v = np.rint((Y - y) / 5).astype(int).clip(1, H - 2)
    return v, u


def landmask(geos):
    # Sample every actual 5 m cell centre. Exact treatment of interior rings,
    # narrow gaps, holes, tile boundaries and sub-pixel street polygons.
    out = np.zeros((H, W), dtype=bool)
    gx = X + np.arange(W) * 5
    gy = Y - np.arange(H) * 5
    parts = sh.get_parts(geos)
    bounds = sh.bounds(parts)
    sh.prepare(parts)
    ij = np.column_stack(
        [
            np.ceil((bounds[:, 0] - X) / 5),
            np.ceil((Y - bounds[:, 3]) / 5),
            np.floor((bounds[:, 2] - X) / 5) + 1,
            np.floor((Y - bounds[:, 1]) / 5) + 1,
        ]
    ).astype(int)
    for g, (u, v, r, b) in zip(parts, ij):
        u, v, r, b = max(0, u), max(0, v), min(W, r), min(H, b)
        if u >= r or v >= b:
            continue
        out[v:b, u:r] |= sh.intersects_xy(g, gx[None, u:r], gy[v:b, None])
    return out


def transform():
    # Cubic local approximation in both directions, independently tested.
    def basis(q):
        x, y = q.T
        return np.stack(
            [np.ones(len(x)), x, y, x * x, x * y, y * y, x**3, x * x * y, x * y * y, y**3], axis=1
        )

    rx = np.linspace(0, W, 40)
    ry = np.linspace(0, H, 33)
    x, y = np.meshgrid(X + 5 * rx, Y - 5 * ry)
    a = np.c_[x.ravel(), y.ravel()]
    b = np.array(ll(*a.T)).T
    o = np.round(a.mean(0), 1)
    p = np.round(b.mean(0), 6)
    inv = np.linalg.lstsq(basis(b - p), a - o, rcond=None)[0]
    fwd = np.linalg.lstsq(basis((a - o) * 0.0001), b - p, rcond=None)[0]
    rng = np.random.default_rng(332)
    k = np.c_[X + 5 * rng.random(50000) * W, Y - 5 * rng.random(50000) * H]
    m = np.array(ll(*k.T)).T
    err = np.max(np.linalg.norm(k - o - basis(m - p) @ inv, axis=1))
    err2 = np.max(np.linalg.norm((m - p - basis((k - o) * 0.0001) @ fwd) * 110800, axis=1))
    print("Projection error m", err, err2, flush=True)
    assert err < 0.035 and err2 < 0.035
    rings = [np.round(sh.get_coordinates(c), 2).tolist() for c in (HK.exterior, *HK.interiors)]
    return dict(
        grid=[X, Y, W, H],
        origin=o.tolist(),
        geo=p.tolist(),
        inv=inv.tolist(),
        fwd=fwd.tolist(),
        maxErrorM=max(err, err2),
        boundary=rings,
        districts=[
            dict(code=code, name=[zh, en], ring=np.round(sh.get_coordinates(shape.exterior), 2).tolist())
            for code, zh, en, shape in DISTRICTS
        ],
    )


def terrain():
    params = transform()
    save(D / "projection.json", params)
    print("Masking district, buildings and roadways", flush=True)
    area = landmask([HK])
    detail, dc = read("detailed")
    buildings = read("BuildingPoly")[0]
    hdmask = landmask(detail)
    walls = landmask(buildings) & ~hdmask
    walls |= landmask(read("HD_Building")[0]) & hdmask
    paved = landmask(read("RoadPoly")[0])
    # Keep roads along walls open in the 5 m representation except in building interiors.
    paved &= ~walls
    sea, sc = read("HydrographyPoly")
    receiving = landmask(sea[np.isin(sc["FEATURECODE"], ["SEF", "RES", "PON", "STO"])]) & ~paved & ~walls
    print("Raster count", area.sum(), walls.sum(), paved.sum(), receiving.sum(), flush=True)
    z = dem["z"].copy()
    # Remaining NoData cells represent open water or areas outside the terrain source.
    receiving |= ~np.isfinite(z) & ~paved & ~walls
    z = np.nan_to_num(z, nan=0, copy=False)
    z = gaussian_filter(z, 1.4)
    # Blend residuals from point elevations and manhole covers on a 20 m bandwidth.
    delta = np.zeros_like(z)
    weight = np.zeros_like(z)
    for k, f in [("SpotPoint", "SPOTHEIGHT"), ("HD_SpotHeight", "elev"), ("mh", "CL")]:
        g, c = read(k)
        j, i = snapgrid(sh.get_coordinates(g))
        diff = c[f] - z[j, i]
        ok = np.isfinite(diff) & (np.abs(diff) < 6)
        np.add.at(delta, (j[ok], i[ok]), diff[ok])
        np.add.at(weight, (j[ok], i[ok]), 1)
    z += gaussian_filter(delta, 4) / (gaussian_filter(weight, 4) + 0.00075)
    z[paved] -= 0.09
    flags = walls.astype("u1") | (paved.astype("u1") << 1) | ((~area | receiving).astype("u1") << 2)
    flags[:, 0] = flags[:, -1] = flags[0, :] = flags[-1, :] = 4
    # Elevation in centimetres, shifted by 10 m, uint32 covers Tai Mo Shan.
    np.savez_compressed(
        D / "terrain.npz", elevation=np.rint(np.clip(z + 10, 0, 1500) * 100).astype("u4"), flags=flags
    )
    print("Saved 5 m terrain", time.ctime(), flush=True)


def arrays():
    with np.load(D / "terrain.npz") as a:
        return a["elevation"].astype("f") * 0.01 - 10, a["flags"]


def exchange(pts, flags):
    y, x = snapgrid(pts)
    ix = np.flatnonzero((flags[y, x] & 5) != 0)
    yy, xx = y.copy(), x.copy()
    # Find the nearest open urban cell. Receiving waters near outfalls are
    # transparent sinks, not impervious buildings.
    for k in ix:
        a, b = y[k], x[k]
        for rad in (4, 12, 30, 60):
            v = max(1, a - rad)
            u = max(1, b - rad)
            z = flags[v : a + rad + 1, u : b + rad + 1]
            mask = (z & 5) == 0
            if not np.any(mask):
                continue
            j, i = np.nonzero(mask)
            j += v
            i += u
            nearest = np.argmin(np.square(j - a) + np.square(i - b) - 0.4 * ((flags[j, i] & 2) > 0))
            yy[k], xx[k] = j[nearest], i[nearest]
            break
    # Open channels and receiving waters far from the bank must drain into
    # the receiver instead of moving overflow onto a distant street.
    far = ((flags[y, x] & 4) != 0) & (np.hypot(yy - y, xx - x) > 3)
    yy[far], xx[far] = y[far], x[far]
    return yy * W + xx, np.hypot(yy - y, xx - x) * 5


def service_area(pts, flags, limit=72):
    # Mutually exclusive 5 m Thiessen cells. Source regions never overlap.
    tr = cKDTree(pts)
    counts = np.zeros((3, len(pts)))
    assignment = np.full((H, W), -1, dtype=np.int32)
    for j in range(0, H, 48):
        part = flags[j : j + 48]
        jj, ii = np.nonzero((part & 4) == 0)
        jj += j
        dist, site = tr.query(np.c_[X + 5 * ii, Y - 5 * jj], distance_upper_bound=limit, workers=4)
        bits = flags[jj, ii]
        assignment[jj, ii] = np.where(site < len(pts), site, -1)
        for k, mark in enumerate([None, 1, 2]):
            subset = site if mark is None else site[(bits & mark) > 0]
            counts[k] += np.bincount(subset, minlength=len(pts) + 1)[: len(pts)]
    return counts * 25, assignment


def nearest_pairs(mid):
    pts = np.asarray(mid)
    n = len(pts)

    # Geographic bisection with even partitions. Odd topology has one isolated reference pan.
    def split(ix):
        if len(ix) == 2:
            return [ix]
        u = pts[ix]
        dim = int(np.ptp(u, 0).argmax())
        order = ix[np.argsort(u[:, dim], kind="stable")]
        half = max(2, 2 * (len(order) // 4))
        return split(order[:half]) + split(order[half:])

    result = split(np.arange(n - (n % 2)))
    if n % 2:
        result.append([n - 1, -1])
    return np.array(result, dtype=np.int32)


def write_network(mode, geom, attrs, node, net, meta):
    n = len(geom)
    paths = np.array(geom, dtype=object)
    mid = sh.get_coordinates(sh.line_interpolate_point(paths, 0.5, normalized=True))
    named = places(mid)
    names = []
    it = {}
    lonlat = np.array(ll(*mid.T)).T
    grouper = nearest_pairs(mid)
    nice = sh.simplify(paths, 0.24, preserve_topology=False)
    g = sh.transform(nice, ll, interleaved=False)
    polys, which = sh.get_coordinates(g, return_index=True)
    polys = np.round(polys, 7)
    ix = np.cumsum(np.bincount(which, minlength=n))
    start = 0
    for j, a in enumerate(attrs):
        name = tuple(named[j])
        if name not in it:
            it[name] = len(names)
            names.append(name)
        a.update(
            n=it[name],
            x=round(lonlat[j, 0], 7),
            y=round(lonlat[j, 1], 7),
            g=polys[start : ix[j]].tolist(),
        )
        start = ix[j]
    assert len(set(v["id"] for v in attrs)) == len(attrs) == n
    # District attributes are search and coverage metadata only.
    districts = np.full(n, -1, dtype=int)
    for j, (_, _, _, shape) in enumerate(DISTRICTS):
        sh.prepare(shape)
        districts[sh.intersects_xy(shape, mid[:, 0], mid[:, 1])] = j
    for i in np.flatnonzero(districts < 0):
        districts[i] = np.argmin([path.distance(sh.Point(mid[i])) for _, _, _, path in DISTRICTS])
    for rec, dist in zip(attrs, districts):
        rec["region"] = int(dist)
    meta["districts"] = [
        dict(code=code, name=[zh, en], links=int((districts == i).sum()))
        for i, (code, zh, en, _) in enumerate(DISTRICTS)
    ]
    # Synthetic links are separately searchable in the street-based supply model.
    z = dict(mode=mode, version=3, links=attrs, names=names, nodes=node, summary=meta)
    raw = json.dumps(z, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf8")
    (D / (mode + ".json.gz")).write_bytes(gzip.compress(raw, compresslevel=6, mtime=0))
    np.savez_compressed(D / (mode + ".npz"), mid=mid, lonlat=lonlat, pairs=grouper, **net)
    np.savez_compressed(D / (mode + "_survey.npz"), scale=net["scale"], mid=mid, pairs=grouper)
    save(REPORT / (mode + ".json"), meta)
    print(mode, "links", n, "bytes", len(raw), "summary", json.dumps(meta)[:900], flush=True)


def drains():
    z, flags = arrays()
    geom = []
    rows = []
    coords = []
    for k in ("pipe", "mpipe", "tube", "ch"):
        g, c = read(k)
        for j in sorted(range(len(g)), key=lambda i: c["FEAT_NUM"][i]):
            item = {}
            for label in (
                "FEAT_NUM",
                "WIDTH",
                "HEIGHT",
                "CELL_NUM",
                "US_IL",
                "DS_IL",
                "CMPU_LEN",
                "SHAPE_DESCRIPTION",
                "FR_PNT",
                "TO_PNT",
            ):
                val = c[label][j] if label in c else None
                if isinstance(val, np.generic):
                    val = val.item()
                item[label] = val if not isinstance(val, float) or np.isfinite(val) else None
            item["kind"] = k
            rows.append(item)
            geom.append(g[j])
            coords.extend([g[j].coords[0], g[j].coords[-1]])
    points = np.array(coords)
    n = len(rows)
    known = defaultdict(list)
    named = []
    labels = []
    sid = np.full(n * 2, -1, dtype=int)
    anomalies = []
    sparse = []
    for i, r in enumerate(rows):
        for j, label in enumerate(("FR_PNT", "TO_PNT")):
            k = i * 2 + j
            code = r[label]
            if not code:
                sparse.append(k)
                continue
            group = next((v for v in known[code] if math.dist(points[k], named[v]) <= 2), None)
            if group is None:
                if known[code]:
                    anomalies.append((r["FEAT_NUM"], label, code))
                group = len(labels)
                named.append(points[k])
                labels.append(code)
                known[code].append(group)
            sid[k] = group
    original = len(labels)
    # Null keys are never shared. Accept an unambiguous coincident endpoint, not
    # the nearest manhole across a street. Unresolved endpoints remain separate.
    tree = cKDTree(np.array(named))
    for k in sparse:
        cand = tree.query_ball_point(points[k], 0.35)
        if len(cand) == 1 and sid[k ^ 1] != cand[0]:
            sid[k] = cand[0]
        else:
            sid[k] = len(named)
            named.append(points[k])
            labels.append("~" + str(k))
    a = sid[::2]
    b = sid[1::2]
    m = len(named)
    # A self-return in the published box-culvert data is represented as
    # a closed link. It stores volume, has no net transfer and adds no false terminal.
    assert np.all(sid >= 0)
    nt = np.array(named)
    y, x = snapgrid(nt)
    ground = z[y, x].astype(float)
    well, mc = read("mh")
    matches = {k: i for i, k in enumerate(mc["FEAT_NUM"]) if np.isfinite(mc["CL"][i])}
    cover = np.full(m, np.nan)
    for j, k in enumerate(labels):
        if k in matches:
            q = matches[k]
            if math.dist(well[q].coords[0], nt[j]) <= 2:
                cover[j] = mc["CL"][q]
    ground = np.where(np.isfinite(cover), cover, ground)
    specs = []
    length = []
    width = []
    height = []
    barrels = []
    rough = []
    form = []
    attrs = []
    for i, r in enumerate(rows):
        kind = r["kind"]
        circular = r["SHAPE_DESCRIPTION"] == "Circular"
        d = r["WIDTH"] or {"pipe": 525, "mpipe": 900, "tube": 3500, "ch": 400}[kind]
        h = (
            d
            if circular
            else r["HEIGHT"]
            or (max(350, min(d * 1.05, 2400)) if kind == "ch" else min(2600, max(1200, d * 0.65)))
        )
        up, dn = r["US_IL"], r["DS_IL"]
        count = max(1, int(r["CELL_NUM"] or 1))
        le = max(0.2, r["CMPU_LEN"] or geom[i].length)
        bits = (
            int(not r["WIDTH"])
            + 2 * int(not circular and not r["HEIGHT"])
            + 4 * int(up is None)
            + 8 * int(dn is None)
            + 16 * int(not r["FR_PNT"])
            + 32 * int(not r["TO_PNT"])
        )
        if (r["FR_PNT"] and len(known[r["FR_PNT"]]) > 1) or (r["TO_PNT"] and len(known[r["TO_PNT"]]) > 1):
            bits |= 64
        if up is not None and dn is not None and up < dn:
            bits |= 128
        if a[i] == b[i]:
            bits |= 512
        if geom[i].length < 0.01:
            bits |= 1024
        specs.append(bits)
        width.append(max(50, d) * 0.001)
        height.append(max(50, h) * 0.001)
        length.append(le)
        barrels.append(count)
        rough.append(0.017 if kind == "ch" else 0.013)
        form.append(0 if circular else 2 if kind == "ch" else 1)
        attrs.append(
            dict(
                id=r["FEAT_NUM"],
                a=int(a[i]),
                b=int(b[i]),
                l=round(le, 2),
                d=round(d),
                h=round(h),
                f=bits,
                k=kind,
                w=count,
                u=up,
                v=dn,
            )
        )
    length, width, height, barrels, form, rough = map(
        np.array, (length, width, height, barrels, form, rough)
    )
    u = np.array([r["US_IL"] for r in rows], float)
    v = np.array([r["DS_IL"] for r in rows], float)
    # Preserve raw record values for inspection but do not simulate impossible
    # inverts far above the ground at a street (including 99.99 placeholders).
    suspect_u = np.isfinite(u) & ((u > ground[a] + 4.0) | (u < -70.0))
    suspect_v = np.isfinite(v) & ((v > ground[b] + 4.0) | (v < -70.0))
    for i in np.flatnonzero(suspect_u | suspect_v):
        attrs[i]["f"] |= 256
    u[suspect_u] = np.nan
    v[suspect_v] = np.nan
    minbase = height + np.where(form == 2, 0.02, 0.7)
    # A missing datum is estimated; it never changes recorded endpoints.
    anchored = np.full(m, np.inf)
    np.minimum.at(anchored, a, np.where(np.isfinite(u), u, np.inf))
    np.minimum.at(anchored, b, np.where(np.isfinite(v), v, np.inf))
    iu = np.where(np.isfinite(u), u, np.minimum(ground[a] - minbase, anchored[a]))
    iv = np.where(np.isfinite(v), v, np.minimum(ground[b] - minbase, anchored[b]))
    slope = ((iu - iv) / length).clip(0.0005, 0.07)
    depth = np.full(m, -np.inf)
    np.maximum.at(depth, a, height)
    np.maximum.at(depth, b, height)
    inv = np.full(m, np.inf)
    np.minimum.at(inv, a, iu)
    np.minimum.at(inv, b, iv)
    free = np.clip(ground - inv - depth, 0.12, 4.0)
    channel = np.zeros(m, dtype=bool)
    channel[a[form == 2]] = True
    channel[b[form == 2]] = True
    free[channel] = np.minimum(0.15, free[channel])
    top = inv + depth + free
    np.maximum.at(top, a, iu + height + 0.02)
    np.maximum.at(top, b, iv + height + 0.02)
    section = np.where(form == 0, np.pi * width**2 / 4, width * height)
    wetted = np.where(
        form == 0, np.pi * width, np.where(form == 1, 2 * (width + height), width + 2 * height)
    )
    cap = section * barrels * (section / wetted) ** (2 / 3) * np.sqrt(slope) / rough
    gross = length * section * barrels
    graph = nx.MultiDiGraph()
    graph.add_nodes_from(range(m))
    graph.add_edges_from(zip(a, b))
    components = sorted(
        nx.weakly_connected_components(graph),
        key=lambda c: (-sum(graph.out_degree(k) for k in c), min(c)),
    )
    order = np.zeros(m, dtype=np.int32)
    for i, part in enumerate(components):
        order[list(part)] = i
    sink = np.array([graph.out_degree(i) == 0 for i in range(m)])
    # Mark closed cycles explicitly, never create a false sea connection.
    cyc = [t for t in nx.strongly_connected_components(graph) if len(t) > 1]
    extra = Counter()
    for i, q in enumerate(attrs):
        q["c"] = int(order[a[i]])
        q["o"] = round(float(cap[i]), 5)
        extra[q["c"]] += 1
    print(
        "Storm graph",
        n,
        m,
        len(components),
        "orphan ends",
        m - original,
        "strong cycles",
        len(cyc),
        flush=True,
    )
    outlets = np.array([s.startswith(("SOF", "SNF")) for s in labels], bool)
    service = np.flatnonzero(~sink)
    area = np.zeros(m)
    imperv = np.zeros(m)
    (count, wall, road), region = service_area(nt[service], flags, 62)
    lut = np.r_[service, -1].astype("i4")
    for i in range(0, H, 256):
        region[i : i + 256] = lut[region[i : i + 256]]
    np.savez_compressed(D / "basins.npz", basin=region)
    area[service] = count
    imperv[service] = 0.45 + 0.48 * (wall + road) / np.maximum(count, 25)
    del region
    source, dist = exchange(nt, flags)
    local = np.column_stack(ll(*nt.T))
    nodes = [
        [
            round(pt[0], 7),
            round(pt[1], 7),
            "" if s.startswith("~") else s,
            round(t, 3),
            round(base, 3),
            round(lev, 2) if np.isfinite(lev) else None,
            int(stop),
        ]
        for pt, s, t, base, lev, stop in zip(local, labels, top, inv, cover, sink)
    ]
    meta = dict(
        links=n,
        nodes=m,
        components=len(components),
        largest=max(extra.values()),
        openEnds=int(sink.sum()),
        realOutlets=int((sink & outlets).sum()),
        lengthKm=round(sum(length) / 1e3, 2),
        classes=dict(Counter(r["kind"] for r in rows)),
        suspectLevels=int((suspect_u | suspect_v).sum()),
        missing=len(sparse),
        unattached=m - original,
        byCoincidence=len(sparse) - (m - original),
        idConflicts=len(anomalies),
        cycles=len(cyc),
        returns=int(np.sum(a == b)),
        coincident=int(np.sum(sh.length(np.array(geom, dtype=object)) < 0.01)),
        badLevels=int(np.sum(np.array(specs) & 12 != 0)),
        estimatedCrossSections=int(np.sum(np.array(specs) & 3 != 0)),
        invertRise=int(np.sum(np.array(specs) & 128 != 0)),
        knownCovers=int(np.isfinite(cover).sum()),
        surfaceMoved=int((dist > 0).sum()),
        over25m=int((dist > 25).sum()),
        maxShiftM=round(dist.max(), 2),
        catchKm2=round(area.sum() / 1e6, 4),
    )
    net = dict(
        a=a.astype("i"),
        b=b.astype("i"),
        node=nt,
        length=length,
        width=width,
        height=height,
        barrels=barrels.astype("i"),
        shape=form.astype("i"),
        slope=slope,
        section=section * barrels,
        rough=rough,
        gross=gross,
        cap=cap,
        inv=inv,
        iu=iu,
        iv=iv,
        top=top,
        sink=sink,
        component=order,
        area=area,
        imperv=imperv,
        src=source.astype("i"),
        ground=ground,
        offset=dist,
        scale=np.clip((cap / np.median(cap)) ** 0.14, 0.88, 1.12),
    )
    write_network("drain", geom, attrs, nodes, net, meta)


def mains():
    z, flags = arrays()
    ids = {}
    nodes = []
    edges = []
    geoms = []
    labels = []

    def vertex(p, domain="r"):
        x, y = map(float, p[:2])
        k = (domain, round(x * 2), round(y * 2))
        if k not in ids:
            ids[k] = len(nodes)
            nodes.append((x, y))
        return ids[k]

    def link(i, j, g, kind, source, nominal=0):
        if i == j:
            return
        pts = np.array(g.coords)
        pts[0] = nodes[i]
        pts[-1] = nodes[j]
        gg = sh.LineString(pts)
        geoms.append(gg)
        edges.append((i, j, gg.length))
        labels.append((kind, str(source), nominal))

    hist = readjson(HKRAW / "TungShingLei-trace.json")
    for v in hist["links"]:
        g = sh.transform(sh.LineString(v["shape"]), xy, interleaved=False)
        i = vertex(g.coords[0], "plan")
        j = vertex(g.coords[-1], "plan")
        link(i, j, g, v["source"], v["ref"], v["d"])
    nplan = len(nodes)
    print("Plan", nplan, len(edges), flush=True)
    sh.prepare(HK)
    for ix in np.argsort(rc["STREETCENTRELINEID"]):
        if rc["STREETTYPE"][ix] in ("Highway", "Tunnel"):
            continue
        kind = "primary" if rc["STREETTYPE"][ix] == "Main Road" else "street"
        for raw in sh.get_parts(
            roads[ix] if sh.covers(HK, roads[ix]) else sh.intersection(roads[ix], HK)
        ):
            if raw.geom_type != "LineString" or raw.length < 3.5:
                continue
            n = max(1, int(math.ceil((raw.length - 0.01) / 118)))
            if raw.is_ring:
                n = max(n, 3)
            for k in range(n):
                g = substring(raw, k / n, (k + 1) / n, normalized=True) if n > 1 else raw
                if math.dist(g.coords[0], g.coords[-1]) < 1:
                    # Retain loops without a self-edge.
                    parts = [substring(g, u / 3, (u + 1) / 3, normalized=True) for u in range(3)]
                else:
                    parts = [g]
                for path in parts:
                    if math.dist(path.coords[0], path.coords[-1]) < 0.6:
                        continue
                    i = vertex(path.coords[0])
                    j = vertex(path.coords[-1])
                    link(i, j, path, kind, rc["STREETCENTRELINEID"][ix])
    m = len(nodes)
    pts = np.array(nodes)
    # Equal street endpoints form junctions. Never assume a tee just because
    # lines cross on screen. Delaunay candidate links give a short connector
    # tree between actual street components. All connectors are labelled.
    from scipy.spatial import Delaunay

    parts = nx.utils.UnionFind(range(m))
    for i, j, _ in edges:
        parts.union(i, j)
    originally = len(list(parts.to_sets()))
    tri = Delaunay(pts[nplan:])
    cand = set()
    for triad in tri.simplices:
        for j in range(3):
            x, y = triad[j], triad[(j + 1) % 3]
            i, jj = int(min(x, y)) + nplan, int(max(x, y)) + nplan
            if parts[i] != parts[jj]:
                cand.add((math.dist(nodes[i], nodes[jj]), i, jj))
    # Attach original plan at its reference supply end, not at every crossing.
    streetIndex = cKDTree(pts[nplan:])
    dist, ix = streetIndex.query(pts[0])
    cand.add((float(dist), 0, int(ix) + nplan))
    for dist, i, j in sorted(cand):
        if parts[i] == parts[j]:
            continue
        parts.union(i, j)
        link(i, j, sh.LineString([nodes[i], nodes[j]]), "tie", "assumed")
    assert len(list(parts.to_sets())) == 1
    borders = [g.length for (k, r, d), g in zip(labels, geoms) if k == "tie"]
    # Published fresh-water service reservoir points anchor supply. The
    # service connections, heads and active status are scenario assumptions.
    works = readjson(HKRAW / "waterworks-2025.geojson")["features"]
    selected = []
    sources = []
    for asset in works:
        p = asset["properties"]
        if p["Waterworks Installation Type"] != "SR" or p["Water Type"] != "F":
            continue
        east = float(p["Easting"])
        north = float(p["Northing"])
        code = "SR" + str(len(sources) + 1).zfill(3)
        point = np.array([east, north])
        dist, r = streetIndex.query(point)
        v = vertex(point, code)
        selected.append(v)
        streetnode = int(r) + nplan
        assert v == len(nodes) - 1 and dist > 0.1
        link(v, streetnode, sh.LineString([nodes[v], nodes[streetnode]]), "reservoir", code)
        sources.append(
            dict(
                i=len(edges) - 1,
                node=v,
                name=[
                    p["Waterworks Installation Name (Chinese)"],
                    p["Waterworks Installation Name (English)"],
                ],
                code=code,
                point=[round(n, 7) for n in ll(east, north)],
                gap=round(dist, 2),
            )
        )
    m = len(nodes)
    pts = np.array(nodes)
    assert len(sources) == 179
    save(WEB / "reservoirs.json", sources)
    a, b, length = map(np.array, zip(*edges))
    incidence = nx.Graph()
    for idx, (i, j, d) in enumerate(edges):
        if incidence.has_edge(i, j) and incidence[i][j]["length"] <= d:
            continue
        incidence.add_edge(i, j, length=d, idx=idx)
    assert nx.is_connected(incidence) and len(incidence) == m
    print("Street service", m, len(edges), originally, max(borders), flush=True)
    # Allocate nearby footprints once, and add a service allowance by reach length.
    gy, gx = snapgrid(pts)
    elev = z[gy, gx].astype(float)
    bld = np.stack(np.where((flags & 5) == 1), axis=1)
    bldxy = np.c_[X + bld[:, 1] * 5, Y - bld[:, 0] * 5]
    d, site = cKDTree(pts).query(bldxy, distance_upper_bound=80, workers=4)
    support = np.bincount(site, minlength=m + 1)[:m] * 25
    weight = np.bincount(np.r_[a, b], weights=np.tile(length / 2, 2), minlength=m)
    demand = 0.025 + 0.00032 * weight + 0.000118 * support.clip(0, 8500)
    demand[:nplan] *= 0.75
    demand[selected] = 0
    # Sparse shortest-path tree sizes the proxy. All hydraulic loops and
    # ties are retained by EPANET. No path list is materialised per OD pair.
    from scipy.sparse.csgraph import dijkstra

    graph = nx.to_scipy_sparse_array(
        incidence, nodelist=range(m), weight="length", format="csr", dtype=float
    )
    ds, prev, owner = dijkstra(
        graph, directed=False, indices=selected, min_only=True, return_predecessors=True
    )
    assert np.all(np.isfinite(ds))
    print("Reservoirs", len(selected), "maximum service path", round(ds.max(), 2), flush=True)
    served = demand.copy()
    reference = np.zeros(len(edges))
    for j in sorted(range(m), key=ds.__getitem__, reverse=True):
        i = int(prev[j])
        if i < 0:
            continue
        reference[incidence[i][j]["idx"]] = served[j]
        served[i] += served[j]
    standard = np.array(
        [100, 125, 150, 175, 200, 225, 250, 300, 350, 400, 450, 500, 600, 700, 800, 900, 1000, 1200]
    )
    need = np.sqrt(4 * reference * 0.001 * 2.0 / (0.86 * math.pi)) * 1000
    diameters = standard[np.minimum(len(standard) - 1, np.searchsorted(standard, need))]
    # Cross-connections between feed points are independent of fault locations.
    routes = set()
    # Connect adjacent service areas along their shortest shared corridors.
    adjacent = {}
    for idx, (u, v, cost) in enumerate(edges):
        if owner[u] == owner[v]:
            continue
        key = tuple(sorted((owner[u], owner[v])))
        dist = ds[u] + ds[v] + cost
        if key not in adjacent or dist < adjacent[key][0]:
            adjacent[key] = (dist, u, v, idx)
    for dist, u, v, idx in adjacent.values():
        routes.add(idx)
        for node in [u, v]:
            while prev[node] >= 0:
                i = int(prev[node])
                routes.add(incidence[i][node]["idx"])
                node = i
    fire, fc = read("HD_UtilityPoint")
    sel = fc["kind"] == "FWH"
    hydrant = cKDTree(sh.get_coordinates(fire[sel]))
    firecode = fc["ref"][sel]
    mids = sh.get_coordinates(
        sh.line_interpolate_point(np.array(geoms, dtype=object), 0.5, normalized=True)
    )
    distances, which = hydrant.query(mids)
    attrs = []
    wetTies = 0
    for e, (k, r, nominal) in enumerate(labels):
        dia = max(200 if k == "primary" else 150, int(diameters[e]), 350 if e in routes else 0)
        if k == "reservoir":
            dia = max(500, dia)
        if nominal:
            dia = nominal
        diameters[e] = dia
        item = dict(
            id=("WT" + r[1:]) if nominal else ("W" + str(e - 13).zfill(5)),
            a=int(a[e]),
            b=int(b[e]),
            l=round(length[e], 2),
            d=int(dia),
            k=k,
            ref=r,
        )
        if k in ("tie", "reservoir") and length[e] >= 40:
            samples = np.linspace(pts[a[e]], pts[b[e]], int(length[e] / 10) + 1)
            sy, sx = snapgrid(samples)
            water = float(((flags[sy, sx] & 4) > 0).mean()) * length[e]
            if water > 35:
                item["wet"] = round(water, 1)
                wetTies += 1
        if distances[e] <= 100:
            item.update(fire=str(firecode[which[e]]), distance=round(distances[e], 1))
        attrs.append(item)
    # An idealised hydraulic grade offset above 32 m represents local pressure
    # zoning with balanced lift and pressure reduction. Do not infer real pumps.
    effective = np.clip(elev, 0.0, 32.0)
    local = np.column_stack(ll(*pts.T))
    outnodes = [
        [round(p[0], 7), round(p[1], 7), round(z, 2), round(v, 5), int(i in selected)]
        for i, (p, z, v) in enumerate(zip(local, elev, demand))
    ]
    net = dict(
        node=pts,
        a=a.astype("i"),
        b=b.astype("i"),
        ground=elev,
        elevation=effective,
        feed=np.array(selected, "i"),
        demand=demand,
        head=np.array([61.0]),
        length=length,
        diameter=diameters,
        emitter=0.015 * np.where(np.arange(len(edges)) < 14, 0.14, 1.0),
        scale=np.clip(np.where(np.arange(len(edges)) < 14, 0.14, 1.0) ** 0.14, 0.88, 1.12),
    )
    meta = dict(
        links=len(edges),
        nodes=m,
        components=1,
        streetParts=originally - 1,
        pressureZones=int((elev > 32).sum()),
        lengthKm=round(length.sum() / 1000, 2),
        classes=dict(Counter(k for k, _, _ in labels)),
        maxTieM=round(max(borders), 2),
        tieKm=round(sum(borders) / 1e3, 2),
        nearHydrants=int((distances <= 100).sum()),
        feeds=len(selected),
        wetTies=wetTies,
        longestReservoirConnection=max(q["gap"] for q in sources),
        loops=len(edges) - m + 1,
        demandLps=round(demand.sum(), 2),
    )
    write_network("supply", geoms, attrs, outnodes, net, meta)


if __name__ == "__main__":
    for key in sys.argv[1:] or ["terrain", "drains", "mains"]:
        {"terrain": terrain, "drains": drains, "mains": mains}[key]()
