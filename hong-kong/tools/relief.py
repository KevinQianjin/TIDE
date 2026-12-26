"""Cartographic shaded relief generated from the bundled public DTM."""

from geo import np, DATA, WEB, ll, sh, YL
from PIL import Image
from scipy.ndimage import gaussian_filter
import json

with np.load(DATA / "elevation.npz") as d:
    x, y = float(d["x0"]), float(d["y0"])
    z = d["z"][::4, ::4].astype("f")
z = np.nan_to_num(z)
a = gaussian_filter(z, 1.05)
b = gaussian_filter(z, 4.5)
h, w = z.shape
gy, gx = np.gradient(0.68 * a + 0.32 * b, 20.0)
light = gx * 0.68 + gy * 0.73
effect = (np.arctan(light * 3.0) / 1.34).clip(-1.0, 1.0)
hill = np.clip((a - 8.0) / 65.0, 0, 1)
terrain = (0.5 + 0.5 * np.tanh((a - 45) / 25.0)).clip(0, 1)
alpha = np.clip(65 * np.abs(effect) + 46 * hill + 38 * terrain, 0.0, 148.0)
shade = np.stack([132.0 + effect * 106.0, 174.0 + effect * 76.0, 155.0 + effect * 69.0, alpha], -1)
sh.prepare(YL)
mask = sh.intersects_xy(YL, x + np.arange(w)[None, :] * 20, y - np.arange(h)[:, None] * 20)
shade[:, :, 3] *= mask
Image.fromarray(np.rint(shade).astype("u1")).save(WEB / "relief.webp", quality=90, method=5)
corners = [
    [x - 10, y + 10],
    [x + w * 20 - 10, y + 10],
    [x + w * 20 - 10, y - h * 20 + 10],
    [x - 10, y - h * 20 + 10],
]
(WEB / "relief.json").write_text(
    json.dumps(np.column_stack(ll(*np.array(corners).T)).round(8).tolist()), encoding="utf8"
)
print("Relief", w, h, (WEB / "relief.webp").stat().st_size)
