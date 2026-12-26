import { addProtocol } from '/vendor/maplibre-gl.mjs'

import { bindTextures, useMaterials } from './cityMaterials'

// One fixed public download. All camera-dependent tile requests, including
// elevation samples under a private pin, terminate inside this browser.
let scene
const bounds = [113.8, 22.12, 114.53, 22.59]
const key = 'tide-hk-depth-v1'
const terrain = { source: 'hk-dem', exaggeration: 1 }
const layers = [
  'hk-footprint',
  'hk-skyline',
  'hk-curtain',
  'hk-terrace',
  'hk-bay',
  'hk-harbor',
  'hk-shade',
]
const nextZoom = (...pairs) => ['interpolate', ['linear'], ['zoom'], ...pairs]
const source = '/blind/scene?v=2'
async function loadScene() {
  const res = await fetch(source, { credentials: 'omit', redirect: 'error' })
  if (!res.ok) throw new Error('Scene not available')
  const bytes = await res.arrayBuffer()
  if (new TextDecoder().decode(new Uint8Array(bytes, 0, 8)) !== 'TIDE3D02')
    throw new Error('Invalid scene version')
  const table = new Map(),
    v = new DataView(bytes)
  let offset = 8
  while (offset < bytes.byteLength) {
    const layer = v.getUint8(offset),
      z = v.getUint8(offset + 1),
      x = v.getUint16(offset + 2, true),
      y = v.getUint16(offset + 4, true),
      n = v.getUint32(offset + 6, true)
    offset += 10
    const id = [layer, z, x, y].join('/')
    if (layer > 3 || !n || offset + n > bytes.byteLength || table.has(id))
      throw new Error('Invalid scene tile')
    table.set(id, new Uint8Array(bytes, offset, n))
    offset += n
  }
  if (!table.has('0/0/0/0') || !table.has('3/0/0/0') || table.size !== 1354)
    throw new Error('Incomplete scene')
  return table
}
export function sceneAtlas() {
  return (scene ??= loadScene().catch((e) => {
    scene = null
    throw e
  }))
}
addProtocol('tidescene', async ({ url }, controller) => {
  const table = await sceneAtlas()
  controller.signal.throwIfAborted?.()
  const k = url.replace('tidescene://hk/', '')
  const part = table.get(k)
  if (k.startsWith('1/')) return { data: (part || table.get('0/0/0/0')).slice().buffer }
  if (k.startsWith('3/')) return { data: (part || table.get('3/0/0/0')).slice().buffer }
  if (!part) return { data: new ArrayBuffer(0) }
  const stream = new Blob([part]).stream().pipeThrough(new DecompressionStream('gzip'))
  const data = await new Response(stream).arrayBuffer()
  controller.signal.throwIfAborted?.()
  return { data }
})

export function depthPreference() {
  try {
    return localStorage.getItem(key) !== 'flat'
  } catch {
    return true
  }
}
export function setDepthPreference(v) {
  try {
    localStorage.setItem(key, v ? 'relief' : 'flat')
  } catch {}
}
export function pitchFor(z, depth = true) {
  return depth ? Math.max(30, Math.min(54, 30 + (z - 10) * 4.8)) : 0
}
export function sceneStyle(style, night, depth) {
  style.sources['hk-city'] = {
    type: 'vector',
    tiles: ['tidescene://hk/2/{z}/{x}/{y}'],
    minzoom: 9,
    maxzoom: 14,
    bounds,
  }
  style.sources['hk-dem'] = {
    type: 'raster-dem',
    tiles: ['tidescene://hk/1/{z}/{x}/{y}'],
    tileSize: 256,
    minzoom: 7,
    maxzoom: 14,
    encoding: 'mapbox',
    bounds,
  }
  style.sources['hk-light'] = {
    type: 'raster',
    tiles: ['tidescene://hk/3/{z}/{x}/{y}'],
    tileSize: 1024,
    minzoom: 14,
    maxzoom: 14,
    bounds,
  }
  if (depth) style.terrain = { ...terrain }
  style.light = {
    anchor: 'map',
    position: [1.25, 53, 47],
    color: night ? '#b3deff' : '#f3faff',
    intensity: night ? 0.4 : 0.33,
  }
  style.sky = {
    'sky-color': night ? '#071322' : '#95c3ed',
    'horizon-color': night ? '#233d55' : '#e6f1f8',
    'fog-color': night ? '#1a344f' : '#dfeef7',
    'fog-ground-blend': 0.18,
    'horizon-fog-blend': 0.5,
    'sky-horizon-blend': 0.77,
    'atmosphere-blend': 0,
  }
  const visibility = depth ? 'visible' : 'none'
  const city = { source: 'hk-city', 'source-layer': 'city' }
  const h = ['+', ['number', ['get', 'h'], 0], ['coalesce', ['get', 'p'], 0]]
  style.layers.push(
    {
      id: 'hk-footprint',
      ...city,
      type: 'fill',
      minzoom: 14,
      layout: { visibility },
      filter: ['==', ['get', 'h'], 0],
      paint: {
        'fill-color': night ? '#3f5566' : '#c4cfd6',
        'fill-outline-color': night ? '#526072' : '#a3b1ba',
        'fill-opacity': 0.78,
      },
    },
    {
      id: 'hk-shade',
      type: 'raster',
      source: 'hk-light',
      layout: { visibility },
      minzoom: 14.5,
      paint: {
        'raster-fade-duration': 140,
        'raster-opacity': nextZoom(14.5, 0, 15.35, night ? 0.32 : 0.63, 18, night ? 0.25 : 0.47),
      },
    },
    {
      id: 'hk-skyline',
      ...city,
      type: 'fill-extrusion',
      minzoom: 9,
      layout: { visibility },
      filter: ['>', ['get', 'h'], 0],
      paint: {
        'fill-extrusion-base': 0,
        'fill-extrusion-height': ['*', 0.1, h],
        'fill-extrusion-opacity': nextZoom(9, 0.38, 11, 0.85, 13, 0.97, 15, 1),
        'fill-extrusion-color': [
          'interpolate',
          ['linear'],
          h,
          0,
          night ? '#384f64' : '#c8d2d9',
          200,
          night ? '#48657f' : '#e2e8ed',
          540,
          night ? '#43739d' : '#c3d7e4',
          1300,
          night ? '#447996' : '#b7cfdf',
          3300,
          night ? '#6c9ab2' : '#97becf',
        ],
        'fill-extrusion-roof-color': [
          'case',
          ['==', ['get', 'k'], 2],
          night ? '#577588' : '#d0deda',
          night ? '#8199af' : '#f6fafc',
        ],
        'fill-extrusion-vertical-gradient': true,
        'fill-extrusion-ambient-occlusion-wall-intensity': 0.34,
        'fill-extrusion-ambient-occlusion-wall-radius': 7,
        'fill-extrusion-ambient-occlusion-ground-intensity': 0.45,
        'fill-extrusion-ambient-occlusion-ground-radius': 7,
      },
    },
  )
  return useMaterials(style, night)
}

export function changeDepth(map, depth, offset = [0, 0]) {
  if (!map.getLayer('hk-skyline')) return
  map.stop()
  // The visual centre excludes the editor, the dock and the mobile sheet.
  // Preserve the ground point under it when changing the projection.
  const canvas = map.getCanvas()
  const center = map.unproject([canvas.clientWidth / 2 + offset[0], canvas.clientHeight / 2 + offset[1]])
  for (const id of layers)
    if (map.getLayer(id)) map.setLayoutProperty(id, 'visibility', depth ? 'visible' : 'none')
  map.setTerrain(depth ? { ...terrain } : null)
  const enabled = depth ? 'enable' : 'disable'
  map.dragRotate[enabled]()
  map.touchPitch[enabled]()
  if (depth) map.keyboard.enableRotation?.()
  else map.keyboard.disableRotation?.()
  if (depth) map.touchZoomRotate.enableRotation()
  else map.touchZoomRotate.disableRotation()
  map.easeTo({
    center,
    offset,
    retainPadding: false,
    pitch: pitchFor(map.getZoom(), depth),
    bearing: depth ? map.getBearing() : 0,
    duration: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 580,
  })
  setDepthPreference(depth)
}

export function setInteractions(map, active) {
  bindTextures(map)
  if (!active) {
    map.touchZoomRotate.disableRotation()
    map.keyboard.disableRotation?.()
    map.dragRotate.disable()
    map.touchPitch.disable()
  }
}

export function harborView(w, h) {
  // From Kowloon looking southwest over Victoria Harbour towards Hong Kong Island.
  const small = w < 620
  return {
    center: small ? [114.1636, 22.2835] : [114.1713, 22.2857],
    pitch: small ? 59 : 64,
    bearing: small ? -135 : -94,
    zoom: Math.max(13.6, Math.min(16.1, 15.4 + Math.log2(Math.max(510, w) / 1440))),
  }
}
