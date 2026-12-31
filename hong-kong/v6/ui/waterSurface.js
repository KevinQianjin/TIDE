// One terrain projection in both the challenge and the hydraulic inspection map.
// Each (index, mm) pair is a 5 m cell. At low zoom preserve the largest depth
// within a display pixel rather than treating the smoothed pixels as measured area.
import { east, degrees, clamp } from './citygeo'
const ramp = [
  [85, 220, 239],
  [40, 192, 255],
  [0, 131, 246],
  [29, 82, 230],
  [52, 54, 211],
  [48, 24, 160],
]
export function paintDepth(c, cells, q, center, mpp, widthPx, heightPx, position, view) {
  if (!cells?.length) return
  if (view?.perspective) return drawGroundWater(c, cells, q, view, widthPx, heightPx)
  const [X, Y, W, H] = q.grid
  const origin = east(center, q)
  const ix = (origin[0] - X) / 5,
    iy = (Y - origin[1]) / 5,
    px = 5 / mpp
  const u = Math.max(0, Math.floor(ix - widthPx / px / 2 - 10)),
    v = Math.max(0, Math.floor(iy - heightPx / px / 2 - 10))
  const w = Math.min(W - u, Math.ceil(widthPx / px) + 22),
    h = Math.min(H - v, Math.ceil(heightPx / px) + 22)
  if (w < 1 || h < 1) return
  const o = position(degrees([X + u * 5, Y - v * 5], q))
  const e = position(degrees([X + (u + w) * 5, Y - v * 5], q))
  const t = position(degrees([X + u * 5, Y - (v + h) * 5], q))
  const a = (e[0] - o[0]) / w,
    b = (e[1] - o[1]) / w,
    d = (t[0] - o[0]) / h,
    k = (t[1] - o[1]) / h
  const layer = document.createElement('canvas')
  const bins = Math.max(1, Math.round(2.8 / px))
  const width = Math.ceil(w / bins),
    height = Math.ceil(h / bins)
  if (width * height > 8000000) return
  layer.width = width
  layer.height = height
  const ctx = layer.getContext('2d'),
    img = ctx.createImageData(width, height)
  const mm = new Uint32Array(width * height)
  for (let j = 0; j < cells.length; j += 2) {
    const x = (cells[j] % W) - u,
      y = Math.floor(cells[j] / W) - v
    if (x < 0 || x >= w || y < 0 || y >= h) continue
    const i = Math.floor(y / bins) * width + Math.floor(x / bins)
    if (cells[j + 1] > mm[i]) mm[i] = cells[j + 1]
  }
  for (let j = 0; j < mm.length; j++)
    if (mm[j]) {
      const i = 4 * j
      const rate = clamp(Math.sqrt(Math.max(0, mm[j] - 10) / 480) * 4.999, 0, 4.999),
        p = rate | 0
      for (let ch = 0; ch < 3; ch++)
        img.data[i + ch] = Math.round(ramp[p][ch] + (ramp[p + 1][ch] - ramp[p][ch]) * (rate - p))
      img.data[i + 3] = Math.min(222, 150 + mm[j] * 0.42)
    }
  ctx.putImageData(img, 0, 0)
  c.save()
  c.transform(a * bins, b * bins, d * bins, k * bins, o[0] - (a + d) * 0.5, o[1] - (b + k) * 0.5)
  c.imageSmoothingEnabled = true
  c.imageSmoothingQuality = 'medium'
  c.drawImage(layer, 0, 0)
  if (px < 3) {
    c.globalAlpha = 0.24
    for (const [x, y] of [
      [-0.8, 0],
      [0.8, 0],
      [0, 0.8],
      [0, -0.8],
    ])
      c.drawImage(layer, x, y)
  }
  c.restore()
}

// In a pitched view a single affine image cannot follow the slopes. Project
// each corner of the same registered 5 m cell, sharing vertices along edges.
// Only sub-pixel cells merge and the exact sampled depth remains unchanged.
function drawGroundWater(c, cells, q, view, width, height) {
  const [X, Y, W, H] = q.grid
  const [cx, cy] = east(view.center, q)
  const u = (cx - X) / 5,
    v = (Y - cy) / 5
  const range = view.span / 5 + 4
  const stride = Math.max(1, Math.round((2.6 * view.mpp) / 5))
  const wet = new Map()
  for (let j = 0; j < cells.length; j += 2) {
    const ix = cells[j] % W,
      iy = Math.floor(cells[j] / W)
    if (Math.abs(ix - u) > range || Math.abs(iy - v) > range) continue
    const id = ix - (ix % stride) + W * (iy - (iy % stride))
    if ((wet.get(id) || 0) < cells[j + 1]) wet.set(id, cells[j + 1])
  }
  if (!wet.size) return
  const verts = new Map()
  const at = (x, y) => {
    const k = y * (W + 1) + x
    if (!verts.has(k)) {
      const p = degrees([X + (x - 0.5) * 5, Y - (y - 0.5) * 5], q)
      verts.set(k, view.point(p))
    }
    return verts.get(k)
  }
  const paths = new Map()
  c.save()
  c.lineJoin = 'round'
  for (const [id, depth] of wet) {
    const x = id % W,
      y = Math.floor(id / W),
      r = Math.min(W, x + stride),
      b = Math.min(H, y + stride)
    const ps = [at(x, y), at(r, y), at(r, b), at(x, b)]
    if (
      ps.every((p) => p[0] < 0) ||
      ps.every((p) => p[0] > width) ||
      ps.every((p) => p[1] < 0) ||
      ps.every((p) => p[1] > height)
    )
      continue
    const qd = Math.min(500, Math.max(1, Math.round(depth)))
    if (!paths.has(qd)) paths.set(qd, new Path2D())
    const path = paths.get(qd)
    path.moveTo(...ps[0])
    path.lineTo(...ps[1])
    path.lineTo(...ps[2])
    path.lineTo(...ps[3])
    path.closePath()
  }
  for (const [mm, path] of paths) {
    const rate = clamp(Math.sqrt(Math.max(0, mm - 10) / 480) * 4.999, 0, 4.999)
    const i = Math.floor(rate)
    const color = ramp[i].map((v, k) => Math.round(v + (ramp[i + 1][k] - v) * (rate - i)))
    c.fillStyle = 'rgb(' + color.join(',') + ')'
    c.globalAlpha = Math.min(222, 150 + mm * 0.42) / 255
    c.fill(path)
    c.lineWidth = stride > 1 ? 1.8 : 0.7
    c.globalAlpha = stride > 1 ? 0.45 : 0.23
    c.strokeStyle = c.fillStyle
    c.stroke(path)
  }
  c.restore()
}
