// Survey coverage belongs to the accepted *initial* batch. A later selective
// scan omits many healthy stations by design. Never infer outages from that.
import { markerPoint, unit, clamp } from './citygeo.js'

export function stationGaps(data, first, replies) {
  if (!data) return null
  const { k, n, pairs } = data.rig
  const online = new Uint8Array(k)
  if (replies != null) {
    let packed
    try {
      packed = atob(replies)
    } catch {
      return null
    }
    if (packed.length !== Math.ceil(k / 8)) return null
    for (let j = 0; j < k; j++) online[j] = (packed.charCodeAt(j >> 3) >> (j & 7)) & 1
  } else {
    if (first?.site !== -1 || typeof first.valid !== 'boolean') return null
    if (first.valid) {
      if (!Array.isArray(first.observedStations)) return null
      let prev = -1
      for (const j of first.observedStations) {
        if (!Number.isInteger(j) || j <= prev || j >= k) return null
        online[j] = 1
        prev = j
      }
    }
  }
  const index = new Int32Array(n).fill(-1)
  const list = []
  let missing = 0
  for (let id = 0; id < k; id++) {
    if (online[id]) continue
    const a = pairs[2 * id],
      b = pairs[2 * id + 1]
    const links = b < 0 ? [a] : [a, b]
    // This is a modeled pair with no independent GPS coordinate. For a
    // unique count, anchor its symbol on one real polyline. Show both reaches.
    const pt = markerPoint(data.mesh, a)
    for (const i of links) {
      index[i] = list.length
      missing++
    }
    list.push({ id, links, pt, uv: unit(pt), order: list.length })
  }
  if (!list.length) return null
  return { list, index, missing }
}

// Reduce in projected screen space, with an anchor that always belongs to
// the displayed group. Hide labels outside the usable map or under a pin.
export function stationGroups(gaps, frame, rect, obstacles, selected) {
  const { left, top, right, bottom } = rect
  const w = right - left,
    h = bottom - top
  if (w < 45 || h < 50) return []
  const z = frame.zoom
  // Keep the water and inspection overlays legible even when the entire
  // instrument grid is offline. Zooming to street level separates the groups.
  const target = w < 520 ? 5 : z < 12 ? 22 : 32
  const side = clamp(Math.sqrt((w * h) / target), 76, 200)
  const step = z >= 18 ? Math.max(54, side * 0.62) : z >= 16 ? side * 0.86 : side
  const grid = new Map()
  const cols = Math.max(1, Math.round(w / step))
  const rows = Math.max(1, Math.round(h / step))
  for (const row of gaps.list) {
    if (row === selected) continue
    const [u, v] = row.uv
    if (u < frame.minx || u > frame.maxx || v < frame.miny || v > frame.maxy) continue
    const [x, y] = row.xy || frame.project(u, v)
    if (!(x >= left && x < right && y >= top && y < bottom)) continue
    const key = Math.floor(((x - left) * cols) / w) + cols * Math.floor(((y - top) * rows) / h)
    let bucket = grid.get(key)
    if (!bucket) {
      bucket = { key, count: 0, xx: 0, yy: 0, items: [] }
      grid.set(key, bucket)
    }
    bucket.count++
    bucket.xx += x
    bucket.yy += y
    bucket.items.push({ row, x, y })
  }
  const placed = []
  const occupied = obstacles.slice()
  for (const group of [...grid.values()].sort((a, b) => b.count - a.count)) {
    const { key, count, items } = group
    const cx = group.xx / count,
      cy = group.yy / count
    const half = count > 1 ? 16 + 4 * Math.ceil(Math.log10(count + 1)) : 15
    let best,
      d = Infinity
    for (const entry of items) {
      const { x, y } = entry
      const distance = (x - cx) ** 2 + (y - cy) ** 2
      if (distance >= d || x < left + half || x > right - half || y < top + 14 || y > bottom - 14)
        continue
      if (occupied.some((b) => x + half > b[0] && x - half < b[2] && y + 15 > b[1] && y - 15 < b[3]))
        continue
      best = entry
      d = distance
    }
    // With only a narrow strip of map left above the bottom sheet the
    // measured site may be under a lens. Use an explicit leader, never snap
    // the underlying location or cover an active diagnosis pin.
    if (!best) {
      let nearest = Infinity,
        anchor
      for (const entry of items) {
        const delta = (entry.x - cx) ** 2 + (entry.y - cy) ** 2
        if (delta < nearest) {
          nearest = delta
          anchor = entry
        }
      }
      const maxDistance = placed.length === 0 ? Math.hypot(w, h) : w < 520 ? 104 : 75
      for (let y = top + 16; y < bottom - 13; y += 8)
        for (let x = left + half; x < right - half; x += 8) {
          const delta = (x - anchor.x) ** 2 + (y - anchor.y) ** 2
          if (delta >= d || delta > maxDistance * maxDistance) continue
          if (occupied.some((b) => x + half > b[0] && x - half < b[2] && y + 15 > b[1] && y - 15 < b[3]))
            continue
          d = delta
          best = { x, y, row: anchor.row, origin: [anchor.x, anchor.y] }
        }
    }
    if (!best) continue
    const { row, x, y, origin } = best
    placed.push({ key, row, x, y, count, origin })
    occupied.push([x - half - 5, y - 8, x + half + 5, y + 8])
  }
  return placed
}
