// All picking, measurement and raster sampling use the public HK1980 grid.
export function project(point, from, to, matrix, scale) {
  const x = (point[0] - from[0]) * scale,
    y = (point[1] - from[1]) * scale
  const terms = [1, x, y, x * x, x * y, y * y, x * x * x, x * x * y, x * y * y, y * y * y]
  let u = to[0],
    v = to[1]
  for (let i = 0; i < 10; i++) {
    u += terms[i] * matrix[i][0]
    v += terms[i] * matrix[i][1]
  }
  return [u, v]
}
export const east = (p, q) => project(p, q.geo, q.origin, q.inv, 1)
export const degrees = (p, q) => project(p, q.origin, q.geo, q.fwd, 0.0001)
export function inside(p, q) {
  const [x, y] = east(p, q)
  let ok = false
  for (const ring of q.boundary)
    for (let j = 0; j < ring.length - 1; j++) {
      const [a, b] = ring[j],
        [c, d] = ring[j + 1]
      const dx = c - a,
        dy = d - b
      const r = Math.min(1, Math.max(0, ((x - a) * dx + (y - b) * dy) / (dx * dx + dy * dy || 1)))
      if ((x - a - dx * r) ** 2 + (y - b - dy * r) ** 2 <= 0.249) return true
      if (b > y !== d > y && x < a + (dx * (y - b)) / dy) ok = !ok
    }
  return ok
}
export function pickOnMap(p, q) {
  if (inside(p, q)) return p
  const [x, y] = east(p, q)
  let closest = Infinity,
    foot
  for (const ring of q.boundary)
    for (let j = 0; j < ring.length - 1; j++) {
      const [a, b] = ring[j],
        [c, d] = ring[j + 1],
        dx = c - a,
        dy = d - b
      const t = clamp(((x - a) * dx + (y - b) * dy) / (dx * dx + dy * dy || 1), 0, 1)
      const u = a + t * dx,
        v = b + t * dy,
        distance = (u - x) ** 2 + (v - y) ** 2
      if (distance < closest) {
        closest = distance
        foot = [u, v]
      }
    }
  return degrees(foot, q)
}
// Enumerate every bounding box in the region, never a fixed top-k sample.
// The display may simplify a line at low zoom. Selection always uses its full path.
function visitGrid(mesh, x, y, r, visit) {
  const { blocks, cols, rows, step } = mesh
  const [X, Y] = mesh.q.grid
  const a = clamp(Math.floor((x - X - r) / step), 0, cols - 1)
  const b = clamp(Math.floor((x - X + r) / step), 0, cols - 1)
  const c = clamp(Math.floor((Y - y - r) / step), 0, rows - 1)
  const d = clamp(Math.floor((Y - y + r) / step), 0, rows - 1)
  for (let lane = c; lane <= d; lane++) {
    for (let u = a; u <= b; u++) {
      const ids = blocks[lane * cols + u]
      if (ids) for (const i of ids) visit(i)
    }
  }
  return a === 0 && c === 0 && b === cols - 1 && d === rows - 1
}
export function visibleLinks(mesh, p, r, z) {
  if (z < 10.8) return mesh.overview
  if (z < 12) return mesh.regional
  if (r > 9000) return mesh.links
  const [x, y] = east(p, mesh.q)
  const used = new Set()
  visitGrid(mesh, x, y, r * 1.02 + 25, (i) => used.add(i))
  return Array.from(used, (i) => mesh.links[i])
}

export function locate(point, mesh, exclude = [], fixed = -1, eligible = null, reach = Infinity) {
  const [x, y] = east(point, mesh.q)
  const skip = new Set(exclude)
  let best = reach * reach,
    id = -1,
    foot
  const test = (i) => {
    if (skip.has(i)) return
    skip.add(i)
    if (eligible && !eligible(mesh.links[i])) return
    const g = mesh.links[i].metric
    for (let k = 2; k < g.length; k += 2) {
      const a = g[k - 2],
        b = g[k - 1],
        u = g[k] - a,
        v = g[k + 1] - b
      const f = clamp(((x - a) * u + (y - b) * v) / (u * u + v * v || 1), 0, 1)
      const dx = x - a - u * f,
        dy = y - b - v * f,
        dist = dx * dx + dy * dy
      if (dist < best || (dist === best && (id < 0 || i < id))) {
        id = i
        best = dist
        foot = [a + u * f, b + v * f]
      }
    }
  }
  if (fixed >= 0) test(fixed)
  else
    for (let radius = 128; ; radius *= 2) {
      const exhausted = visitGrid(mesh, x, y, radius, test)
      if (exhausted || best <= radius * radius) break
    }
  if (id < 0 && eligible) return null
  if (id < 0) throw Error('No available host')
  return { i: id, point, offset: Math.sqrt(best), foot: degrees(foot, mesh.q) }
}
// The solver retains its connecting edges. Only the catalogued routes on the
// editing map can carry faults. Screen tolerance never becomes a model length.
export function faultRoute(edge) {
  return !!edge && edge.k !== 'tie' && edge.k !== 'reservoir'
}
export function routeVisible(edge, mesh, zoom, mpp) {
  if (!faultRoute(edge)) return false
  if (zoom < 9.2 && edge.l < mpp * 0.35 && edge.d < (mesh.mode === 'drain' ? 1450 : 400)) return false
  return zoom >= 12 || (zoom >= 10.8 ? edge.regional : edge.overview)
}
function onRoute(near, mesh) {
  if (!near) return null
  const foot = near.foot.map((x) => Math.round(x * 1e7) / 1e7)
  if (!inside(foot, mesh.q)) return null
  return { i: near.i, point: foot, foot, offset: 0 }
}
export function routeAt(point, mesh, zoom, mpp, touch = false) {
  // Do not skip occupied links. Reselecting a link edits its original marker.
  // At most twelve metres for a tap and never more than the screen hit area.
  const reach = Math.min(12, Math.max(0.15, mpp * (touch ? 15 : 9)))
  return onRoute(
    locate(point, mesh, [], -1, (e) => routeVisible(e, mesh, zoom, mpp), reach),
    mesh,
  )
}
export function routeById(mesh, i) {
  const e = mesh.links[i]
  if (!faultRoute(e)) return null
  const selected = onRoute(locate([e.x, e.y], mesh, [], i), mesh)
  if (selected) return selected
  // A label may be outside the city for a boundary-spanning polyline. Use
  // an actual vertex inside the city, never an arbitrary point on its border.
  for (let j = 0; j < e.metric.length; j += 2) {
    const foot = degrees([e.metric[j], e.metric[j + 1]], mesh.q)
    const item = onRoute({ i, foot }, mesh)
    if (item) return item
  }
  return null
}
export function onNetwork(mesh, world) {
  const seen = new Set()
  return (
    world?.sites?.every(([i, level, x, y]) => {
      if (
        !Number.isInteger(i) ||
        !faultRoute(mesh.links[i]) ||
        seen.has(i) ||
        !Number.isInteger(x) ||
        !Number.isInteger(y)
      )
        return false
      seen.add(i)
      const point = [x / 1e7, y / 1e7]
      return inside(point, mesh.q) && locate(point, mesh, [], i).offset <= 0.02
    }) === true
  )
}
// Presentation only. Never rewrite the signed estimate, the observations or
// the coordinates used by the independent scorer. The line ID belongs to
// this specific estimate, never to the judge's answer or a nearer neighbour.
export function markerPoint(mesh, i, point) {
  const edge = mesh.links[i]
  if (!edge) return point
  return locate(point || [edge.x, edge.y], mesh, [], i).foot
}
export function gridIndex(p, q) {
  const [x, y] = east(p, q)
  const [X, Y, W, H] = q.grid
  const u = Math.round((x - X) / 5),
    v = Math.round((Y - y) / 5)
  return u >= 0 && v >= 0 && u < W && v < H ? v * W + u : -1
}
export function unit(p) {
  return [
    p[0] / 360 + 0.5,
    0.5 - Math.log(Math.tan(Math.PI / 4 + (p[1] * Math.PI) / 360)) / (2 * Math.PI),
  ]
}
export function prepare(data, q) {
  data.q = q
  data.path = q.boundary.map((ring) => new Float64Array(ring.flatMap((x) => unit(degrees(x, q)))))
  data.byID = new Map()
  const [X, Y, W, H] = q.grid,
    step = 256
  const cols = Math.ceil((5 * W) / step),
    rows = Math.ceil((5 * H) / step)
  const blocks = new Array(cols * rows)
  Object.assign(data, { blocks, step, cols, rows, overview: [], regional: [] })
  const drain = data.mode === 'drain'
  data.links.forEach((v, i) => {
    const m = new Float64Array(v.g.length * 2),
      p = new Float64Array(m.length)
    let a = 1,
      b = 1,
      c = 0,
      d = 0,
      left = cols,
      right = 0,
      top = rows,
      bottom = 0
    for (let j = 0; j < v.g.length; j++) {
      const t = v.g[j],
        [e, n] = east(t, q),
        u = clamp(Math.floor((e - X) / step), 0, cols - 1),
        h = clamp(Math.floor((Y - n) / step), 0, rows - 1)
      left = Math.min(left, u)
      right = Math.max(right, u)
      top = Math.min(top, h)
      bottom = Math.max(bottom, h)
      m[2 * j] = e
      m[2 * j + 1] = n
      const [x, y] = unit(t)
      a = Math.min(a, x)
      b = Math.min(b, y)
      c = Math.max(c, x)
      d = Math.max(d, y)
      p[2 * j] = x
      p[2 * j + 1] = y
    }
    for (let row = top; row <= bottom; row++)
      for (let u = left; u <= right; u++) {
        const k = row * cols + u
        if (blocks[k]) blocks[k].push(i)
        else blocks[k] = [i]
      }
    v.metric = m
    v.merc = p
    v.bounds = [a, b, c, d]
    v.i = i
    v.name = v.id.startsWith('WT') ? ['東成里', 'Tung Shing Lei'] : data.names[v.n]
    data.byID.set(v.id, i)
    const key = drain
      ? v.d >= 1200 || v.k === 'tube' || (v.k === 'ch' && v.l >= 100)
      : v.d >= 350 || v.k === 'primary' || v.wet
    v.overview = !!key
    v.regional = !!(key || (drain ? v.d >= 525 || v.l >= 45 : v.d >= 250 || v.l >= 85))
    if (v.overview) data.overview.push(v)
    if (v.regional) data.regional.push(v)
    v.g = null
  })
  return data
}
export function example(mesh) {
  // Three places across the harbour, the New Territories and Lantau.
  const ids =
    mesh.mode === 'drain' ? ['SWD7061807', 'SWD4061772', 'SWD7045158'] : ['W29317', 'W14129', 'W31107']
  return ids.map((id, j) => {
    const item = routeById(mesh, mesh.byID.get(id))
    if (!item) throw Error('Missing example route')
    return { ...item, level: [93, 78, 85][j] }
  })
}
export function parseFrame(data, t, key) {
  const [magic, n, k, count] = new Uint32Array(data, 0, 4)
  if (magic !== 0x32444954 || (k !== 4 && k !== 3) || 16 + n * k * 4 + count * 8 !== data.byteLength)
    throw new Error('Invalid TIDE frame')
  const series = Array.from({ length: k }, (_, i) => new Float32Array(data, 16 + n * i * 4, n))
  const wet = new Uint32Array(data, 16 + n * k * 4)
  return { t, key, series, wet }
}
export function atDepth(point, frame, q) {
  if (!frame?.wet.length) return 0
  const idx = gridIndex(point, q),
    v = frame.wet
  for (let j = 0; j < v.length; j += 2) if (v[j] === idx) return v[j + 1] / 10
  return 0
}
export const shortDistance = (m) => (m >= 1000 ? (m / 1000).toFixed(2) + ' km' : Math.round(m) + ' m')
export const nameOf = (entry, en) => entry?.[en ? 1 : 0] || entry?.[0] || ''
export const listNumber = (n, d = 0) =>
  Number(n || 0).toLocaleString('en-US', { maximumFractionDigits: d })
export function fitBox(q) {
  let a = Infinity,
    b = Infinity,
    c = -Infinity,
    d = -Infinity
  for (const xy of q.boundary[0]) {
    const [x, y] = degrees(xy, q)
    a = Math.min(a, x)
    b = Math.min(b, y)
    c = Math.max(c, x)
    d = Math.max(d, y)
  }
  return [
    [a, b],
    [c, d],
  ]
}
export const clamp = (v, min, max) => Math.min(Math.max(v, min), max)
export function stamp(t) {
  return t
    ? t.slice(0, 4) +
        '/' +
        t.slice(4, 6) +
        '/' +
        t.slice(6, 8) +
        ' · ' +
        t.slice(8, 10) +
        ':' +
        t.slice(10, 12)
    : ''
}
export function note(s, zh, en) {
  return s.en ? en : zh
}
export function keyboardMatch(text) {
  return String(text ?? '')
    .toLowerCase()
    .replace(/[\s,./·\-]/g, '')
}

// The host may be kilometres away. Name the actual pin, keep the receiving
// asset ID separate, and never present an inferred pin as a street address.
const nearbyPins = new WeakMap()
const localLandmarks = new Set(['rd', 'EST', 'VIL', 'PAR', 'DIS', 'MIN', 'SIT', 'IST'])
export function pinName(s, site) {
  const link = s.net.links[site.i]
  if (!link) return ''
  const host = nameOf(link.name, s.en) || link.id
  const p = site.point
  if (!p) return host
  const offset = site.offset ?? locate(p, s.net, [], site.i).offset
  if (offset <= 12) return host
  if (!nearbyPins.has(p)) {
    let best,
      distance2 = Infinity
    for (const r of s.data.places) {
      if (!localLandmarks.has(r[5])) continue
      const d = ((p[0] - r[0]) * 102915) ** 2 + ((p[1] - r[1]) * 110735) ** 2
      if (d < distance2 && d < (r[5] === 'rd' ? 90 : 440) ** 2) {
        distance2 = d
        best = r
      }
    }
    nearbyPins.set(p, best)
  }
  const near = nearbyPins.get(p)
  const label = near?.[s.en ? 3 : 2]
  if (label) return s.en ? 'Near ' + label : label + '附近'
  return p[1].toFixed(4) + '°N ' + p[0].toFixed(4) + '°E'
}

// Rounded posteriors may equal 1.0 numerically. Never render certainty.
export function probability(p, digits = 2) {
  const unit = 10 ** -digits
  const ratio = 100 * p
  if (ratio > 100 - unit) return '>' + listNumber(100 - unit, digits) + '%'
  if (ratio < unit) return '<' + listNumber(unit, digits) + '%'
  return listNumber(ratio, digits) + '%'
}

// A short place name is used only on the compact overview badges.
// The detailed view always retains the coordinate, street and link.
const areaCache = new WeakMap()
export function nearbyLabel(s, site) {
  const pt = site.point
  if (!pt) return pinName(s, site)
  if (!areaCache.has(pt)) {
    let best = null,
      distance = Infinity
    for (const p of s.data.places) {
      if (p[4] > 11.1) break
      if (p[5] !== 'DIS' && p[5] !== 'TOW') continue
      const d = ((pt[0] - p[0]) * 102915) ** 2 + ((pt[1] - p[1]) * 110735) ** 2
      if (d < distance && d < 1600 ** 2) {
        best = p
        distance = d
      }
    }
    areaCache.set(pt, best)
  }
  const p = areaCache.get(pt)
  if (!p) return pinName(s, site)
  return s.en ? (p[3] === 'Central District' ? 'Central' : p[3]) : p[2]
}

const districtCache = new WeakMap()
export function districtOf(s, item) {
  const pt = item.point,
    q = s.data.projection
  if (!pt) return ''
  if (!districtCache.has(pt)) {
    const xy = east(pt, q)
    const entry = q.districts.find((d) => {
      if (!d.box) {
        let a = Infinity,
          b = Infinity,
          c = -Infinity,
          e = -Infinity
        for (const [x, y] of d.ring) {
          a = Math.min(a, x)
          b = Math.min(b, y)
          c = Math.max(c, x)
          e = Math.max(e, y)
        }
        d.box = [a, b, c, e]
      }
      const [x, y] = xy,
        [x1, y1, x2, y2] = d.box
      return (
        x >= x1 - 0.5 &&
        x <= x2 + 0.5 &&
        y >= y1 - 0.5 &&
        y <= y2 + 0.5 &&
        inside(pt, { ...q, boundary: [d.ring] })
      )
    })
    districtCache.set(pt, entry?.name || null)
  }
  return nameOf(districtCache.get(pt), s.en).replace(/ District$/, '')
}
