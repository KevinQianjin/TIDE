// Decorative facade tones. Geometry and heights come exclusively from the public atlas.
// The 64 px repeating facade doubles its storey pitch once per zoom level.
// These decorative details never enter the evidence stream or the hydraulic model.
const cache = new Map()
const setColor = (rgba, k, col, lum = 0) => {
  for (let i = 0; i < 3; i++) rgba[k + i] = Math.max(0, Math.min(255, Math.round(col[i] + lum)))
  rgba[k + 3] = 255
}
function tint(i, j, z) {
  const a = Math.sin(24.127 * i + 57.113 * j + z * 326.72) * 846.21157
  return a - Math.floor(a)
}
function curtain(kind, night, zoom) {
  const n = 128
  const floor = 2 ** (zoom - 13)
  const width = kind === 1 ? floor * 0.5 : floor
  const data = new Uint8Array(n * n * 4)
  const glass = (
    night
      ? [
          [54, 83, 110],
          [44, 81, 116],
          [55, 83, 105],
        ]
      : [
          [191, 208, 219],
          [151, 192, 214],
          [173, 199, 210],
        ]
  )[kind]
  const wall = (
    night
      ? [
          [75, 103, 134],
          [68, 105, 133],
          [82, 100, 117],
        ]
      : [
          [237, 242, 245],
          [188, 219, 232],
          [230, 223, 206],
        ]
  )[kind]
  for (let y = 0; y < n; y++) {
    const row = Math.floor(y / floor)
    const v = ((y + 0.5) % floor) / floor
    for (let x = 0; x < n; x++) {
      const column = Math.floor(x / width)
      const u = ((x + 0.5) % width) / width
      const edge =
        u < 0.06 + (kind !== 1 ? 0.08 : 0) ||
        v < 0.18 ||
        (kind !== 1 && (v < 0.3 || v > 0.91 || u > 0.87))
      const a = tint(column, row, kind),
        b = tint(Math.floor(column / 3), row, kind),
        c = tint(column, 0, kind)
      const lit = night && !edge && a * 0.49 + b * 0.51 > (kind === 0 ? 0.68 : 0.63)
      const base = lit ? (b < 0.83 ? [165, 215, 240] : [255, 210, 147]) : edge ? wall : glass
      let light = lit ? -50 + 60 * c : edge ? -5 + 8 * b : -11 + 16 * a + 14 * c - 10 * v
      if (!edge && kind === 1 && (column % 8 === 1 || column % 8 === 0)) light += 10
      setColor(data, (y * n + x) * 4, base, light)
    }
  }
  return { width: n, height: n, data }
}
function bay(night) {
  const n = 256,
    data = new Uint8Array(n * n * 4)
  for (let y = 0; y < n; y++)
    for (let x = 0; x < n; x++) {
      const a = (x * 2 * Math.PI) / n,
        b = (y * 2 * Math.PI) / n
      const swell = Math.sin(a + 3 * b + 0.5 * Math.cos(5 * a - 3 * b)) + 0.7 * Math.cos(4 * a - 2 * b)
      const p =
        b + 0.075 * Math.sin(a + b) + 0.06 * Math.sin(5 * a - 4 * b) + 0.018 * Math.cos(12 * a + 6 * b)
      const r =
        Math.sin(28 * p + 4 * a) +
        Math.sin(41 * p - 8 * a) +
        0.8 * Math.sin(75 * p - 2 * a) +
        0.7 * Math.sin(56 * p + 6 * a)
      const glint = Math.pow(Math.max(0, r * 0.29), 3)
      setColor(
        data,
        4 * (x + n * y),
        night ? [12, 53, 81] : [142, 207, 232],
        (night ? 0.7 : 1) * (swell * 2 + r * 1.7 + glint * 37 + (tint(x, y, 2) - 0.5) * 3),
      )
    }
  return { width: n, height: n, data }
}
export function bindTextures(map) {
  const install = (id) => {
    const m = /^tide-(day|night)-(bay|[012])-(\d+)$/.exec(id)
    if (!m || map.hasImage(id) || (+m[3] !== 0 && (+m[3] < 15 || +m[3] > 19))) return
    if (!cache.has(id))
      cache.set(id, m[2] === 'bay' ? bay(m[1] === 'night') : curtain(+m[2], m[1] === 'night', +m[3]))
    map.addImage(id, cache.get(id), { pixelRatio: m[2] === 'bay' ? 1 : 2 })
  }
  // Pre-register the complete set before the workers resolve their first
  // cross-fade. Lazy requests alone can leave a neighbouring tile without walls.
  map.on('style.load', () => {
    const theme = map.getStyle().metadata?.['tide:theme']
    if (!theme) return
    install('tide-' + theme + '-bay-0')
    for (let k = 0; k < 3; k++)
      for (let z = 15; z <= 19; z++) install('tide-' + theme + '-' + k + '-' + z)
  })
  map.on('styleimagemissing', ({ id }) => install(id))
}
export function useMaterials(style, night) {
  style.metadata = { ...style.metadata, 'tide:theme': night ? 'night' : 'day' }
  const prefix = night ? 'tide-night-' : 'tide-day-'
  // A separate thin cap keeps decorative windows on walls only. At lower
  // zoom levels a single coloured extrusion replaces both detailed layers.
  const original = style.layers.find((l) => l.id === 'hk-skyline')
  const paint = original.paint
  const h = paint['fill-extrusion-height']
  const image = (type, z) => ['image', prefix + type + '-' + z]
  const curtain = (z) => [
    'case',
    ['>', h, 115],
    image(1, z),
    ['==', ['%', ['coalesce', ['id'], 0], 4], 1],
    image(2, z),
    image(0, z),
  ]
  const visibility = original.layout.visibility
  original.maxzoom = 14
  const walls = {
    ...original,
    id: 'hk-curtain',
    minzoom: 14,
    maxzoom: 24,
    paint: {
      ...paint,
      'fill-extrusion-pattern': [
        'step',
        ['zoom'],
        curtain(15),
        16,
        curtain(16),
        17,
        curtain(17),
        18,
        curtain(18),
        19,
        curtain(19),
      ],
    },
  }
  delete walls.paint['fill-extrusion-color']
  delete walls.paint['fill-extrusion-roof-color']
  const roof = {
    ...walls,
    id: 'hk-terrace',
    paint: {
      'fill-extrusion-color': [
        'case',
        ['==', ['get', 'k'], 2],
        night ? '#415d71' : '#d6e5e1',
        night ? '#56718e' : '#f2f4f7',
      ],
      'fill-extrusion-height': ['+', h, 0.12],
      'fill-extrusion-base': h,
    },
  }
  style.layers.push(walls, roof)
  for (const [base, id] of [
    ['water', 'hk-harbor'],
    ['harbour-sea', 'hk-bay'],
  ]) {
    const pos = style.layers.findIndex((layer) => layer.id === base)
    if (pos < 0) continue
    style.layers.splice(pos + 1, 0, {
      ...style.layers[pos],
      id,
      minzoom: 12,
      layout: { visibility },
      paint: {
        'fill-pattern': prefix + 'bay-0',
        'fill-opacity': ['interpolate', ['linear'], ['zoom'], 12, 0, 14, 1],
      },
    })
  }
  return style
}
