"""Offline shade for the public building footprints, independent of the case.

The sun is illustrative. Cast each measured footprint onto its horizontal tangent
plane, soften the penumbra and drape the result on the terrain during rendering.
The alpha mask never affects hydraulics, access to observations or map picking.
"""

import io
import math

import numpy as np
import shapely as sh
from PIL import Image, ImageDraw, ImageFilter

from mvt import WORLD

DIM = 1024
ZOOM = 14
SUPERSAMPLE = 2
PAD = 8
SUN = 53
ALTITUDE = 56


def palette(alpha):
    index = alpha.point(lambda x: round(x / 17))
    index.putpalette([22, 55, 86] * 16)
    buf = io.BytesIO()
    index.save(
        buf,
        format="PNG",
        bits=4,
        compress_level=7,
        transparency=bytes(round(x * 122 / 15) for x in range(16)),
    )
    return buf.getvalue()


def masks(buf, geoms, heights, tilebounds, entry):
    size = WORLD / 2**ZOOM
    resolution = size / DIM
    pixel = resolution / SUPERSAMPLE
    idx = np.flatnonzero(heights > 0)
    parts, owners = sh.get_parts(geoms[idx], return_index=True)
    # Any repaired geometry collections are flattened to their polygon parts.
    shapes, owner = sh.get_parts(parts, return_index=True)
    keep = sh.get_type_id(shapes) == 3
    shapes = shapes[keep]
    metres = heights[idx[owners[owner[keep]]]] * 0.1
    coords, which = sh.get_coordinates(sh.get_exterior_ring(shapes), return_index=True)
    offsets = np.cumsum(np.bincount(which, minlength=len(shapes)))
    starts = np.r_[0, offsets[:-1]]
    # Web Mercator metres are longer in map coordinates at higher latitudes.
    scale = np.cosh(coords[starts, 1] * (2 * math.pi / WORLD))
    length = scale * metres / math.tan(math.radians(ALTITUDE))
    sx = -length * math.sin(math.radians(SUN))
    sy = length * math.cos(math.radians(SUN))
    tree = sh.STRtree(shapes)
    margin = PAD * resolution
    count = 0
    dim = (DIM + PAD * 2) * SUPERSAMPLE
    entry(buf, 3, 0, 0, 0, palette(Image.new("L", (DIM, DIM))))
    for tx, ty in tilebounds(ZOOM):
        left = tx * size - WORLD / 2 - margin
        top = WORLD / 2 - ty * size + margin
        found = tree.query(
            sh.box(left, top - dim * pixel, left + dim * pixel - sx.min(), top + sy.max())
        )
        if not len(found):
            continue
        surface = Image.new("L", (dim, dim))
        draw = ImageDraw.Draw(surface)
        for i in found:
            points = coords[starts[i] : offsets[i]]
            x0 = (points[:, 0] - left) / pixel
            y0 = (top - points[:, 1]) / pixel
            dx = sx[i] / pixel
            dy = sy[i] / pixel
            if min(x0) + dx >= dim or min(y0) >= dim or max(x0) < 0 or max(y0) + dy < 0:
                continue
            edge = list(zip(x0.tolist(), y0.tolist(), strict=True))
            shifted = [(x + dx, y + dy) for x, y in edge]
            draw.polygon(shifted, fill=255)
            for j in range(1, len(edge)):
                draw.polygon([edge[j - 1], edge[j], shifted[j], shifted[j - 1]], fill=255)
        if surface.getbbox() is None:
            continue
        soft = surface.resize((DIM + PAD * 2,) * 2, Image.Resampling.BOX)
        soft = soft.filter(ImageFilter.GaussianBlur(1.2)).crop((PAD, PAD, DIM + PAD, DIM + PAD))
        if soft.getbbox():
            entry(buf, 3, ZOOM, tx, ty, palette(soft))
            count += 1
    print("Soft shadows", count, buf.tell(), flush=True)
    return dict(tiles=count, tileSize=DIM, zoom=ZOOM, azimuth=SUN, altitude=ALTITUDE)
