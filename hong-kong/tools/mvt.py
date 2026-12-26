"""Offline MVT encoder shared by the basemap and Hong Kong skyline."""

import math

WORLD = 40075016.68557849
EXTENT = 8192


def var(n):
    n = int(n)
    if n < 128:
        return bytes((n,))
    out = bytearray()
    while n >= 128:
        out.append((n & 127) | 128)
        n >>= 7
    out.append(n)
    return bytes(out)


def msg(tag, s):
    return var(tag * 8 + 2) + var(len(s)) + s


def zz(x):
    return var(x << 1 if x >= 0 else ((-x) << 1) - 1)


def draw(g, kind, mx, my, t, fn, coords):
    if g.is_empty:
        return
    typ = g.geom_type
    if typ.startswith("Multi") or typ == "GeometryCollection":
        for v in g.geoms:
            draw(v, kind, mx, my, t, fn, coords)
        return
    if kind == 3 and typ == "Polygon":
        for n, ring in enumerate([g.exterior, *g.interiors]):
            seq = list(ring.coords)[:-1]
            points = [(round((x - mx) * t), round((my - y) * t)) for x, y in seq]
            area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1]))
            if abs(area) < 2:
                if n == 0:
                    return
                continue
            if (area < 0) == (n == 0):
                points.reverse()
            fn(points, kind)
    elif (kind == 2 and typ in ("LineString", "LinearRing")) or (kind == 1 and typ == "Point"):
        fn([(round((x - mx) * t), round((my - y) * t)) for x, y in g.coords], kind)


def geom(g, kind, mx, my, t):
    x = y = 0
    parts = bytearray()

    def seq(points, kind):
        nonlocal x, y
        if not points:
            return
        p = [points[0]] + [v for v, w in zip(points[1:], points) if v != w]
        if kind == 3 and p[0] == p[-1]:
            p.pop()
        if len(p) < kind:
            return
        a, b = p[0]
        parts.extend(b"\x09" + zz(a - x) + zz(b - y))
        x, y = a, b
        if kind == 1:
            return
        parts.extend(var(((len(p) - 1) << 3) + 2))
        for a, b in p[1:]:
            parts.extend(zz(a - x) + zz(b - y))
            x, y = a, b
        if kind == 3:
            parts.append(15)

    draw(g, kind, mx, my, t, seq, None)
    return parts


def layer(name, kind, items, mx, my, t):
    fields = {}
    values = {}
    body = []
    for i, g, props in items:
        c = geom(g, kind, mx, my, t)
        if not c:
            continue
        tags = []
        for k, v in props.items():
            if v is None or (isinstance(v, float) and not math.isfinite(v)):
                continue
            tags.append(var(fields.setdefault(k, len(fields))))
            value = (
                b"\x28" + var(int(v))
                if isinstance(v, (int, float)) and v >= 0
                else msg(1, str(v).encode())
            )
            tags.append(var(values.setdefault(value, len(values))))
        feat = (
            b"\x08"
            + var(i + 1)
            + (msg(2, b"".join(tags)) if tags else b"")
            + b"\x18"
            + var(kind)
            + msg(4, c)
        )
        body.append(msg(2, feat))
    if not body:
        return b""
    return msg(
        3,
        b"\x78\x02"
        + msg(1, name.encode())
        + b"".join(body)
        + b"".join(msg(3, k.encode()) for k in fields)
        + b"".join(msg(4, v) for v in values)
        + b"\x28"
        + var(EXTENT),
    )
