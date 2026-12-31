"""Draw a public context overlay from the TIDE model, without report artwork.

Requires Pillow only at build time. Reads the road proxy, the model's own
reference IDs and the public registration quadrilateral. No PDF, screenshot,
original plan bitmap, vector design, survey labels or raw trace is opened.
"""

import gzip
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
W, H = 2048, 1440


def draw():
    links = json.loads(gzip.decompress((ROOT / "data/city/supply.json.gz").read_bytes()))["links"]
    nw, ne, _, sw = json.loads((ROOT / "ui/sheet.json").read_bytes())
    east, north = ne[0] - nw[0], ne[1] - nw[1]
    east2, north2 = sw[0] - nw[0], sw[1] - nw[1]
    det = east * north2 - north * east2

    def screen(p):
        a, b = p[0] - nw[0], p[1] - nw[1]
        return round((a * north2 - b * east2) * W / det), round((b * east - a * north) * H / det)

    img = Image.new("RGBA", (W, H), (223, 246, 253, 110))
    pen = ImageDraw.Draw(img)
    font_path = ROOT / "web/vendor/manrope.woff2"
    try:
        font = ImageFont.truetype(str(font_path), 26)
        small = ImageFont.truetype(str(font_path), 20)
    except OSError:
        font = ImageFont.load_default(size=26)
        small = ImageFont.load_default(size=20)
    pen.rounded_rectangle((2, 2, W - 3, H - 3), radius=20, outline="#285875", width=5)
    for i in range(1, 15):
        pen.line([(i * W / 15, 0), (i * W / 15, H)], fill="#569ebb4a", width=2)
    for j in range(1, 11):
        pen.line([(0, j * H / 11), (W, j * H / 11)], fill="#569ebb4a", width=2)
    features = []
    for edge in links:
        x, y = screen((edge["x"], edge["y"]))
        if not (-320 < x < W + 320 and -320 < y < H + 320):
            continue
        if edge["k"] in ("street", "primary"):
            path = [screen(p) for p in edge["g"]]
            pen.line(
                path, fill="#45638380", width=6 if edge["k"] == "street" else 15, joint="curve"
            )
        if edge["id"].startswith("WT"):
            features.append((x, y, edge))
    # The base network itself is rendered by the app. Only add model identifiers,
    # offset from their host with a leader so the highlighted line stays visible.
    assert len(features) == 14
    taken = []
    for x, y, edge in sorted(features):
        color = "#9a6530" if edge["k"] == "retire" else "#184766"
        opts = [(x + a, y + b) for a in (-98, 98, 160, -160) for b in (-18, 34, -73, 83)]
        a, b = next(
            (
                (u, v)
                for u, v in opts
                if 68 <= u < W - 68
                and 82 <= v < H - 46
                and not any(abs(u - c) < 127 and abs(v - d) < 58 for c, d in taken)
            ),
            opts[0],
        )
        taken.append((a, b))
        pen.line((x, y, a, b), fill=color, width=4)
        pen.ellipse((x - 7, y - 7, x + 7, y + 7), fill="white", outline=color, width=3)
        pen.rounded_rectangle((a - 58, b - 23, a + 58, b + 23), radius=18, fill=color)
        pen.text((a, b), edge["id"], font=font, fill="white", anchor="mm")
    pen.rounded_rectangle((22, 19, 660, 78), radius=18, fill="#183d58")
    pen.text(
        (50, 47),
        "TIDE   /   TUNG SHING LEI     ·     MODEL INDEX",
        font=font,
        anchor="lm",
        fill="white",
    )
    pen.text(
        (34, H - 31),
        "TIDE  /  SIMULATED WATER NETWORK     ·     ROAD PROXY     ·     NOT FOR FIELD USE",
        font=small,
        anchor="lm",
        fill="#204f70",
    )
    img.save(ROOT / "web/plan-guide.png", optimize=True)


if __name__ == "__main__":
    draw()
