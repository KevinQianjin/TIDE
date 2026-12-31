// Offline MapLibre style. No raster API, place-name service or remote fonts.
export const dataLayers = [
  'drain',
  'culvert',
  'channel',
  'multi',
  'shaft',
  'mouth',
  'box',
  'tap',
  'chamber',
  'pit',
  'terminal',
  'outlet',
]
export const colorFor = (night) =>
  night
    ? {
        bg: '#101e2b',
        cover: '#122a32',
        park: '#153e39',
        water: '#103d59',
        bank: '#22516b',
        shore: '#285f7d',
        building: '#293e50',
        wall: '#354e61',
        shade: '#0c1825',
        plaza: '#213143',
        street: '#43566a',
        road: '#51677b',
        rim: '#1a3146',
        small: '#33495c',
        express: '#71664d',
        rail: '#697689',
        boundary: '#a9b2c5',
        tube: '#558bb1',
        well: '#5e89a7',
        contour: '#647d75',
      }
    : {
        bg: '#edf0ec',
        cover: '#deebd8',
        park: '#c5e3d1',
        water: '#a2d6ee',
        bank: '#86c6e8',
        shore: '#5badd3',
        building: '#dce3e8',
        wall: '#c4ced7',
        shade: '#9caeb9',
        plaza: '#ebeae7',
        street: '#fdfdfc',
        road: '#ffffff',
        rim: '#c8cfd1',
        small: '#f6f7f5',
        express: '#ffebbf',
        rail: '#bbb8b9',
        boundary: '#7788ab',
        tube: '#76abca',
        well: '#7cabc8',
        contour: '#b6c7c0',
      }
const zoom = (...args) => ['interpolate', ['linear'], ['zoom'], ...args]
export function style(night) {
  const c = colorFor(night),
    layers = [{ id: 'canvas', type: 'background', paint: { 'background-color': c.bg } }]
  function layer(id, sourceLayer, type, paint, minzoom = 9, filter) {
    const item = { id, source: 'hk', 'source-layer': sourceLayer, type, paint, minzoom }
    if (filter) item.filter = filter
    if (type === 'line') item.layout = { 'line-join': 'round', 'line-cap': 'round' }
    layers.push(item)
  }
  const line = (id, src, color, width, opacity = 1, min = 9, extra = {}, filter) =>
    layer(
      id,
      src,
      'line',
      { 'line-color': color, 'line-width': width, 'line-opacity': opacity, ...extra },
      min,
      filter,
    )
  const fill = (id, src, color, opacity = 1, min = 9, extra = {}) =>
    layer(id, src, 'fill', { 'fill-color': color, 'fill-opacity': opacity, ...extra }, min)
  layers.push({
    id: 'harbour-sea',
    type: 'fill',
    source: 'linework',
    filter: ['==', ['get', 'kind'], 'sea'],
    paint: { 'fill-color': c.water, 'fill-antialias': false },
  })
  fill('fields', 'fields', c.cover, 0.84)
  line('contours', 'contour', c.contour, 0.85, 0.34)
  fill('gardens', 'garden', c.park, 0.82, 14)
  fill('pools', 'pool', c.water, 1, 14)
  fill('parks', 'green', c.park, 0.91)
  line('river', 'rill', c.shore, zoom(12, 1, 17, 2.7, 19, 4.5), 0.75)
  fill('water', 'water', c.water, 1, 9, { 'fill-outline-color': c.bank })
  line('coast', 'water', c.shore, 1, 0.31)
  fill('paved', 'paved', c.street, 1, 14)
  line('kerb', 'paved', c.rim, zoom(15, 0.48, 19, 1.45), 0.82, 14)
  fill('paths', 'walk', c.small, 0.84, 15)
  line('walks', 'walk', c.rim, 0.7, 0.4, 16)
  const fast = ['in', ['get', 'k'], ['literal', ['Highway', 'Main Road']]]
  const normal = ['!', fast]
  line(
    'roads-rim',
    'road',
    c.rim,
    zoom(11, 0.7, 14, 2.4, 16, 8.5, 18, 19, 20, 42),
    zoom(12, 0.5, 15, 0.7, 17, 0.28),
    10,
    {},
    normal,
  )
  line('roads', 'road', c.street, zoom(11, 0.65, 14, 1.8, 16, 7, 18, 17, 20, 39), 1, 10, {}, normal)
  line('artery-rim', 'road', c.rim, zoom(10, 1.6, 14, 4.2, 16, 10, 18, 23, 20, 63), 0.78, 9, {}, fast)
  line(
    'artery',
    'road',
    ['match', ['get', 'k'], 'Highway', c.express, c.road],
    zoom(10, 1.25, 14, 3.2, 16, 8.5, 18, 21, 20, 60),
    1,
    9,
    {},
    fast,
  )
  line('pedestrian', 'path', c.rim, zoom(15, 0.5, 18, 1.15, 20, 2), 0.65, 15)
  line('road-margin', 'margin', c.rim, zoom(15, 0.38, 18, 0.9, 20, 1.45), 0.87, 15)
  line('ledges', 'ledge', c.wall, zoom(16, 0.38, 18, 0.55, 20, 0.92), 0.67, 16)
  line('rails', 'rail', c.rail, zoom(11, 0.8, 15, 2.5, 18, 6, 19, 9), 0.86)
  line('sleepers', 'rail', c.street, zoom(12, 0.4, 15, 1.35, 18, 4.2, 19, 6), 0.92, 13, {
    'line-dasharray': [2.1, 2.1],
  })
  fill('shadow', 'block', c.shade, 0.34, 14, { 'fill-translate': [1, 1.65] })
  fill('blocks', 'block', c.building, zoom(13, 0.54, 16, 1), 13, { 'fill-outline-color': c.wall })
  line('edges', 'block', c.wall, zoom(14, 0.1, 17, 0.68, 19, 1.1), 0.75, 14)
  layers
    .filter((k) => k['source-layer'] === 'water')
    .forEach((k) => (k.filter = ['!', ['in', ['get', 'k'], ['literal', ['LAF', 'DAM', 'FEB', 'SEF']]]]))
  layers.push({
    id: 'mask',
    type: 'fill',
    source: 'linework',
    filter: ['==', ['get', 'kind'], 'veil'],
    paint: {
      'fill-color': night ? '#111f2e' : '#e5eaf0',
      'fill-opacity': zoom(10, 1, 12, 1, 15, 0.87, 17, 0.7),
    },
  })
  layers.push({
    id: 'district-lines',
    type: 'line',
    source: 'linework',
    filter: ['==',['get','kind'],'internal'],
    paint: {'line-color': night?'#7facca':'#6d839f','line-width':zoom(8,.55,12,1,17,1.35),'line-opacity':zoom(8,.45,12,.42,15,.27,17,.12),'line-dasharray':[3,5]},
  })
  layers.push({
    id: 'border',
    type: 'line',
    source: 'linework',
    filter: ['==', ['get', 'kind'], 'border'],
    paint: { 'line-color': c.boundary, 'line-width': 1.6, 'line-dasharray': [4, 4] },
  })
  for (const k of ['drain', 'culvert', 'channel', 'multi']) {
    line(
      k,
      k,
      c.tube,
      k === 'culvert' ? zoom(12, 1.2, 16, 3, 19, 6) : zoom(12, 0.5, 15, 1.2, 18, 2, 20, 3.6),
      k === 'channel' ? 0.34 : 0.56,
      12,
      k === 'channel' ? { 'line-dasharray': [2, 3] } : {},
    )
  }
  fill('box', 'box', c.tube, 0.23, 14)
  for (const k of ['shaft', 'tap', 'pit', 'mouth', 'chamber', 'terminal', 'outlet']) {
    layer(
      k,
      k,
      'circle',
      {
        'circle-color': k === 'mouth' ? c.shore : c.well,
        'circle-radius': k === 'mouth' ? 4 : zoom(14, 1, 17, 2.3, 20, 4),
        'circle-opacity': 0.69,
        'circle-stroke-color': c.street,
        'circle-stroke-width': 0.95,
        'circle-stroke-opacity': 0.85,
      },
      k === 'mouth' ? 12 : 15,
    )
  }
  return {
    version: 8,
    sources: {
      linework: { type: 'geojson', data: location.origin + '/district.geojson', tolerance: 0.3 },
      hk: {
        type: 'vector',
        tiles: [location.origin + '/tiles/{z}/{x}/{y}.pbf'],
        minzoom: 8,
        maxzoom: 16,
        bounds: [113.80,22.12,114.53,22.59],
      },
    },
    layers,
  }
}
