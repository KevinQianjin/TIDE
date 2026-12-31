import { viewFrame, traceGeometry as outlines, rainBoundary } from './mapProjection'
import {
  sceneStyle,
  harborView,
  depthPreference,
  changeDepth,
  pitchFor,
  setInteractions,
} from './terrain'
import { DepthButton } from './depthButton'
import { createPortal } from 'react-dom'
import { InlineFlood } from './city'
import { paintDepth } from './waterSurface'
import { FaultLens } from './faultLens'
import { stationGaps } from './stationMap'
import { StationLayer } from './stationLayer'
// Geography and linework are public. The judge fetches one fixed atlas,
// independent of pans, searches, zoom level, sensor IDs and hidden pins.
import React, { useEffect, useState, useRef, useMemo } from 'react'
import { Map as MapGL, addProtocol, setWorkerCount } from '/vendor/maplibre-gl.mjs'
import { LocateFixed, Plus, Minus, Search, X, ArrowUpRight } from 'lucide-react'
import {
  prepare,
  unit,
  east,
  atDepth,
  inside,
  visibleLinks,
  markerPoint,
  locate,
  fitBox,
  clamp,
  nameOf,
} from './citygeo'
import { style, dataLayers } from './stylemap'
import { parseDevice } from './blindDevice'
import { calibration } from './modelInstrument'
setWorkerCount(Math.min(2, navigator.hardwareConcurrency || 1))
let atlas, base
const get = async (url, binary = false) => {
  const response = await fetch(url)
  if (!response.ok) throw new Error('MAP')
  return binary ? response.arrayBuffer() : response.json()
}
async function tiles() {
  const bytes = await get('/blind/atlas', true)
  const v = new DataView(bytes)
  const all = new Map()
  for (let i = 0; i < bytes.byteLength; ) {
    const z = v.getUint32(i, true),
      x = v.getUint32(i + 4, true),
      y = v.getUint32(i + 8, true),
      n = v.getUint32(i + 12, true)
    i += 16
    all.set([z, x, y].join('/'), new Uint8Array(bytes, i, n))
    i += n
  }
  if (all.size !== 228) throw new Error('ATLAS')
  return all
}
addProtocol('tidemap', async ({ url }, controller) => {
  const table = await (atlas ??= tiles())
  const tile = table.get(url.replace('tidemap://base/', ''))
  if (!tile) return { data: new ArrayBuffer(0) }
  controller.signal.throwIfAborted?.()
  const stream = new Blob([tile]).stream().pipeThrough(new DecompressionStream('gzip'))
  return { data: await new Response(stream).arrayBuffer() }
})
export function basemap(night) {
  const cfg = style(night)
  cfg.layers = cfg.layers.filter((x) => !dataLayers.includes(x.id))
  cfg.sources.hk.tiles = ['tidemap://base/{z}/{x}/{y}']
  cfg.sources.hk.maxzoom = 13
  cfg.sources.terrain = {
    type: 'image',
    url: location.origin + '/relief.webp',
    coordinates: [
      [113.81459692, 22.57153753],
      [114.50496467, 22.57161084],
      [114.50394445, 22.13526146],
      [113.81572316, 22.13518984],
    ],
  }
  const idx = cfg.layers.findIndex((l) => l.id === 'water')
  cfg.layers.splice(idx, 0, {
    id: 'terrain',
    type: 'raster',
    source: 'terrain',
    paint: {
      'raster-fade-duration': 0,
      'raster-opacity': ['interpolate', ['linear'], ['zoom'], 9, night ? 0.7 : 0.93, 14, 0.54, 18, 0.1],
    },
  })
  cfg.layers.find((x) => x.id === 'mask').paint['fill-color'] = night ? '#0b192a' : '#e5edf2'
  const sea = cfg.layers.find((x) => x.id === 'harbour-sea')
  sea.paint['fill-color'] = night ? '#123650' : '#abdbf3'
  return cfg
}
const labels = [
  [114.161, 22.32, '九龍', 'Kowloon', 7],
  [114.204, 22.263, '香港島', 'Hong Kong Island', 7],
  [113.951, 22.248, '大嶼山', 'Lantau Island', 7],
  [114.108, 22.43, '新界', 'New Territories', 7],
  [114.025, 22.445, '元朗', 'Yuen Long', 8],
  [113.975, 22.394, '屯門', 'Tuen Mun', 8],
  [114.272, 22.384, '西貢', 'Sai Kung', 8],
  [114.164, 22.45, '大埔', 'Tai Po', 8],
  [114.127, 22.504, '上水', 'Sheung Shui', 8],
  [114.19, 22.386, '沙田', 'Sha Tin', 8],
  [114.107, 22.374, '荃灣', 'Tsuen Wan', 8],
  [113.941, 22.289, '東涌', 'Tung Chung', 8],
  [114.029, 22.209, '長洲', 'Cheung Chau', 8],
  [114.12, 22.208, '南丫島', 'Lamma Island', 8.5],
  [114.227, 22.418, '馬鞍山', 'Ma On Shan', 9],
  [114.253, 22.311, '將軍澳', 'Tseung Kwan O', 9],
  [113.867, 22.256, '大澳', 'Tai O', 9],
  [114.108, 22.347, '青衣', 'Tsing Yi', 9],
  [114.001, 22.46, '天水圍', 'Tin Shui Wai', 9],
  [114.158, 22.282, '中環', 'Central', 9],
  [114.221, 22.312, '觀塘', 'Kwun Tong', 9.4],
  [114.176, 22.304, '尖沙咀', 'Tsim Sha Tsui', 10],
  [114.192, 22.28, '銅鑼灣', 'Causeway Bay', 10],
  [114.038, 22.366, '馬灣', 'Ma Wan', 10],
]
export function useAtlas(mode, instrumented = false) {
  const [data, set] = useState(null)
  const [bad, failed] = useState(false)
  useEffect(() => {
    if (!mode) return
    let stop = false
    failed(false)
    const common = (base ??= Promise.all([get('/api/projection'), get('/places.json')]))
    atlas ??= tiles()
    Promise.all([
      common,
      get('/api/network?mode=' + mode),
      get('/blind/instrument?mode=' + mode, true),
      atlas,
      ...(instrumented ? [get('/blind/field?mode=' + mode + '&v=1', true), get('/blind/excitation?mode=' + mode + '&v=6', true)] : []),
    ])
      .then(([[q, places], raw, buf, , field, pulse]) => {
        if (stop) return
        const rig = parseDevice(buf)
        if (field) rig.calib = calibration(mode, rig.n, field)
        if (pulse) rig.pulse = calibration(mode, rig.n, pulse)
        if (raw.mode !== mode || raw.links.length !== rig.n) throw Error('GEOMETRY')
        const mesh = prepare(raw, q)
        // Keep the loaded endpoints for the judge editor and post-reveal flow map.
        set({ mode, mesh, q, places, rig })
      })
      .catch((e) => {
        if (!stop) {
          console.error(e)
          failed(true)
        }
      })
    return () => {
      stop = true
    }
  }, [mode, instrumented])
  return [data?.mode === mode ? data : null, bad]
}
export const pinPt = (r) => [r[2] * 1e-7, r[3] * 1e-7]
export const stagePt = (mesh, id, point) => markerPoint(mesh, id, point)
export function siteName(data, id, en) {
  if (!data || !Number.isInteger(id) || id < 0) return ''
  const p = data.mesh.links[id]
  if (!p) return ''
  return nameOf(p.name, en) || nameOf(data.q.districts[p.region].name, en)
}
const font = 'Manrope,"Microsoft JhengHei UI",system-ui,sans-serif'
const dark = {
  grey: '#95adc0',
  blue: '#43bafa',
  yellow: '#f6c137',
  orange: '#ffa135',
  red: '#ff5b67',
  purple: '#bf95ff',
  hit: '#23d397',
}
const bright = {
  grey: '#748998',
  blue: '#087be7',
  yellow: '#eaaa13',
  orange: '#ed731d',
  red: '#ed4050',
  purple: '#8950ee',
  hit: '#039860',
}
function buttonName(en, zh, eng) {
  return en ? eng : zh
}
function labelText(c, x, y, word, color, size, border, heavy = 780) {
  c.textAlign = 'center'
  c.textBaseline = 'middle'
  c.font = heavy + ' ' + size + 'px ' + font
  if (border) {
    c.lineJoin = 'round'
    c.lineWidth = 3.5
    c.strokeStyle = border
    c.strokeText(word, x, y)
  }
  c.fillStyle = color
  c.fillText(word, x, y)
}
function dot(c, x, y, r, color, border = null, b = 2) {
  c.beginPath()
  c.arc(x, y, r, 0, Math.PI * 2)
  c.fillStyle = color
  c.fill()
  if (border) {
    c.lineWidth = b
    c.strokeStyle = border
    c.stroke()
  }
}
function maskFor(data, trail) {
  const n = data.rig.n
  const mask = new Uint8Array(n)

  for (const r of trail || []) {
    if (!r.valid || r.site >= 0) continue
    if (r.site === -4) {
      for (const i of r.observed || []) mask[i] = 1
    }
    if (r.site === -1 || r.site === -5) {
      if (r.observedStations) {
        for (const k of r.observedStations) {
          const i = data.rig.pairs[2 * k],
            j = data.rig.pairs[2 * k + 1]
          mask[i] = 1
          if (j >= 0) mask[j] = 1
        }
      } else mask.fill(1)
    }
  }
  // Only a measured anomaly may turn yellow. Reverse-scan controls may be healthy.
  for (const r of trail || []) if (r.valid && r.site >= 0) mask[r.site] = 1
  for (const e of trail?.at(-1)?.result.evidence || []) {
    if (e.pair) for (const i of e.pair) if (i >= 0) mask[i] = 2
    if (e.p > 0.001 && !e.positive) mask[e.i] = 2
  }
  return mask
}
// Only draw halos for observed posteriors. The dotted ring is a
// dispatch suggestion, never an inferred positive or a newly sensed link.
function responseLayer(c, tr, data, view, pins, inFrame, pal) {
  const { report:r, mask, phase, layer, trail, water, paused } = view
  const mesh = data?.mesh
  const pending = r?.pending?.site
  const running = r?.selection?.generation === 6 && layer === 'public' &&
    phase === 'running' && !!mesh && !water
  const markers = []
  if (running && mask) {
    c.save()
    for (const e of r.evidence || []) {
      if (!Number.isInteger(e.i) || e.pair || !mask[e.i] || e.i === pending ||
          e.p < 0.001 || (e.visits && e.positive && e.point)) continue
      const [x,y]=tr.point(stagePt(mesh,e.i))
      if (!inFrame([x,y],65)) continue
      const score = Math.min(1,Math.max(0,e.p))
      const radius = (19+37*Math.sqrt(score))*clamp(1+(tr.zoom-10)*.08,.75,1.5)
      const field = c.createRadialGradient(x,y,1,x,y,radius)
      const tint = score>.7 ? pal.orange : pal.yellow
      field.addColorStop(0,tint+'ca')
      field.addColorStop(.46,tint+'68')
      field.addColorStop(1,tint+'00')
      c.fillStyle=field
      c.fillRect(x-radius,y-radius,radius*2,radius*2)
    }
    for (const [i,score] of r.selection.queue || []) {
      if (i === pending || mask[i] || !mesh.links[i]) continue
      const [x,y]=tr.point(stagePt(mesh,i))
      if (!inFrame([x,y],30)) continue
      c.beginPath()
      c.setLineDash([3,4])
      c.arc(x,y,10+9*score,0,2*Math.PI)
      c.lineWidth=2.4
      c.strokeStyle=pal.yellow
      c.stroke()
    }
    c.restore()
    if (pending >= 0) markers.push(pending)
    if (pending < 0 && trail?.[0]?.valid && data.rig?.pairs) {
      const first=trail[0]
      const replies=first.observedStations
      const num=replies?.length ?? data.rig.pairs.length/2
      // During the first pass the actual responding set is unknown.
      // After it, sample only the observed survey, not untested guesses.
      for (let j=0;j<Math.min(num,18);j++){
        const k=Math.floor(j*num/Math.min(num,18))
        const i=data.rig.pairs[2*(replies ? replies[k] : k)]
        if (i>=0 && mask[i]) markers.push(i)
      }
    }
  }
  if (pins) {
    pins.dataset.single=pending>=0?'yes':'no'
    pins.dataset.paused=paused?'yes':'no'
    for(let j=0;j<pins.children.length;j++){
      const i=markers[j], el=pins.children[j]
      if (i==null) { el.hidden=true; continue }
      const xy=tr.point(stagePt(mesh,i))
      el.hidden=!inFrame(xy)
      el.style.transform='translate3d('+xy[0]+'px,'+xy[1]+'px,0)'
    }
  }
}
function render(root, c, data, opt) {
  const {
    night,
    en,
    sites = [],
    active,
    report,
    layer,
    focus,
    truth,
    phase,
    veil,
    selected,
    cells = [],
    mask,
    gaps,
    gapSelection,
    landing,
  } = opt
  const map = root.map
  const w = c.canvas.clientWidth,
    h = c.canvas.clientHeight
  const ratio = Math.min(2, window.devicePixelRatio || 1)
  if (!w || !h) return
  if (c.canvas.width !== Math.round(w * ratio) || c.canvas.height !== Math.round(h * ratio)) {
    c.canvas.width = Math.round(w * ratio)
    c.canvas.height = Math.round(h * ratio)
  }
  c.setTransform(ratio, 0, 0, ratio, 0, 0)
  c.clearRect(0, 0, w, h)
  const tr = viewFrame(map, w, h)
  const { s, zoom, center, camera, point: pos } = tr
  if (c.canvas.dataset.camera !== camera) c.canvas.dataset.camera = camera
  if (landing) return
  const inFrame = ([x, y], d = 30) => x >= -d && y >= -d && x < w + d && y < h + d
  const pal = night ? dark : bright
  const padding = night ? '#112234dd' : '#ffffffed'
  const mesh = data?.mesh
  const pins = []
  const elevated = []
  const current = report?.pending?.site
  if (mesh) {
    const flood = opt.water && opt.hydrology?.frame
    const links = visibleLinks(mesh, center, tr.span, zoom)
    const { minx, maxx, miny, maxy } = tr
    const known = mask && layer !== 'judge'
    root.stationFrame = gaps ? { frame: tr, pins: [] } : null
    c.lineJoin = 'round'
    c.lineCap = 'round'
    for (let group = 0; group < (known ? 3 : 1); group++) {
      c.beginPath()
      for (const p of links) {
        if (known && mask[p.i] !== group) continue
        const [a, b, d, e] = p.bounds
        if (a > maxx || d < minx || b > maxy || e < miny) continue
        outlines(c, p, tr)
      }
      c.strokeStyle = known
        ? [pal.grey, pal.blue, pal.yellow][group]
        : layer === 'judge'
          ? pal.blue
          : pal.grey
      c.lineWidth = clamp(0.94 * 2 ** ((zoom - 10) / 4), 0.8, 5)
      c.globalAlpha = flood
        ? zoom < 12
          ? 0.11
          : 0.34
        : zoom < 12
          ? layer === 'judge'
            ? 0.57
            : 0.42
          : 0.82
      c.stroke()
    }
    c.globalAlpha = 1
    if (gaps && zoom >= 12) {
      c.save()
      c.globalAlpha = flood ? 0.58 : 1
      const trace = (highlight) => {
        c.beginPath()
        for (const p of links) {
          if (gaps.index[p.i] < 0 || (highlight && p.i !== gapSelection?.link)) continue
          const [a, b, d, e] = p.bounds
          if (a > maxx || d < minx || b > maxy || e < miny) continue
          outlines(c, p, tr)
        }
        c.lineWidth = highlight ? 9 : clamp((zoom - 11) * 0.7, 2.5, 5.5)
        c.strokeStyle = night ? '#1c2c39ee' : '#fffffff2'
        c.setLineDash([])
        c.stroke()
        c.lineWidth = highlight ? 5 : clamp((zoom - 11) * 0.47, 1.35, 3.4)
        c.strokeStyle = night ? '#cedeeb' : '#33455b'
        c.setLineDash(highlight ? [9, 6] : [4, 5])
        c.stroke()
      }
      trace(false)
      if (gapSelection) {
        trace(true)
      }
      c.restore()
    }
    if (flood) {
      const mpp = (40075016.69 * Math.cos((center[1] * Math.PI) / 180)) / s
      paintDepth(c, flood.wet, data.q, center, mpp, w, h, pos, tr)
      if (zoom >= 13.5) {
        const spill = flood.series[2]
        for (const pipe of links) {
          if (spill[pipe.i] <= 0) continue
          const [x, y] = pos([pipe.x, pipe.y])
          if (inFrame([x, y], 5))
            dot(
              c,
              x,
              y,
              clamp(1.8 + Math.log1p(spill[pipe.i] * 1000) * 0.85, 2, 6),
              '#1355cecf',
              '#ffffffcb',
              1.2,
            )
        }
      }
    }
    responseLayer(c, tr, data, opt, root.sweep, inFrame, pal)
    const add = (id, point, color, text, top = false) => {
      const p = mesh.links[id]
      if (!p) return
      const xy = pos(stagePt(mesh, id, point))
      if (!inFrame(xy, 65)) return
      if (zoom >= 12) {
        c.beginPath()
        outlines(c, p, tr)
        c.strokeStyle = color
        c.lineWidth = 5
        c.stroke()
      }
      const row = { id, xy, color, text, top }
      if (top) elevated.push(row)
      else pins.push(row)
    }
    if (layer === 'judge') {
      for (const [x, y, r, rate] of cells) {
        const pt = [x / 1e7, y / 1e7]
        const [px, py] = rainBoundary(c, tr, pt, r, data.q)
        c.fillStyle = '#3aaaff20'
        c.strokeStyle = '#2696e49e'
        c.lineWidth = 1.4
        c.fill()
        c.stroke()
        labelText(c, px, py - 19, rate + ' mm/h', pal.blue, 11, padding)
      }
      sites.forEach((r, j) => add(r[0], pinPt(r), pal.red, String(j + 1), r[0] === active))
    } else if (
      opt.water &&
      opt.hydrology?.modeled &&
      opt.hydrology.marked &&
      veil !== 'truth' &&
      veil !== 'alternative'
    ) {
      for (const r of opt.hydrology.marked)
        if (r.point && r.visits && (r.positive || r.fixed))
          add(
            r.i,
            r.point,
            r.fixed ? pal.hit : pal.red,
            r.fixed ? '✓' : Math.round(r.mu) + '%',
            r.i === selected,
          )
      if (current >= 0) add(current, null, pal.purple, '◎', true)
    } else if (phase === 'revealed' && truth) {
      const list =
        (veil === 'alternative' ? truth.sourceScore || truth.originalScore : truth)?.rows || []
      list.forEach((r, j) => {
        if (veil === 'predicted') {
          if (r.point) add(r.i, r.point, pal.blue, String(j + 1))
          return
        }
        if (veil === 'truth') {
          if (r.expectedPoint) add(r.i, r.expectedPoint, pal.orange, String(j + 1))
          return
        }
        if (r.point && r.expectedPoint) {
          const a = pos(stagePt(mesh, r.i, r.point)),
            b = pos(stagePt(mesh, r.i, r.expectedPoint))
          if (Math.hypot(b[0] - a[0], b[1] - a[1]) > 13) {
            c.beginPath()
            c.moveTo(...a)
            c.lineTo(...b)
            c.lineWidth = 2
            c.strokeStyle = pal.hit
            c.stroke()
            dot(c, ...a, 6, pal.blue, 'white')
          }
        }
        add(
          r.i,
          r.expectedPoint || r.point,
          r.status === 'hit' ? pal.hit : r.status === 'miss' ? pal.red : pal.orange,
          list.length > 12 ? String(j + 1) : r.status === 'hit' ? '✓' : r.status === 'miss' ? '−' : '+',
          r.i === selected,
        )
      })
    } else {
      const seen = new Set()
      for (const r of report?.evidence || []) {
        if (r.pair) {
          for (const id of r.pair.slice(0, zoom >= 12 ? 2 : 1))
            add(id, null, r.signal > 10 ? pal.orange : pal.yellow, '?')
        } else if (r.i !== current && !seen.has(r.i)) {
          seen.add(r.i)
          if (r.visits && r.positive && r.point)
            add(r.i, r.point, pal.red, Math.round(r.mu) + '%', r.i === selected)
          else if (r.p > 0.001) add(r.i, null, r.p > 0.7 ? pal.orange : pal.yellow, '?')
          else if (!opt.water && r.visits && zoom > 11) add(r.i, null, pal.blue, '·')
        }
      }
      if (current >= 0) add(current, null, pal.purple, '◎', true)
    }
  }
  const occupied = [...pins, ...elevated].map(({ xy: [x, y] }) => [x - 13, y - 13, x + 13, y + 13])
  const drawn = new Set()
  const fallback = landing ? [] : labels
  const names = zoom >= 11 && data ? [...labels, ...data.places] : fallback
  for (const a of names) {
    const [lon, lat, zh, eng, z] = a
    if (z > zoom + 0.45 || (z === 7 && zoom >= 10.5)) continue
    if (!tr.contains(a)) continue
    const [x, y] = pos([lon, lat])
    if (!inFrame([x, y], -8)) continue
    const word = en ? eng || zh : zh
    if (!word || drawn.has(word)) continue
    const size = clamp((z === 7 ? 14 : z < 11 ? 12 : 11) + (w < 550 ? -1 : 0.5), 10, 16)
    const tw = (en ? 0.6 : 1) * size * word.length + 12
    const box = [x - tw / 2, y - size, x + tw / 2, y + size]
    if (occupied.some((r) => r[2] >= box[0] && r[0] <= box[2] && r[3] >= box[1] && r[1] <= box[3]))
      continue
    labelText(
      c,
      x,
      y,
      word,
      night ? (z === 7 ? '#edf9ff' : '#d7ecf7') : z === 7 ? '#183c56' : '#35536a',
      size,
      padding,
      z === 7 ? 830 : 700,
    )
    drawn.add(word)
    occupied.push(box)
    if (occupied.length > 180) break
  }
  root.hits = []
  for (const r of [...pins, ...elevated]) {
    const [x, y] = r.xy
    const dense = pins.length > 22 && !r.top
    const radius = dense ? 5 : r.text.length > 2 ? 17 : r.top ? 15 : 12
    if (r.top || !dense) dot(c, x, y, radius + (r.top ? 10 : 6), r.color + '37')
    c.shadowBlur = 6
    c.shadowOffsetY = 2
    c.shadowColor = '#0a223345'
    dot(c, x, y, radius, r.color, 'white', dense ? 1.5 : 2.4)
    c.shadowColor = 'transparent'
    if (!dense) labelText(c, x, y + 0.5, r.text, 'white', r.text.length > 2 ? 10 : 12, null, 840)
    root.hits.push(r)
  }
  if (gaps && root.stationFrame) {
    root.stationFrame.pins = root.hits.slice()
    if (gapSelection) {
      const pt = stagePt(mesh, gapSelection.link)
      root.stationFrame.target = { ...gapSelection.row, pt, uv: unit(pt), xy: pos(pt) }
    }
    root.placeStations?.()
  }
  if (opt.water && opt.probe && opt.hydrology?.frame) {
    const [x, y] = pos(opt.probe)
    const depth = atDepth(opt.probe, opt.hydrology.frame, data.q)
    if (inFrame([x, y])) {
      dot(c, x, y, 7, '#0075ed', '#fff', 2.4)
      const value = depth.toLocaleString('en-US', { maximumFractionDigits: 1 }) + ' cm'
      labelText(c, x, y - 24, value, night ? '#fff' : '#05385a', 14, padding)
    }
  }
  if (focus?.point) {
    const p = pos(focus.point)
    if (inFrame(p)) dot(c, ...p, 8, '#1b89ff77', 'white', 2)
  }
}
export function Atlas(props) {
  const { night, en, data, pick, setViewport, center, landing, trail, zoomKey, autoFit } = props
  const mapEl = useRef(),
    c = useRef(),
    overlay = useRef(),
    sweep = useRef(),
    o = useRef(),
    root = useRef({}),
    [loaded, setLoaded] = useState(false)
  const [depth, setDepth] = useState(depthPreference)
  const survey = trail?.[0]
  const unresponsive = useMemo(
    () => stationGaps(data, survey, props.stationReplies),
    [
      data,
      survey?.head,
      survey?.site,
      survey?.valid,
      survey?.observedStations?.length,
      props.stationReplies,
    ],
  )
  const [hidden, setHidden] = useState(false)
  const [selection, select] = useState(null)
  const visible = !hidden
  const gaps = visible ? unresponsive : null
  const gapSelection = gaps && gaps.list[selection?.row.order] === selection?.row ? selection : null
  useEffect(() => {
    select(null)
    setHidden(false)
  }, [unresponsive])
  useEffect(() => select(null), [center, props.phase, !!props.water])
  const mask = useMemo(() => {
    if (!data) return null
    if (props.layer === 'display') {
      const judgeMask = new Uint8Array(data.rig.n).fill(1)
      if (unresponsive) for (const row of unresponsive.list) for (const i of row.links) judgeMask[i] = 0
      return judgeMask
    }
    return maskFor(data, trail)
  }, [data, trail?.length, trail?.at(-1)?.head, unresponsive, props.layer])
  const [waterView, setWaterView] = useState(null)
  const [probe, readPoint] = useState(null)
  const hydrology = props.water ? waterView : null
  const findWater = (point, zoom = 16.7) => {
    const ref = root.current
    if (!ref.map) return
    ref.overview = false
    const offset = ref.off()
    ref.map.easeTo({
      center: point,
      zoom,
      pitch: pitchFor(zoom, depth),
      offset,
      duration: 440,
      retainPadding: false,
    })
  }
  useEffect(() => {
    if (!props.water) {
      setWaterView(null)
      readPoint(null)
    }
  }, [!!props.water])
  o.current = {
    ...props,
    depth,
    mask,
    gaps,
    gapSelection,
    select,
    hydrology,
    probe,
    readPoint,
    report: hydrology?.phase === 'review' ? hydrology.report : props.report,
  }
  useEffect(() => {
    const state = root.current
    let dead = false
    const map = (state.map = new MapGL({
      container: mapEl.current,
      style: sceneStyle(basemap(night), night, depth),
      center: [114.151, 22.347],
      zoom: landing ? 10.2 : 9.3,
      pitch: pitchFor(9.3, depth),
      ...(landing && depth ? harborView(mapEl.current.clientWidth, mapEl.current.clientHeight) : {}),
      maxPitch: 68,
      minZoom: 7.35,
      maxZoom: 19,
      interactive: !landing,
      attributionControl: false,
      dragRotate: !landing,
      touchPitch: !landing,
      pitchWithRotate: true,
      maxTileCacheSize: 112,
      renderWorldCopies: false,
      canvasContextAttributes: { preserveDrawingBuffer: true, antialias: true },
      fadeDuration: 120,
      maxBounds: [
        [111.75, 20.85],
        [116.55, 23.88],
      ],
    }))
    setInteractions(map, depth && !landing)
    let handle = 0
    const draw = () => {
      if (dead || handle) return
      handle = requestAnimationFrame(() => {
        handle = 0
        if (!dead && c.current) render(state, c.current.getContext('2d'), o.current.data, o.current)
      })
    }
    const wrapper = mapEl.current.closest('main')
    const dock = wrapper.querySelector('.dock')
    const measure = () => {
      if (!dock || landing || !mapEl.current) return { top: 65, bottom: 35, left: 18, right: 18 }
      const w = mapEl.current.clientWidth,
        h = mapEl.current.clientHeight
      const d = dock.getBoundingClientRect(),
        mobile = d.width > w * 0.62
      wrapper.style.setProperty('--pad', Math.ceil(h - d.top) + 'px')
      const small = w < 600
      const top = Math.min(
        h * 0.245,
        small ? (wrapper.querySelector('.finder,.map-name') ? 116 : 72) : w < 1190 ? 115 : 70,
      )
      const bottom = mobile
        ? Math.min(h - d.top + (wrapper.querySelector('.legend') ? 53 : 15), h - top - 74)
        : Math.min(66, h * 0.14)
      return {
        top,
        bottom,
        left:
          o.current.water && !mobile
            ? Math.min(w * 0.3, (wrapper.querySelector('.water-card')?.offsetWidth || 0) + 28)
            : small
              ? 13
              : 34,
        right: mobile ? 18 : Math.min(w - d.left + 16, w * 0.48),
      }
    }
    state.off = () => {
      const p = measure()
      return [(p.left - p.right) * 0.5, (p.top - p.bottom) * 0.5]
    }
    const fit = (ms = 480) => {
      if (dead || !mapEl.current) return
      if (landing) {
        const w = mapEl.current.clientWidth,
          h = mapEl.current.clientHeight
        if (o.current.depth) {
          map.jumpTo(harborView(w, h))
          return
        }
        map.jumpTo({
          center: [114.153, 22.349],
          zoom: Math.max(8.5, Math.log2((Math.max(w / 0.91, h / 0.58) * 360) / 512)),
        })
        return
      }
      if (!o.current.data) return
      const p = measure()
      const bounds = fitBox(o.current.data.q)
      const camera = map.cameraForBounds(bounds, { padding: p, maxZoom: 11 })
      if (!camera) return
      // An explicit pixel offset avoids persisted camera padding when the
      // bottom sheet changes height between the seal and the reveal.
      const center = map.cameraForBounds(bounds, { padding: 0, maxZoom: 11 }).center
      map.easeTo({
        center,
        zoom: camera.zoom - (o.current.depth ? 0.1 : 0),
        pitch: pitchFor(camera.zoom, o.current.depth),
        bearing: 0,
        offset: [(p.left - p.right) / 2, (p.top - p.bottom) / 2],
        duration: ms,
        retainPadding: false,
      })
      state.overview = true
    }
    map.on('movestart', (e) => {
      if (e.originalEvent) state.overview = false
    })
    state.sweep=sweep.current
    state.draw = draw
    state.fit = fit
    map.on('load', () => {
      if (!dead) {
        setLoaded(true)
        fit(0)
        draw()
      }
    })
    map.on('move', draw)
    map.on('moveend', draw)
    map.on('idle', () => {
      if (!dead && mapEl.current) mapEl.current.dataset.ready = 'true'
      draw()
    })
    state.pitch = (z) => pitchFor(z, o.current.depth)
    map.on('render', () => {
      if (!state.rendered) {
        state.rendered = true
        draw()
      }
    })
    map.on('click', (e) => {
      const view = o.current
      if (!view.data) return
      const hit = state.hits
        ?.slice()
        .reverse()
        .find((r) => Math.hypot(r.xy[0] - e.point.x, r.xy[1] - e.point.y) < 19)
      if (hit && view.pickHit) {
        view.pickHit(hit.id)
        return
      }
      const ll = e.lngLat.toArray()
      if (view.water) {
        view.readPoint(ll)
        return
      }
      if (view.gaps && map.getZoom() >= 13.5 && !view.pick) {
        const reach = Math.min(
          12,
          (8 * 40075016.69 * Math.cos((ll[1] * Math.PI) / 180)) / (512 * 2 ** map.getZoom()),
        )
        const near = locate(ll, view.data.mesh, [], -1, (p) => view.gaps.index[p.i] >= 0, reach)
        if (near) {
          const row = view.gaps.list[view.gaps.index[near.i]]
          view.select({ row, link: near.i })
          return
        }
      }
      view.select(null)
      view.pick?.(ll)
    })
    const ro = new ResizeObserver(() => {
      if (dead || !mapEl.current) return
      map.resize()
      if (landing || (state.overview && !o.current.water)) fit(0)
      draw()
    })
    ro.observe(mapEl.current)
    const ds = new ResizeObserver(() => {
      if (!dead) {
        measure()
        if (state.overview && !o.current.water && !landing && map.loaded()) fit(0)
      }
    })
    if (dock) ds.observe(dock)
    return () => {
      dead = true
      cancelAnimationFrame(handle)
      ro.disconnect()
      ds.disconnect()
      map.remove()
    }
  }, [])
  const prev = useRef(night)
  useEffect(() => {
    if (prev.current !== night) {
      root.current.map?.setStyle(sceneStyle(basemap(night), night, depth), { diff: false })
      prev.current = night
    }
  }, [night])
  useEffect(() => {
    root.current.draw?.()
  })
  useEffect(() => {
    if (loaded && data) root.current.fit?.(0)
  }, [data, loaded])
  useEffect(() => {
    if (center && loaded) {
      root.current.overview = false
      root.current.map.easeTo({
        center: center.point,
        zoom: center.zoom || 15.3,
        pitch: pitchFor(center.zoom || 15.3, depth),
        offset: root.current.off(),
        duration: 480,
        retainPadding: false,
      })
    }
  }, [center, loaded])
  useEffect(() => {
    if (loaded && data && (autoFit || ['sealed', 'received'].includes(props.phase))) {
      const h = requestAnimationFrame(() => root.current.fit?.(300))
      return () => cancelAnimationFrame(h)
    }
  }, [autoFit, loaded, props.phase, !!data])
  function reveal() {
    const layer = overlay.current,
      canvas = c.current
    if (
      !layer ||
      !data ||
      !props.truth ||
      props.phase !== 'revealed' ||
      props.noMotion ||
      matchMedia('(prefers-reduced-motion: reduce)').matches
    )
      return
    const map = root.current.map
    const rect = canvas.closest('.field').getBoundingClientRect()
    const full = canvas.getBoundingClientRect()
    layer.style.right = Math.max(0, full.width - rect.width) + 'px'
    layer.style.bottom = Math.max(0, full.height - rect.height) + 'px'
    layer.style.setProperty('--shift', '0px')
    layer.style.setProperty('--rise', '0px')
    const bits = layer.querySelectorAll('canvas')
    for (const [j, b] of [...bits].entries()) {
      const d = window.devicePixelRatio > 1 ? 1.5 : 1
      b.width = Math.round(d * rect.width)
      b.height = Math.round(d * rect.height)
      const ctx = b.getContext('2d')
      const back = map.getCanvas()
      ctx.drawImage(
        back,
        0,
        0,
        (back.width * rect.width) / full.width,
        (back.height * rect.height) / full.height,
        0,
        0,
        b.width,
        b.height,
      )
      const list = props.truth.rows
      for (const [i, r] of list.entries()) {
        const p = j ? r.expectedPoint : r.point
        if (!p) continue
        const a = map.project(stagePt(data.mesh, r.i, p))
        dot(ctx, a.x * d, a.y * d, 14 * d, j ? bright.orange : bright.blue, 'white', 2 * d)
        labelText(ctx, a.x * d, a.y * d, String(i + 1), 'white', 12 * d)
      }
    }
    layer.classList.remove('play')
    void layer.offsetWidth
    layer.classList.add('play')
  }
  useEffect(() => {
    if (props.phase !== 'revealed' || !props.truth || !loaded || !data) return
    if (!props.water) root.current.fit?.(0)
    if (props.water) return
    let timer = setTimeout(reveal, 220)
    return () => clearTimeout(timer)
  }, [props.phase, !!props.truth, loaded, !!data])
  const L = (a, b) => buttonName(en, a, b)
  return (
    <div className={'blind-map ' + (pick ? 'pickable ' : '') + (landing ? 'landing-map' : '')}>
      <div ref={mapEl} className="map-body" />
      <canvas
        ref={c}
        className="points"
        data-minute={hydrology?.frame?.t}
        data-cells={hydrology?.frame?.wet.length / 2 || 0}
      />
      {!landing && <div ref={sweep} className="six-sweep" aria-hidden="true">
        {Array.from({length:18},(_,j)=><i key={j} style={{'--wave':(j%8)*.17+'s'}} />)}
      </div>}
      {loaded &&
        data &&
        props.water &&
        createPortal(
          <InlineFlood
            key={props.water.room}
            atlas={data}
            {...props.water}
            inline={{
              focus: findWater,
              show: setWaterView,
              probe,
              readPoint,
              evidence: props.water.evidence,
            }}
          />,
          mapEl.current.closest('main'),
        )}
      <div className={'map-credit' + (landing ? ' source-home' : '')}>
        © {L('香港特區政府 · 地政總署', 'HKSAR Government · LandsD')}
        {!landing && L('及渠務署', ' & DSD')} · CSDI
      </div>
      {!landing && (
        <>
          {loaded && unresponsive && (
            <StationLayer
              {...{ en, root, data, visible, select }}
              selection={gapSelection}
              gaps={unresponsive}
              toggle={() => {
                select(null)
                setHidden(!hidden)
              }}
              water={!!props.water}
            />
          )}
          <div className="map-tools">
            <DepthButton
              depth={depth}
              en={en}
              ready={loaded}
              onToggle={() => {
                root.current.overview = false
                changeDepth(root.current.map, !depth, root.current.off())
                setDepth(!depth)
              }}
            />
            <button
              aria-label={L('放大', 'Zoom in')}
              onClick={() => {
                root.current.overview = false
                root.current.map.zoomIn({ pitch: pitchFor(root.current.map.getZoom() + 1, depth) })
              }}
            >
              <Plus size={18} />
            </button>
            <button
              aria-label={L('縮小', 'Zoom out')}
              onClick={() => {
                root.current.overview = false
                root.current.map.zoomOut({ pitch: pitchFor(root.current.map.getZoom() - 1, depth) })
              }}
            >
              <Minus size={18} />
            </button>
            <button
              aria-label={L('全港', 'All Hong Kong')}
              onClick={() => {
                select(null)
                root.current.fit()
              }}
            >
              <LocateFixed size={18} />
            </button>
          </div>
          {loaded &&
            data &&
            props.layer !== 'judge' &&
            props.veil !== 'truth' &&
            props.veil !== 'alternative' && (
              <FaultLens
                mesh={data.mesh}
                main={root}
                records={
                  hydrology?.modeled ? hydrology.marked : props.confirmed || props.report?.evidence
                }
                frame={hydrology?.frame}
                selected={props.selected}
                anchor={center}
                center={(r) => props.pickHit?.(r.i)}
                phase={props.phase + (props.water ? '-water' : '')}
                night={night}
                en={en}
              />
            )}
          <div ref={overlay} className="merge-show" aria-hidden="true">
            <div>
              <canvas />
              <strong>{L('AI 預測', 'AI prediction')}</strong>
            </div>
            <div>
              <canvas />
              <strong>{L('評委答案', 'Sealed answer')}</strong>
            </div>
          </div>
          {!data && (
            <div className="map-loading">
              <span className="spin" /> {L('載入全港離線圖層', 'Loading the offline map')}
            </div>
          )}
        </>
      )}
    </div>
  )
}
export function Finder({ data, onPoint, en }) {
  const [text, query] = useState('')
  const [open, setOpen] = useState(false)
  const list = useMemo(() => {
    if (!data) return []
    const s = text.trim().toUpperCase()
    const res = []
    if (s) {
      const id = data.mesh.byID.get(s)
      if (id !== undefined)
        res.push({ name: s, line: siteName(data, id, en), point: stagePt(data.mesh, id), id })
    }
    for (const a of s ? [...labels, ...data.places] : labels.slice(4, 10)) {
      const name = en ? a[3] || a[2] : a[2],
        line = en ? a[2] : a[3]
      if (s && !(a[2] + ' ' + a[3]).toUpperCase().includes(s)) continue
      if (inside([a[0], a[1]], data.q) && !res.some((x) => x.name === name))
        res.push({ name, line, point: a.slice(0, 2) })
      if (res.length === 6) break
    }
    return res
  }, [text, data, en])
  return (
    <div className={'finder ' + (open ? 'open' : '')}>
      <div>
        <Search size={17} />
        <input
          value={text}
          disabled={!data}
          aria-label={en ? 'Search' : '搜尋'}
          onFocus={() => setOpen(true)}
          onChange={(e) => {
            query(e.target.value)
            setOpen(true)
          }}
          placeholder={en ? 'Place or pipe ID' : '地點或管段編號'}
        />
        {open && (
          <button
            onClick={() => {
              query('')
              setOpen(false)
            }}
          >
            <X size={16} />
          </button>
        )}
      </div>
      {open && (
        <ul>
          {list.map((r, j) => (
            <li key={j}>
              <button
                onClick={() => {
                  onPoint(r)
                  query('')
                  setOpen(false)
                }}
              >
                <b>{r.name}</b>
                <small>{r.line}</small>
                <ArrowUpRight size={16} />
              </button>
            </li>
          ))}
          {!list.length && (
            <li>
              <small>{en ? 'No match' : '找不到相符地點'}</small>
            </li>
          )}
        </ul>
      )}
    </div>
  )
}
