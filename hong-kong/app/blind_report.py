"""Portable PDF. Searchable ASCII numbers and English, rendered traditional
Chinese captions from the local Windows text API. No external font service."""

import ctypes as c
from datetime import datetime, timedelta, timezone
from functools import lru_cache
import json
import struct
import zlib
import numpy as np
from city_map import PARAMS, catalogue, east
from common import WEB
from receipts import digest

NAVY = "0.066 0.16 0.237"
GREY = "0.26 0.35 0.42"
ACCENT = "0.02 0.36 0.76"
OK = "0 0.41 0.32"
RED = "0.73 0.18 0.2"
AMBER = "0.76 0.34 0.03"
LIGHT = "0.93 0.965 0.99"
LINE = "0.82 0.88 0.92"
WHITE = "1 1 1"
HKT = timezone(timedelta(hours=8))


@lru_cache(144)
def label_mask(text):
    """Generate a high-resolution, 1-bit text stencil. No font file is copied."""
    api = c.WinDLL("gdi32")
    P, INT, U, S = c.c_void_p, c.c_int, c.c_uint, c.c_wchar_p

    def call(name, restype, *args):
        proc = getattr(api, name)
        proc.argtypes = args
        proc.restype = restype
        return proc

    dc = call("CreateCompatibleDC", P, P)(None)
    if not dc:
        raise OSError("CreateCompatibleDC")
    select = call("SelectObject", P, P, P)
    remove = call("DeleteObject", INT, P)
    font = bmp = old = oldfont = None
    try:
        font = call("CreateFontW", P, *([INT] * 5 + [U] * 8 + [S]))(
            -58, 0, 0, 0, 600, 0, 0, 0, 136, 0, 0, 3, 0, "Microsoft JhengHei"
        )
        oldfont = select(dc, font)
        size = (INT * 2)()
        if not call("GetTextExtentPoint32W", INT, P, S, INT, P)(dc, text, len(text), c.byref(size)):
            raise OSError("Text size")
        w, h = (size[0] + 6, size[1] + 6)
        bits = P()
        hdr = c.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0))
        bmp = call("CreateDIBSection", P, P, P, U, P, P, U)(dc, hdr, 0, c.byref(bits), None, 0)
        if not bmp or not bits.value:
            raise OSError("CreateDIBSection")
        old = select(dc, bmp)
        call("PatBlt", INT, P, INT, INT, INT, INT, U)(dc, 0, 0, w, h, 0x00FF0062)
        if not call("TextOutW", INT, P, INT, INT, S, INT)(dc, 3, 3, text, len(text)):
            raise OSError("TextOutW")
        call("GdiFlush", INT)()
        pixels = np.frombuffer(c.string_at(bits, w * h * 4), dtype=np.uint8).reshape(h, w, 4)
        raw = np.packbits(pixels[:, :, 0] > 135, axis=1).tobytes()
        return w, h, zlib.compress(raw, 7).hex()
    finally:
        if old:
            select(dc, old)
        if oldfont:
            select(dc, oldfont)
        if bmp:
            remove(bmp)
        if font:
            remove(font)
        call("DeleteDC", INT, P)(dc)


def literal(text):
    return (
        str(text)
        .encode("ascii", "replace")
        .decode()
        .replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
    )


def date(t):
    return datetime.fromtimestamp(t / 1000, HKT).strftime("%d %b %Y   %H:%M:%S.") + f"{t % 1000:03d}"


def file_pdf(pages):
    objects = [
        "",
        "",
        *[
            "<< /Type /Font /Subtype /Type1 /BaseFont /" + k + " >>"
            for k in ("Helvetica", "Helvetica-Bold", "Courier")
        ],
    ]
    ids = []
    for part in pages:
        compressed = zlib.compress("\n".join(part).encode("ascii"))
        n = len(objects) + 1
        ids.append(f"{n} 0 R")
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /A 3 0 R /B 4 0 R /M 5 0 R >> >> /Contents "
            + str(n + 1)
            + " 0 R >>"
        )
        objects.append(
            f"<< /Length {len(compressed)} /Filter /FlateDecode >>\nstream\n".encode()
            + compressed
            + b"\nendstream"
        )
    objects[0] = "<< /Type /Catalog /Pages 2 0 R >>"
    objects[1] = f"<< /Type /Pages /Count {len(ids)} /Kids [ {' '.join(ids)} ] >>"
    out = bytearray(b"%PDF-1.5\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, body in enumerate(objects, 1):
        offsets.append(len(out))
        out.extend(f"{i} 0 obj\n".encode())
        out.extend(body.encode("ascii") if isinstance(body, str) else body)
        out.extend(b"\nendobj\n")
    xref = len(out)
    out.extend(f"xref\n0 {len(offsets) + 1}\n0000000000 65535 f \n".encode())
    for x in offsets:
        out.extend(f"{x:010d} 00000 n \n".encode())
    out.extend(
        f"trailer\n<< /Size {len(offsets) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return bytes(out)


@lru_cache(1)
def coastline():
    features = json.loads((WEB / "district.geojson").read_bytes())["features"]
    polygons = next(
        f["geometry"]["coordinates"] for f in features if f["properties"]["kind"] == "sea"
    )
    x0, y0, w, _ = PARAMS["grid"]
    scale = 208 / (5 * w)
    out = ["0.86 0.93 0.985 rg 0.54 0.72 0.8 RG .24 w"]
    for poly in polygons:
        for ring in poly:
            xy = east(np.asarray(ring))
            x = 53 + (xy[:, 0] - x0) * scale
            y = 615 - (y0 - xy[:, 1]) * scale
            if max(np.ptp(x), np.ptp(y)) < 0.55:
                continue
            last = None
            for a, b in zip(x, y):
                if last and (last[0] - a) ** 2 + (last[1] - b) ** 2 < 0.16**2:
                    continue
                out.append(f"{a:.2f} {b:.2f} " + ("l" if last else "m"))
                last = (a, b)
            out.append("h")
        out.append("B*")
    return out


def plot(c, rows):
    # HK grid. Draw every true/predicted point on the same fixed extent.
    x0, y0, w, h = PARAMS["grid"]
    scale = 208 / (5 * w)

    def point(pos):
        return 53 + (pos[0] - x0) * scale, 615 - (y0 - pos[1]) * scale

    c.append("0.84 0.926 0.863 rg 0.47 0.67 0.79 RG .6 w")
    for line in PARAMS["boundary"]:
        for j, p in enumerate(line):
            x, y = point(p)
            c.append(f"{x:.2f} {y:.2f} " + ("l" if j else "m"))
        c.append("h B")
    c.extend(coastline())
    for r in rows:
        xy = r["expectedPoint"] or r["point"]
        x, y = point(east(xy))
        color = OK if r["status"] == "hit" else RED if r["status"] == "miss" else AMBER
        c.append(
            f"{color} rg 1 1 1 RG 0.7 w {x:.2f} {y + 3:.2f} m {x + 3:.2f} {y:.2f} l {x:.2f} {y - 3:.2f} l {x - 3:.2f} {y:.2f} l h B"
        )


def report(s, events, outlook=None):
    v = s["verification"]
    p = json.loads(s["prediction"])
    meta = s["common"]
    supply = meta["mode"] == "supply"
    mode = "Water supply  /  road proxy" if supply else "Storm drainage  /  public geometry"
    links = catalogue(meta["mode"])["links"]
    pages = []
    c = []

    def t(x, y, word, sz=10, font="A", color=NAVY):
        c.append(f"BT {color} rg /{font} {sz} Tf {x} {842 - y} Td ({literal(word)}) Tj ET")

    def zh(x, y, word, sz=10, color=NAVY):
        try:
            w, h, image = label_mask(word)
        except OSError:
            return
        c.append(
            f"q {color} rg {w * sz / 58:.3f} 0 0 {h * sz / 58:.3f} {x} {842 - y - sz * 0.3:.3f} cm BI /W {w} /H {h} /IM true /BPC 1 /F [/AHx /Fl] ID\n{image}>\nEI Q"
        )

    def box(x, y, w, h, color):
        c.append(f"{color} rg {x} {842 - y - h} {w} {h} re f")

    def page(title, chinese):
        nonlocal c
        c = []
        pages.append(c)
        box(0, 0, 595, 7, ACCENT)
        t(41, 42, "TIDE", 19, "B", ACCENT)
        t(101, 41, "HONG KONG    /    BLIND CHALLENGE", 9, "B", GREY)
        t(420, 41, "ID  " + meta["room"][:16], 9, "M", GREY)
        box(41, 59, 513, 1, LINE)
        t(41, 100, title, 25, "B")
        zh(389, 99, chinese, 14, ACCENT)
        box(41, 788, 513, 1, LINE)
        t(41, 807, "TIDE    /    Synthetic scenario. Not an operational forecast.", 8, "A", GREY)
        zh(286, 807, "合成模擬，並非實際預報", 8, GREY)
        t(535, 807, f"{len(pages):02d}", 9, "B", GREY)

    def ruled(keys, xs, y):
        box(41, y - 15, 513, 22, LIGHT)
        for x, label in zip(xs, keys):
            t(x, y, label, 8, "B", GREY)

    def fmt(x, suffix="", n=2):
        return "-" if x is None else f"{x:.{n}f}" + suffix

    page("Diagnosis and verification", "盲測結果與核對")
    info = "   /   ".join((mode, p["profile"], v["experiment"]))
    if "available" in v:
        info += f"   /   {v['available']}% online"
        if v["available"] and v["experiment"] == "normal":
            info += f"   /   noise {v.get('noisePct', 100) / 100:g}x"
    t(42, 124, info, 9, "B", GREY)
    t(408, 124, date(meta["created"]) + " HKT", 8.5, "A", GREY)
    if not v["verified"]:
        result, caption = "Reading mismatch", "量測核對失敗"
    elif not p["readings"]:
        result, caption = "No readings", "沒有感測讀數"
    elif v["stopped"]:
        result, caption = "Readings stopped", "量測中斷"
    elif v["exact"]:
        result, caption = "Exact match", "完整定位成功"
    elif v["matched"] and v["truth"]:
        result, caption = "All faults found", "本題全部命中，未達全網確認標準"
    elif v["missed"] and v["false"]:
        result, caption = "Misses and false alarms", "有漏檢及誤報"
    elif v["missed"]:
        result, caption = "Faults missed", "有漏檢"
    elif v["false"]:
        result, caption = "False alarms", "有誤報"
    else:
        result, caption = "No faults in this case", "本題無異常，未達全網確認標準"
    box(41, 147, 513, 62, LIGHT)
    positive = (
        v["verified"] and not v["stopped"] and (v["exact"] or (v["matched"] and v["truth"] > 0))
    )
    t(53, 176, result, 16, "B", OK if positive else AMBER)
    zh(
        53,
        195,
        caption,
        10,
        GREY,
    )
    for x, word, value in [
        (260, "Hits", str(v["hits"]) + " / " + str(v["truth"])),
        (355, "Missed", v["missed"]),
        (450, "False alarms", v["false"]),
    ]:
        t(x, 177, value, 19, "B")
        t(x, 194, word, 9, "A", GREY)
    plot(c, v["rows"])
    for j, (name, color, cn) in enumerate(
        [("Hit", OK, "命中"), ("Miss", RED, "漏檢"), ("Extra", AMBER, "誤報")]
    ):
        x = 54 + j * 69
        box(x, 372, 6, 6, color)
        t(x + 10, 378, name, 8, "B")
        zh(x + 36, 378, cn, 8)
    facts = [
        ("Links", f"{meta['links']:,}", "管段數"),
        ("Readings", f"{p['readings']:,}", "讀數"),
        ("Scans / visits", f"{p['batches']} / {p['visits']}", "批次及到場"),
        ("Simulated cost", f"{p['cost']:,.2f}", "模擬成本"),
        ("Severity MAE", fmt(v["severityMAE"], " pp"), "程度平均誤差"),
        ("Distance MAE", fmt(v["distanceMAE"], " m"), "位置平均誤差"),
        ("Reproduced", f"{v['measurements']['matching']:,}", "重現讀數"),
    ]
    for j, (name, value, cn) in enumerate(facts):
        y = 239 + 22 * j
        t(294, y, name, 9, "A", GREY)
        zh(373, y, cn, 8.5, GREY)
        t(461, y, value, 10, "B")
    status = (
        "Measurement source reproduced."
        if v["verified"]
        else "Measurement mismatch. Do not accept this grade."
    )
    if v["stopped"]:
        status += " Sensor feed stopped."
    if "offlineMisses" in v:
        status += (
            f" Unobserved links {p['unknown']:,}. Misses at offline stations {v['offlineMisses']}."
        )
    t(42, 409, status, 9, "B", OK if v["verified"] else RED)
    zh(42, 431, "完整定位須命中所有異常且無誤報。證據不足或感測器關閉均不計成功。", 10)
    t(
        42,
        449,
        "The exact-set score requires a conclusive, non-empty observation record and no missed or extra link.",
        9,
    )
    t(
        42,
        463,
        "Errors average matched links only. A full replay is separate from source validation. Run Verify.bat.",
        9,
    )
    alt = v["sourceScore"] or v["originalScore"]
    if alt:
        t(
            42,
            483,
            (
                "Primary A. Sensor source B"
                if v["sourceScore"]
                else "Primary second world. Original world"
            )
            + f"   /   {alt['hits']} of {alt['truth']} hit, {alt['missed']} missed, {alt['false']} false alarms.",
            10,
            "B",
            ACCENT,
        )
    if p["stability"]:
        d = p["stability"]
        t(
            42,
            500,
            f"Change signal {d['signal']:.3f} vs threshold {d['threshold']:.1f}   /   "
            + ("Rebuilt" if d["detected"] else "Kept first scan"),
            9,
            "A",
            GREY,
        )
    t(42, 534, "Order of events", 14, "B")
    zh(166, 534, "封存、鎖定與揭曉", 11)
    keys = {
        "seal": "Answer sealed",
        "epoch": "Second seal",
        "start": "Observer started",
        "lock": "Diagnosis locked",
        "ack": "Judge acknowledged",
        "forecast": {
            "ready": "Forecast sealed",
            "no-data": "No measurements",
            "unavailable": "Forecast unavailable",
        }.get(((s.get("forecast") or {}).get("body") or {}).get("status"), "Forecast"),
        "reveal": "Answer opened",
        "grade": "Grade recorded",
    }
    j = 0
    for ev in events:
        hdr = ev["header"]
        if hdr["verb"] not in keys:
            continue
        y = 557 + 18 * j
        t(42, y, "#" + str(hdr["n"]), 9, "M", GREY)
        t(82, y, keys[hdr["verb"]], 10, "B")
        t(251, y, date(hdr["time"]) + " HKT", 9, "A", GREY)
        t(421, y, ev["head"][:20], 9, "M")
        j += 1
    box(41, 696, 513, 75, LIGHT)
    t(54, 718, "Locked diagnosis   /   SHA-256", 10, "B")
    zh(343, 718, "與評委保存的診斷指紋核對", 9)
    t(54, 739, digest(s["prediction"]), 10, "M", ACCENT)
    t(
        54,
        756,
        "Compare with the judge's saved receipt. Event numbers give order. Times use the display clock.",
        8.5,
        "A",
        GREY,
    )

    forecast = s.get("forecast")
    if forecast and outlook is not None:
        body = forecast["body"]
        page("Sealed forecast", "揭曉前的水力預測")
        t(42, 124, date(forecast["header"]["time"]) + " HKT    /    " + mode, 9.5, "B", GREY)
        choices = outlook["choices"]
        wait = choices[0]
        best = next((q for q in choices if q["id"] == outlook["recommended"]), None)
        policy = outlook.get("decision", {})
        ranking = {a["id"]: a["score"] for a in policy.get("alternatives", [])}
        recommended = wait if policy.get("monitor") else best
        metric = "lost" if supply else "wet"
        labels = {
            "wait": ("No work", "不處理"),
            "clamp": ("Repair clamps", "止漏夾"),
            "renew": ("Replace pipes", "更換管段"),
            "mixed": ("Targeted repairs", "分段維修"),
            "priority": ("Priority sites", "優先處理"),
            "tailored": ("Jet or clear", "分段沖洗與疏通"),
            "jet": ("Water jetting", "高壓沖洗"),
            "rod": ("Mechanical clearing", "機械疏通"),
            "pump": ("Clear & pump", "疏通加抽水"),
        }
        box(41, 140, 513, 62, LIGHT)
        t(
            54,
            162,
            "30 min  /  Cumulative leak (m3)" if supply else "30 min  /  Wet area (m2)",
            11,
            "B",
        )
        zh(54, 184, "累計漏水量" if supply else "地表積水面積", 10, GREY)
        for j, q in enumerate([wait, best]):
            if q is None:
                continue
            x = 280 + 139 * j
            t(x, 162, labels[q["id"]][0], 10, "B", ACCENT if j else NAVY)
            t(
                x,
                185,
                f"{q['frames'][-1][metric]:,.2f}" if supply else f"{q['frames'][-1][metric]:,}",
                15,
                "B",
                ACCENT if j else NAVY,
            )
        # Plot the actual discrete one-minute output, always from zero.
        top = max((f[metric] for q in (wait, best) if q for f in q["frames"]), default=0)
        for k in range(3):
            y = 226 + 47 * k
            box(132, y, 410, 0.65, LINE)
            label = f"{top * (2 - k) / 2:,.2f}" if supply else f"{top * (2 - k) / 2:,.0f}"
            t(45, y + 3, label, 9, "M", GREY)
        for minute in range(0, 31, 5):
            x = 132 + minute * 410 / 30
            t(x - 4, 338, str(minute), 9, "M", GREY)
        t(46, 338, "min", 9, "B", GREY)
        for j, q in enumerate((wait, best)):
            if q is None:
                continue
            trace = " ".join(
                f"{132 + f['t'] * 410 / 30:.2f} {522 + 94 * f[metric] / (top or 1):.2f} {'l' if f['t'] else 'm'}"
                for f in q["frames"]
            )
            dash = "[5 4] 0 d" if j else ""
            c.append(f"q {ACCENT if j else NAVY} RG 1.8 w {dash} {trace} S Q")
        t(42, 372, "Without intervention", 14, "B")
        zh(244, 371, "不處理時的預測", 10, GREY)
        cols = (49, 123, 245, 357, 462)
        ruled(
            ("MIN", "LOSS  L/s", "LOST  m3", "MIN HEAD  m", "BELOW 15 m")
            if supply
            else ("MIN", "WET  m2", "ROAD  m2", "SPILL  m3", "SPILL SITES"),
            cols,
            398,
        )
        for k, minute in enumerate((0, 5, 10, 15, 30)):
            f = wait["frames"][minute]
            fields = (
                (minute, f["loss"], f["lost"], f["minimum"], f["low"])
                if supply
                else (minute, f["wet"], f["road"], f["volume"], f["flooding"])
            )
            for x, value in zip(cols, fields):
                t(
                    x,
                    423 + 18 * k,
                    f"{value:,.2f}" if isinstance(value, float) else f"{value:,}",
                    9,
                    "M",
                )
        t(42, 532, "Response options", 14, "B")
        zh(212, 531, "建議方案以藍色顯示，費用為模擬單位", 10, GREY)
        cols = (49, 247, 318, 384, 480)
        ruled(
            ("PLAN", "DELAY min", "COST", "LOST  m3" if supply else "WET MAX m2", "SCORE"), cols, 558
        )
        for k, q in enumerate(choices):
            name, cn = labels[q["id"]]
            y = 578 + 15 * k
            color = ACCENT if q is recommended else NAVY
            t(49, y, name, 9.5, "B", color)
            zh(157, y, cn, 9, color)
            vals = (
                str(q["delay"]),
                str(q["cost"]),
                f"{q['metrics']['volume']:,.2f}" if supply else f"{q['metrics']['wet']:,}",
                f"{ranking.get(q['id'],q['score']):,.2f}",
            )
            for x, value in zip(cols[1:], vals):
                t(x, y, value, 9, "M", color)
        t(
            42,
            670,
            "Blue shows the recommendation. The score includes time, cost and impact. Lower is better.",
            9,
            "A",
            GREY,
        )
        zh(42, 688, "僅依感測讀數和已鎖定診斷推算。開封後的執行和複查不會改寫這份預測。", 10, GREY)
        if body["provisional"]:
            t(42, 709, "Limited evidence. Treat these projections as provisional.", 9, "B", AMBER)
            zh(352, 709, "證據有限，推演僅供參考。", 9, AMBER)
        box(41, 722, 513, 50, LIGHT)
        t(54, 741, "Forecast.json   /   SHA-256", 10, "B")
        zh(300, 741, "核對評委另存的水力預測指紋", 9)
        t(54, 759, body["summary"], 10, "M", ACCENT)

    rows = v["rows"]
    together = 0 < len(rows) <= 10 and len(rows) + len(s["trail"]) <= 21
    for i in range(0, len(rows), 26):
        page("Link comparison", "逐段對照")
        zh(42, 129, "左起為管段、評分、預測、答案、程度誤差、位置誤差及座標。", 10)
        t(
            42,
            149,
            "Coordinates show the sealed position or the AI estimate for false alarms. Error in percentage points and metres.",
            9,
            "A",
            GREY,
        )
        xs = (49, 147, 198, 249, 302, 363, 423)
        ruled(("Pipe ID", "Result", "AI", "Truth", "Abs. pp", "Metres", "Lat, lon"), xs, 182)
        for j, r in enumerate(rows[i : i + 26]):
            y = 208 + j * 21
            pt = r["expectedPoint"] or r["point"]
            vals = (
                links[r["i"]]["id"],
                r["status"],
                fmt(r["predicted"], "%"),
                fmt(r["truth"], "%", 0),
                fmt(r["severityError"]),
                fmt(r["distance"]),
                f"{pt[1]:.5f}, {pt[0]:.5f}",
            )
            for k, (x, a) in enumerate(zip(xs, vals)):
                t(
                    x,
                    y,
                    a,
                    8.5,
                    "B" if k == 1 else "M",
                    OK if k == 1 and r["status"] == "hit" else RED if k == 1 else NAVY,
                )
            box(41, y + 7, 513, 0.55, LINE)
    trail = s["trail"]
    for i in range(0, len(trail), 29):
        shift = 0
        if together:
            shift = 156 + 21 * len(rows)
            t(42, 100 + shift, "Evidence trail", 18, "B")
            zh(390, 100 + shift, "量測及決策紀錄", 12, ACCENT)
        else:
            page("Evidence trail", "量測及決策紀錄")
        zh(
            42,
            129 + shift,
            "左起為次序、檢查目的、管段、讀數個數、檢查前後機率、模擬費用及時間。",
            10,
        )
        t(
            42,
            149 + shift,
            "Dashes indicate no single-site probability. Raw values, travel estimates and complete decisions are in the JSONL files.",
            9,
            "A",
            GREY,
        )
        xs = (48, 76, 145, 241, 299, 361, 422, 502)
        ruled(
            ("#", "Purpose", "Pipe / batch", "Values", "Before", "After", "Cost", "Time"),
            xs,
            180 + shift,
        )
        for j, r in enumerate(trail[i : i + 29]):
            y = 204 + j * 19 + shift
            sid = r["site"]

            def pct(k):
                return fmt(r[k] * 100, "%", 3) if r[k] is not None and r["valid"] else "-"

            vals = (
                i + j + 1,
                r["reason"] if r["valid"] else "stopped",
                links[sid]["id"] if sid >= 0 else "Batch",
                f"{r['inputs']:,}",
                pct("before"),
                pct("after"),
                fmt(r["deltaCost"]),
                str(r["deltaSeconds"]) + " s",
            )
            for k, (x, a) in enumerate(zip(xs, vals)):
                t(x, y, a, 8.6, "B" if k == 1 else "M")
            box(41, y + 6, 513, 0.55, LINE)
    selection = p.get("selection")
    if selection:
        page("Model selection", "自主選模與查證")
        r = selection
        zh(42, 127, "依實際回應、管網連通性和讀數品質選擇檢查方式。統計截至診斷鎖定。", 10, GREY)
        t(
            42,
            146,
            "The observer saw returned measurements and public geometry. Figures are frozen at lock.",
            9.5,
            "A",
            GREY,
        )

        def share(count, total):
            if not total:
                return "-"
            return "<100%" if count < total and count / total > 0.9995 else f"{count / total:.1%}"

        # The solver-only bench has neither a paired pulse nor an
        # additional mobile allowance. Count its ordinary visits instead.
        integrated = "repeatBatches" in r
        figures = [
            (
                "STATIONS",
                "測站回應",
                share(r["available"], r["stations"]),
                f"{r['available']:,} / {r['stations']:,}",
            ),
            (
                "REACH",
                "鄰域覆蓋",
                share(r["spatial"], r["links"]),
                f"{r['spatial']:,} / {r['links']:,}",
            ),
            (
                "EST. NOISE",
                "估算雜訊",
                fmt(r.get("noise"), "x"),
                "Paired pulse" if r.get("noise") is not None else "No estimate",
            ),
            (
                "MOBILE",
                "補測次數",
                str(r["extra"]) + " / " + str(r["limit"]),
                f"{r.get('added', 0)} confirmed",
            )
            if integrated
            else ("VISITS", "到場次數", f"{p['visits']:,}", "Field only"),
        ]
        for j, (name, cn, value, sub) in enumerate(figures):
            x = 41 + j * 130
            box(x, 166, 123, 79, LIGHT)
            t(x + 8, 185, name, 8, "B", GREY)
            zh(x + 76, 185, cn, 8, GREY)
            t(x + 8, 210, value, 17, "B", ACCENT)
            t(x + 8, 233, sub, 8.5, "M", GREY)
        zh(42, 267, "鄰域覆蓋包括直接回應和相鄰一段。缺測管段仍可能存在故障。", 9.5)
        t(
            42,
            285,
            "Reach includes direct and one-hop coverage. An unanswered link remains a potential blind spot.",
            9,
            "A",
            GREY,
        )
        t(42, 316, "Hydraulic groups", 14, "B")
        zh(198, 315, "各水力分區最後採用的策略", 10, GREY)
        methods = {
            "adaptive": "Adaptive",
            "hybrid": "Hybrid",
            "graph": "GraphSAGE",
            "search": "Mobile search",
            "unknown": "Unassigned",
        }
        ruled(tuple(methods.values()), (49, 151, 247, 351, 462), 342)
        for j, k in enumerate(methods):
            t((49, 151, 247, 351, 462)[j], 365, f"{r['experts'][k]:,}", 11, "M")
        t(
            42,
            392,
            f"Groups {r['groups']:,}    /    Reassignments {r['reassigned']:,}    /    Updates {r['updates']:,}    /    Weak groups {r['weakGroups']:,}",
            9,
            "B",
            GREY,
        )
        t(42, 424, "Instrument quality", 14, "B")
        zh(198, 423, "有效時段與訊號品質", 10, GREY)
        ruled(
            ("Sensors", "Distinct epochs", "Mean lag", "Change proxy", "Extra pulses"),
            (49, 141, 265, 356, 466),
            450,
        )
        vals = (
            f"{r['telemetry']:,}",
            f"{r['epochs']:,}",
            fmt(r["lag"]),
            fmt(r["drift"], " SD"),
            str(r.get("repeatStations", 0)),
        )
        for x, z in zip((49, 141, 265, 356, 466), vals):
            t(x, 473, z, 10, "M")
        zh(42, 495, "延遲以時段計。變動幅度亦包含真實水流變化。重傳的時段只計一次。", 9.5, GREY)
        t(
            42,
            512,
            "Lag is in epochs. Changes include real dynamics. Buffered frames count once.",
            9,
            "A",
            GREY,
        )
        t(42, 547, "Decision history", 14, "B")
        zh(198, 546, "策略切換摘錄", 10, GREY)
        ruled(
            ("Step", "Action", "Local strategy", "Group", "Reassignments"),
            (49, 109, 215, 349, 438),
            571,
        )
        pivots = []
        prior = None
        for index, step in enumerate(trail):
            state = (step.get("result") or {}).get("selection")
            if not state:
                continue
            key = state["method"], state["assignment"]
            if key != prior or index == len(trail) - 1:
                pivots.append(
                    (
                        index + 1,
                        step.get("reason", "-"),
                        methods[state["method"]],
                        "-" if state["region"] is None else f"{state['region'] + 1:,}",
                        state["reassigned"],
                    )
                )
            prior = key
        for j, row in enumerate(pivots if len(pivots) <= 5 else pivots[:4] + pivots[-1:]):
            for x, z in zip((49, 109, 215, 349, 438), row):
                t(x, 594 + 17 * j, z, 9, "M")
        zh(42, 688, "圖模型只排列查證次序。故障機率由量測更新。完整紀錄見 Decisions.jsonl。", 9.5)
        t(
            42,
            704,
            "Ranks only schedule visits. Only measurements update the posterior. Full trail in Decisions.jsonl.",
            9,
            "A",
            GREY,
        )
        box(41, 722, 513, 50, LIGHT)
        t(54, 741, "Final assignment   /   SHA-256", 10, "B")
        zh(306, 741, "最終分區策略指紋", 9)
        t(54, 759, r["assignment"], 10, "M", ACCENT)
    page("Independent replay", "離線重播與核實")
    keys = [
        ("First commitment", "初次封存", s["seal"]),
        ("Second commitment", "第二次封存", s["second"]),
        ("Public network", "公開管網", meta["network"]),
        ("Observer manifest", "推理檔案", meta["observer"]),
        ("Display public key", "大屏公鑰", meta["server"]),
        ("Judge public key", "評委公鑰", s["judge"]),
        ("Final event", "最終紀錄", s["head"]),
    ]
    t(42, 128, "Room   /   " + meta["room"], 10, "M", GREY)
    for j, (name, cn, h) in enumerate(keys):
        y = 165 + j * 59
        t(42, y, name, 11, "B")
        zh(213, y, cn, 10, GREY)
        t(42, y + 21, h or "Not used", 10, "M", ACCENT)
    zh(42, 600, "請先核對驗證程式來源，在可信電腦上解壓並離線執行驗證。", 10.5)
    zh(42, 621, "通過表示可重現紀錄。故障定位成績須另看首頁，簽章亦不證明真實身份或時間。", 10)
    t(
        42,
        650,
        "1   Use a trusted matching Windows x64 distribution. Extract to a short local path.",
        10,
    )
    t(
        42,
        671,
        "2   Verify.bat recomputes the seal, decisions, signatures, measurements and score offline.",
        10,
    )
    t(
        42,
        692,
        "3   Compare its prediction hash with the copy the judge saved before revealing the answer.",
        10,
    )
    t(
        42,
        727,
        "The verifier creates a temporary AppContainer. Successful verification is independent of diagnostic accuracy.",
        9,
        "A",
        GREY,
    )
    t(
        42,
        745,
        "Session signatures do not certify a human identity, a trusted clock or an uncompromised device.",
        9,
        "A",
        GREY,
    )
    t(
        42,
        763,
        "Public geometry and anchors: HKSAR Government, DSD, LandsD and WSD. No operational pipe telemetry.",
        9,
        "A",
        GREY,
    )
    return file_pdf(pages)
