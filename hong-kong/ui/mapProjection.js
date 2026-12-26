// Shared camera transform for the question editor and public blind display.
// All measured points use MapLibre's ground projection. Screen space here is
// in CSS pixels, including on HiDPI devices.
import { unit, clamp, east, degrees } from './citygeo.js'
const earth = 40075016.68557849
export function longitudeLatitude(u, v) {
  return [(u - 0.5) * 360, (Math.atan(Math.sinh((0.5 - v) * 2 * Math.PI)) * 180) / Math.PI]
}
function coarseGrid(map, left, top, right, bottom, w, h) {
  // Sample a modest grid while moving across many thousands of pipes.
  // On moveend the exact terrain projection replaces every preview vertex.
  const cols = clamp(Math.ceil(w / 52), 8, 38),
    rows = clamp(Math.ceil(h / 45), 8, 32)
  const xx = new Float64Array((cols + 1) * (rows + 1)),
    yy = new Float64Array(xx.length)
  const dx = (right - left) / cols,
    dy = (bottom - top) / rows
  for (let j = 0; j <= rows; j++)
    for (let i = 0; i <= cols; i++) {
      const point = map.project(longitudeLatitude(left + i * dx, top + j * dy))
      const k = j * (cols + 1) + i
      xx[k] = point.x
      yy[k] = point.y
    }
  return (x, y) => {
    const u = (x - left) / dx,
      v = (y - top) / dy
    const i = clamp(Math.floor(u), 0, cols - 1),
      j = clamp(Math.floor(v), 0, rows - 1)
    const a = u - i,
      b = v - j,
      k = j * (cols + 1) + i,
      n = k + cols + 1
    const f = (p) => (p[k] * (1 - a) + p[k + 1] * a) * (1 - b) + (p[n] * (1 - a) + p[n + 1] * a) * b
    return [f(xx), f(yy)]
  }
}
// Panning, tilt, style changes and newly decoded elevation tiles invalidate the
// frame. No geometry is shared between maps or retained after their removal.
const frames = new WeakMap()
export function viewFrame(map, w, h) {
  let last = frames.get(map)
  if (!last) {
    last = {}
    frames.set(map, last)
    const invalidate = () => {
      last.view = null
    }
    map.on('move', invalidate)
    map.on('terrain', invalidate)
    map.on('style.load', invalidate)
    map.on('sourcedata', (event) => {
      if (event.sourceId === 'hk-dem') invalidate()
    })
  }
  const moving = map.isMoving()
  const center = map.getCenter().toArray(),
    zoom = map.getZoom(),
    pitch = map.getPitch(),
    bearing = map.getBearing()
  const s = 512 * 2 ** zoom,
    [cx, cy] = unit(center),
    tx = w / 2 - cx * s,
    ty = h / 2 - cy * s
  const mpp = (earth * Math.cos((center[1] * Math.PI) / 180)) / s
  const perspective = !!(pitch || bearing || map.getTerrain?.())
  const state = [...center, zoom, pitch, bearing]
  const key = [...state, w, h, perspective, map.getCameraTargetElevation?.()].join(',')
  if (!moving && last.key === key && last.view) return last.view
  const camera = state.map((q) => q.toFixed(6)).join(',')
  let minx = -tx / s,
    miny = -ty / s,
    maxx = (w - tx) / s,
    maxy = (h - ty) / s
  const native = (p) => {
    const q = map.project([p[0], p[1]])
    return [q.x, q.y]
  }
  if (perspective) {
    const bounds = map.getBounds()
    const [l, t] = unit(bounds.getNorthWest().toArray()),
      [r, b] = unit(bounds.getSouthEast().toArray())
    // Also cover raised foreground, shoulders and features spanning tile edges.
    const margin = Math.min(1000, 80 + mpp * 48) / earth
    if (r > l && b > t) {
      minx = l - margin
      miny = t - margin
      maxx = r + margin
      maxy = b + margin
    }
  }
  const project = perspective
    ? moving && zoom < 14
      ? coarseGrid(map, minx, miny, maxx, maxy, w, h)
      : (u, v) => native(longitudeLatitude(u, v))
    : (u, v) => [tx + s * u, ty + s * v]
  const point = perspective ? native : (p) => project(...unit(p))
  const span = Math.hypot(Math.max(cx - minx, maxx - cx), Math.max(cy - miny, maxy - cy)) * earth
  const contains = (p) => {
    const [u, v] = unit(p)
    return u >= minx && u <= maxx && v >= miny && v <= maxy
  }
  const frame = {
    paths: perspective && !moving ? new WeakMap() : null,
    camera,
    center,
    zoom,
    s,
    pitch,
    bearing,
    mpp,
    minx,
    miny,
    maxx,
    maxy,
    span,
    project,
    point,
    contains,
    perspective,
  }
  if (!moving) {
    last.key = key
    last.view = frame
  }
  return frame
}

export function traceGeometry(ctx, item, view) {
  const p = item.merc
  // Public scans and every forecast minute share the same ground vertices.
  if (view.paths) {
    let xy = view.paths.get(p)
    if (!xy) {
      xy = new Float32Array(p.length)
      for (let i = 0; i < p.length; i += 2) {
        const point = view.project(p[i], p[i + 1])
        xy[i] = point[0]
        xy[i + 1] = point[1]
      }
      view.paths.set(p, xy)
    }
    ctx.moveTo(xy[0], xy[1])
    for (let i = 2; i < xy.length; i += 2) ctx.lineTo(xy[i], xy[i + 1])
    return [xy[0], xy[1]]
  }
  const start = view.project(p[0], p[1])
  ctx.moveTo(start[0], start[1])
  for (let j = 2; j < p.length; j += 2) {
    const pt = view.project(p[j], p[j + 1])
    ctx.lineTo(pt[0], pt[1])
  }
  return start
}
export function rainBoundary(ctx, view, point, radius, q) {
  // The radius is measured in the same HK1980 metric grid as the rainfall.
  const [x, y] = east(point, q)
  const steps = clamp(Math.ceil((radius / view.mpp) * 0.75), 28, 144)
  const [cx, cy] = view.point(point)
  ctx.beginPath()
  let r = 0
  for (let j = 0; j < steps; j++) {
    const a = (2 * Math.PI * j) / steps
    const [u, v] = view.point(degrees([x + radius * Math.cos(a), y + radius * Math.sin(a)], q))
    if (!j) ctx.moveTo(u, v)
    else ctx.lineTo(u, v)
    r = Math.max(r, Math.hypot(u - cx, v - cy))
  }
  ctx.closePath()
  return [cx, cy, Math.max(1, r)]
}
