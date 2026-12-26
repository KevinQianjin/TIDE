import { sceneStyle, changeDepth, setInteractions, pitchFor } from './terrain'
import { viewFrame, traceGeometry, rainBoundary } from './mapProjection'
import { paintDepth } from './waterSurface'
import { Map as MapGL, LngLatBounds, setWorkerCount } from '/vendor/maplibre-gl.mjs'
import { style, dataLayers } from './stylemap'
import {
  clamp,
  east,
  degrees,
  fitBox,
  visibleLinks,
  markerPoint,
  routeAt,
  routeVisible,
  locate,
  inside,
  nameOf,
  atDepth,
  probability,
} from './citygeo'
import corners from './sheet.json'
import { crowdedPins } from './cityclusters'
setWorkerCount(Math.min(3, Math.max(1, (navigator.hardwareConcurrency || 4) - 2)))
const font = 'Manrope, "Microsoft JhengHei UI", "Microsoft JhengHei", sans-serif'
const colors = ['#52cdf2', '#15a5fd', '#1777ee', '#2356e9', '#243fce', '#3627ad']
const bgLight = '#eaf1f5',
  bgDark = '#0c1c2c'
function mapStyle(night, relief) {
  const base = style(night)
  base.sources.hk.tiles = ['tidemap://base/{z}/{x}/{y}']
  base.sources.hk.maxzoom = 13
  const bg = night ? bgDark : bgLight
  base.layers = base.layers.filter((l) => !['drain', 'culvert', 'channel', 'multi'].includes(l.id))
  base.layers.find((l) => l.id === 'mask').paint['fill-color'] = bg
  const rim = base.layers.find((l) => l.id === 'border')
  rim.paint = { 'line-color': night ? '#92c5d9' : '#728da7', 'line-width': 1.35, 'line-opacity': 0.88 }
  const count = base.layers.findIndex((l) => l.id === 'water')
  base.sources.terrain = { type: 'image', url: location.origin + '/relief.webp', coordinates: relief }
  base.layers.splice(count, 0, {
    id: 'relief',
    type: 'raster',
    source: 'terrain',
    paint: {
      'raster-fade-duration': 0,
      'raster-opacity': [
        'interpolate',
        ['linear'],
        ['zoom'],
        10,
        night ? 0.72 : 1,
        14,
        0.66,
        17,
        0.28,
        19,
        0,
      ],
    },
  })
  base.sources.reference = { type: 'image', url: location.origin + '/figure3.png', coordinates: corners }
  base.layers.push({
    id: 'plan-sheet',
    type: 'raster',
    source: 'reference',
    paint: { 'raster-opacity': 0, 'raster-fade-duration': 0 },
  })
  return base
}
function circle(c, x, y, r, fill, stroke, width = 1) {
  c.beginPath()
  c.arc(x, y, r, 0, Math.PI * 2)
  if (fill) {
    c.fillStyle = fill
    c.fill()
  }
  if (stroke) {
    c.strokeStyle = stroke
    c.lineWidth = width
    c.stroke()
  }
}
function round(c, x, y, w, h, r, fill, stroke) {
  c.beginPath()
  c.roundRect(x, y, w, h, r)
  if (fill) {
    c.fillStyle = fill
    c.fill()
  }
  if (stroke) {
    c.lineWidth = 1.4
    c.strokeStyle = stroke
    c.stroke()
  }
}
function text(c, msg, x, y, size, color, weight = 780) {
  c.fillStyle = color
  c.textBaseline = 'middle'
  c.textAlign = 'center'
  c.font = weight + ' ' + size + 'px ' + font
  c.fillText(msg, x, y + 0.25)
}
const overlap = (a, b) => !(a[2] < b[0] || a[0] > b[2] || a[3] < b[1] || a[1] > b[3])
const segment = (c, x1, y1, x2, y2, color, width) => {
  c.beginPath()
  c.moveTo(x1, y1)
  c.lineTo(x2, y2)
  c.strokeStyle = color
  c.lineWidth = width
  c.stroke()
}
const fade = (t) => Math.max(0, Math.min(1, t))
export class DistrictAtlas {
  constructor(container, canvas, data, events, night, depth) {
    this.events = events
    this.el = container
    this.canvas = canvas
    this.tray = document.getElementById('pin-groups')
    this.c = canvas.getContext('2d')
    this.static = document.createElement('canvas')
    this.labels = document.createElement('canvas')
    this.data = data
    this.q = data.projection
    this.night = night
    this.depth = depth
    this.hits = []
    this.geoHits = []
    this.highlight = -1
    this.bounds = fitBox(this.q)
    this.dirty = true
    this.timer = 0
    this.alive = true
    this.origin = performance.now()
    this.reduced = matchMedia('(prefers-reduced-motion: reduce)').matches
    this.map = new MapGL({
      container,
      style: sceneStyle(mapStyle(night, data.relief), night, depth),
      pitch: pitchFor(9.45, depth),
      maxPitch: 68,
      maxTileCacheSize: 112,
      renderWorldCopies: false,
      center: this.q.geo,
      zoom: 9.45,
      minZoom: 7.0,
      maxZoom: 20.35,
      maxBounds: [
        [112.25, 21.0],
        [116.06, 23.71],
      ],
      attributionControl: false,
      dragRotate: true,
      touchPitch: true,
      pitchWithRotate: true,
      doubleClickZoom: false,
      canvasContextAttributes: { antialias: true, preserveDrawingBuffer: true },
      fadeDuration: 100,
      refreshExpiredTiles: false,
    })
    const m = this.map
    setInteractions(m, depth)
    m.on('idle', () => {
      this.dirty = true
    })
    m.on('error', (e) => events.error(e.error?.message || 'Map'))
    m.on('load', () => {
      this.layers()
      this.dirty = true
      events.ready()
    })
    m.on('style.load', () => this.layers())
    m.on('movestart', (event) => {
      if (event.originalEvent) this.overview = false
    })
    m.on('move', () => {
      this.dirty = true
      this.highlight = -1
      this.events.moving()
    })
    m.on('moveend', () => {
      this.dirty = true
      this.scale()
    })
    m.on('click', (e) => this.click(e))
    m.on('mousemove', (e) => this.hover(e))
    m.on('mouseout', () => {
      this.highlight = -1
      this.el.style.cursor = ''
    })
    const overlayTarget = m.getCanvas()
    const local = (e) => {
      const r = overlayTarget.getBoundingClientRect()
      return { x: e.clientX - r.left, y: e.clientY - r.top }
    }
    const cancel = (ev) => {
      if (!this.drag || ev.pointerId !== this.drag.id) return
      if (overlayTarget.hasPointerCapture(ev.pointerId))
        overlayTarget.releasePointerCapture(ev.pointerId)
      this.drag = null
      this.fresh = true
      this.el.style.cursor = ''
      this.ignoreClick = performance.now() + 320
    }
    const down = (e) => {
      const s = this.s
      if (
        !s ||
        s.phase !== 'edit' ||
        s.rain === 'cloud' ||
        this.map.isMoving() ||
        e.button !== 0 ||
        this.drag ||
        !e.isPrimary
      )
        return
      const p = local(e)
      const hit = this.find({ point: p })
      if (hit?.kind !== 'site') return
      e.preventDefault()
      e.stopPropagation()
      this.drag = {
        id: e.pointerId,
        hit,
        x0: p.x,
        y0: p.y,
        x: hit.x,
        y: hit.y,
        moved: false,
        mode: s.mode,
      }
      overlayTarget.setPointerCapture(e.pointerId)
    }
    const move = (e) => {
      const drag = this.drag
      if (!drag || e.pointerId !== drag.id) return
      e.preventDefault()
      e.stopPropagation()
      const p = local(e),
        dx = p.x - drag.x0,
        dy = p.y - drag.y0
      if (Math.hypot(dx, dy) > 5) drag.moved = true
      if (!drag.moved) return
      drag.x = drag.hit.x + dx
      drag.y = drag.hit.y + dy
      const cursor = m.unproject([drag.x, drag.y]).toArray()
      drag.next = this.pickRoute(cursor, e)
      drag.ok =
        drag.next && !this.s.sites.some((site) => site.i === drag.next.i && site.i !== drag.hit.i)
      this.el.style.cursor = drag.ok ? 'grabbing' : 'not-allowed'
      this.fresh = true
    }
    const up = (e) => {
      const drag = this.drag
      if (!drag || drag.id !== e.pointerId) return
      e.preventDefault()
      e.stopPropagation()
      cancel(e)
      if (this.s.phase !== 'edit' || drag.mode !== this.s.mode) return
      if (drag.moved) {
        const p = m.unproject([drag.x, drag.y]).toArray()
        if (!inside(p, this.q)) return this.events.outside()
        this.events.movePin(drag.hit.i, this.pickRoute(p, e))
      } else this.events.hit(drag.hit, drag.hit.entry.point)
    }
    this.pointerHandlers = [
      ['pointerdown', down],
      ['pointermove', move],
      ['pointerup', up],
      ['pointercancel', cancel],
      [
        'touchstart',
        (e) => {
          if (this.drag) {
            e.preventDefault()
            e.stopPropagation()
          }
        },
      ],
    ]
    for (const [type, fn] of this.pointerHandlers)
      overlayTarget.addEventListener(type, fn, { capture: true, passive: false })

    this.observer = new ResizeObserver(() => this.resize())
    this.observer.observe(container)
    this.sheetObserver = new ResizeObserver(() => this.fitSheet())
    this.controlEl = container.closest('main').querySelector('.controls')
    if (this.controlEl) this.sheetObserver.observe(this.controlEl)
    this.resize()
    this.home(false)
    this.animate = (ts) => {
      if (!this.alive) return
      this.timer = requestAnimationFrame(this.animate)
      if (!this.s || document.hidden) return
      const animated = !this.reduced && !this.s.paused && (this.scanning() || this.s.frame)
      if (this.dirty) {
        this.layout()
        this.dirty = false
        this.fresh = true
      }
      if (!this.fresh && (!animated || ts - this.last < 33)) return
      this.fresh = false
      this.last = ts
      this.render(this.reduced ? 0 : ts)
    }
    this.timer = requestAnimationFrame(this.animate)
  }
  scanning() {
    return ['inspect', 'review'].includes(this.s?.phase)
  }
  destroy() {
    for (const [type, fn] of this.pointerHandlers)
      this.map.getCanvas().removeEventListener(type, fn, true)
    this.alive = false
    cancelAnimationFrame(this.timer)
    this.observer.disconnect()
    this.sheetObserver.disconnect()
    this.map.remove()
  }
  fitSheet() {
    if (!this.alive || !this.controlEl) return
    const vertical = this.small && this.h > 530
    const parent = this.el.closest('main')
    const top = this.controlEl.getBoundingClientRect().top
    if (vertical) parent.style.setProperty('--map-safe', Math.max(220, Math.floor(top - 6)) + 'px')
    else parent.style.removeProperty('--map-safe')
    if (this.overview && this.s?.phase === 'edit' && !this.drag) this.home(false)
  }
  resize() {
    const old = this.small
    this.w = this.el.clientWidth
    this.h = this.el.clientHeight
    this.small = this.w < 810
    this.r = Math.min(2, window.devicePixelRatio || 1)
    for (const c of [this.canvas, this.static, this.labels]) {
      c.width = Math.round(this.w * this.r)
      c.height = Math.round(this.h * this.r)
      c.getContext('2d').setTransform(this.r, 0, 0, this.r, 0, 0)
    }
    this.map.resize()
    this.fitSheet()
    this.scale()
    this.dirty = true
    if (old !== undefined && old !== this.small && this.map.getZoom() < 13.1) this.home(false)
  }
  scale() {
    const m = this.map
    const mpp = (Math.cos((m.getCenter().lat * Math.PI) / 180) * 40075016.68) / (512 * 2 ** m.getZoom())
    const meters =
      [0.5, 1, 2, 5, 10, 20, 25, 50, 100, 200, 500, 1000, 2000, 5000, 10000]
        .filter((v) => v / mpp < 88)
        .pop() || 1
    this.events.scale({ mpp, meters, width: meters / mpp, zoom: m.getZoom() })
  }
  padding() {
    const s = this.s,
      predict = !!s?.choice,
      compact = s?.compact
    const vertical = this.small && this.h > 530
    const controls = document.querySelector('.controls')?.getBoundingClientRect()
    const inspector = document.querySelector('.info-glass')?.getBoundingClientRect()
    const timeline = document.querySelector('.time-wrap')?.getBoundingClientRect()
    const top = vertical ? 118 : 88
    const bottom = vertical
      ? this.h - (timeline?.top ?? inspector?.top ?? controls?.top ?? this.h * 0.58) + 15
      : timeline
        ? this.h - timeline.top + 18
        : 66
    const left = vertical ? 14 : compact ? 48 : (controls?.right || Math.min(this.w * 0.33, 353)) + 17
    const right = vertical ? 57 : 85
    return {
      top: Math.min(top, this.h * 0.255),
      bottom: Math.min(bottom, Math.max(0, this.h - top - 98)),
      left,
      right,
    }
  }
  home(move = true) {
    this.fit(this.bounds, move, 13.25)
  }
  fit(points, move = true, maxZoom = 17.4) {
    if (!points.length) return
    this.overview = points === this.bounds
    const b = new LngLatBounds()
    for (const p of points) b.extend(p)
    const padding = this.padding()
    if (points !== this.bounds) {
      padding.top += this.small ? 28 : 50
      padding.left += this.small ? 24 : 48
      padding.right += this.small ? 66 : 32
      padding.bottom += this.small ? 17 : 23
      if (padding.top + padding.bottom > this.h - 64)
        padding.bottom = Math.max(0, this.h - padding.top - 64)
    }
    // Padding is used only for camera fitting. It never changes the click coordinate system.
    const camera = this.map.cameraForBounds(b, { padding, maxZoom })
    if (camera)
      this.map.easeTo({
        center: this.map.cameraForBounds(b, { padding: 0, maxZoom }).center,
        offset: [(padding.left - padding.right) / 2, (padding.top - padding.bottom) / 2],
        zoom: camera.zoom - (this.depth && points === this.bounds ? 0.1 : 0),
        pitch: pitchFor(camera.zoom, this.depth),
        bearing: 0,
        retainPadding: false,
        duration: move && !this.reduced ? 580 : 0,
      })
  }
  focus(point, zoom = 17.4) {
    this.overview = false
    const p = this.padding()
    this.map.easeTo({
      center: point,
      zoom,
      pitch: pitchFor(zoom, this.depth),
      retainPadding: false,
      offset: [(p.left - p.right) / 2, (p.top - p.bottom) / 2],
      duration: this.reduced ? 0 : 560,
    })
  }
  zoom(n) {
    this.overview = false
    this.map.easeTo({
      zoom: this.map.getZoom() + n,
      pitch: pitchFor(this.map.getZoom() + n, this.depth),
      duration: this.reduced ? 0 : 235,
    })
  }
  center() {
    return this.map.getCenter().toArray()
  }
  layers() {
    const m = this.map,
      s = this.s
    if (!s || !m.getLayer('plan-sheet')) return
    for (const id of dataLayers)
      if (m.getLayer(id)) {
        m.setLayoutProperty(id, 'visibility', s.infrastructure && s.drain ? 'visible' : 'none')
      }
    m.setLayoutProperty('contours', 'visibility', s.relief ? 'visible' : 'none')
    m.setLayoutProperty('relief', 'visibility', s.relief ? 'visible' : 'none')
    m.setPaintProperty('plan-sheet', 'raster-opacity', s.sheet && !s.drain ? s.opacity / 100 : 0)
  }
  set(next) {
    const prev = this.s
    this.s = next
    if (next.depth !== this.depth) {
      this.depth = next.depth
      const p = this.padding()
      changeDepth(this.map, this.depth, [(p.left - p.right) / 2, (p.top - p.bottom) / 2])
      this.dirty = true
    }
    if (next.night !== this.night) {
      this.night = next.night
      this.map.setStyle(sceneStyle(mapStyle(next.night, this.data.relief), next.night, this.depth), {
        diff: false,
      })
    }
    if (
      !prev ||
      ['drain', 'infrastructure', 'sheet', 'opacity', 'relief', 'night'].some((k) => prev[k] !== next[k])
    )
      this.layers()
    if (prev?.report?.steps !== next.report?.steps || prev?.phase !== next.phase)
      this.origin = performance.now()
    if (next.paused && !prev?.paused) this.pauseTime = performance.now()
    if (!next.paused && prev?.paused) this.origin += performance.now() - this.pauseTime
    if (
      !prev ||
      [
        'en',
        'night',
        'drain',
        'net',
        'sites',
        'active',
        'rain',
        'cells',
        'profile',
        'weather',
        'choice',
        'frame',
        'marked',
        'names',
        'pipes',
        'infrastructure',
        'sheet',
        'highlight',
        'phase',
        'report',
        'inspection',
        'offset',
        'cloud',
        'compact',
      ].some((k) => prev[k] !== next[k])
    )
      this.dirty = true
    this.fresh = true
  }
  xy(p) {
    return this.view.point(p)
  }
  visible(x, y, pad = 24) {
    return x >= -pad && x <= this.w + pad && y >= -pad && y <= this.h + pad
  }
  find(e) {
    const { x, y } = e.point
    for (let k = this.hits.length - 1; k >= 0; k--) {
      const h = this.hits[k]
      if (h.box && x >= h.box[0] && x <= h.box[2] && y >= h.box[1] && y <= h.box[3]) return h
      if (Math.hypot(h.x - x, h.y - y) <= h.r) return h
    }
    return null
  }
  pickRoute(p, event) {
    if (!this.s.pipes) return null
    return routeAt(
      p,
      this.s.net,
      this.z,
      this.mpp,
      event?.pointerType === 'touch' ||
        event?.changedTouches?.length ||
        matchMedia('(pointer: coarse)').matches,
    )
  }
  hover(e) {
    if (!this.s || this.map.isMoving()) return
    const p = e.lngLat.toArray()
    const hit = this.find(e)
    this.el.style.cursor = hit ? 'pointer' : this.s.phase === 'edit' ? 'crosshair' : 'grab'
    let k = -1
    if (hit?.i != null) k = hit.i
    else if (this.s.phase === 'edit' && this.s.rain === 'site') {
      k = this.pickRoute(p, e.originalEvent)?.i ?? -1
      this.el.style.cursor = k >= 0 ? 'pointer' : 'grab'
    } else if (this.z >= 14.8 && this.s.pipes && this.s.rain !== 'cloud') {
      const f = locate(p, this.s.net)
      if (f.offset < Math.min(45, this.mpp * 12)) k = f.i
    }
    if (k !== this.highlight) {
      this.highlight = k
      this.fresh = true
    }
  }
  click(e) {
    const s = this.s
    if (!s || this.map.isMoving() || this.drag || performance.now() < (this.ignoreClick || 0)) return
    const p = e.lngLat.toArray()
    const hit = this.find(e)
    const bypass =
      s.phase === 'edit' &&
      (e.originalEvent?.shiftKey || (s.rain === 'cloud' ? hit?.kind !== 'cloud' : hit?.kind === 'cloud'))
    if (hit && !bypass) {
      this.events.hit(hit, p)
      return
    }
    if (!inside(p, this.q)) return this.events.outside()
    if (s.phase === 'edit') {
      if (s.rain === 'cloud' && s.drain) return this.events.shower(p)
      if (s.rain === 'read') return this.events.sample(p)
      return this.events.add(this.pickRoute(p, e.originalEvent))
    }
    const near = locate(p, s.net)
    const depth = atDepth(p, s.frame, this.q)
    this.events.inspect({
      point: p,
      depth,
      i: near.offset < Math.min(80, 16 * this.mpp + 1.5) ? near.i : null,
      offset: near.offset,
    })
  }

  layout() {
    const m = this.map
    const view = (this.view = viewFrame(m, this.w, this.h))
    this.z = view.zoom
    this.mpp = view.mpp
    this.viewport = [view.minx, view.miny, view.maxx, view.maxy]
    this.canvas.dataset.camera = view.camera
    const c = this.static.getContext('2d'),
      lab = this.labels.getContext('2d')
    c.clearRect(0, 0, this.w, this.h)
    lab.clearRect(0, 0, this.w, this.h)
    this.geoHits = []
    this.reserved = []
    this.lines = []
    this.traces = []
    this.spouts = []
    for (const hud of document.querySelectorAll(
      '.map-buttons, .district header>.frost, .controls, .time-wrap, .map-foot',
    )) {
      const b = hud.getBoundingClientRect()
      if (b.width && b.height) this.reserved.push([b.left - 4, b.top - 4, b.right + 4, b.bottom + 4])
    }
    const s = this.s
    c.lineCap = 'round'
    c.lineJoin = 'round'
    this.graticule(c)
    if (s.drain && s.phase === 'edit') this.rainLayer(c)
    if (s.drain && s.frame?.wet?.length) this.water(c)
    this.network(c)
    if (s.infrastructure && !s.drain && this.z >= 11.4) this.reservoirs(c)
    if (s.infrastructure && !s.drain && this.z >= 15.75) this.hydrants(c)
    this.badges = this.markers()
    this.stackButtons()
    this.badges.forEach((b) => this.reserved.push(b.box, [b.x - 10, b.y - 10, b.x + 10, b.y + 10]))
    if (s.drain && s.phase === 'edit' && s.profile?.observed) this.gauges(lab)
    if (s.names) this.typography(lab)
  }
  graticule(c) {
    if (this.z > 13 || this.small || this.view.perspective) return
    let q = this.q
    c.save()
    c.beginPath()
    c.rect(-1, -1, this.w + 2, this.h + 2)
    for (const ring of q.boundary) {
      ring.forEach((p, i) => {
        const [x, y] = this.xy(degrees(p, q))
        if (i) c.lineTo(x, y)
        else c.moveTo(x, y)
      })
      c.closePath()
    }
    c.clip('evenodd')
    c.globalAlpha = clamp((13 - this.z) * 0.8, 0.1, 1)
    const color = this.s.night ? '#7bc9e21e' : '#42648214'
    const ink = this.s.night ? '#9fbedc91' : '#69849e90'
    const unit = this.z < 11 ? 0.1 : 0.05
    for (let k = -13; k <= 13; k++) {
      const lon = 114.15 + k * unit,
        lat = 22.35 + k * unit
      const [x, y] = this.xy([lon, lat])
      if (x > 0 && x < this.w) {
        segment(c, x, 0, x, this.h, color, 0.9)
        if (x > 380 && x < this.w - 300) text(c, lon.toFixed(2) + '° E', x, this.h - 25, 10, ink)
      }
      if (y > 0 && y < this.h) {
        segment(c, 0, y, this.w, y, color, 0.9)
        if (y > 98 && y < this.h - 100) text(c, lat.toFixed(2) + '° N', this.w - 48, y, 10, ink)
      }
    }
    c.restore()
  }
  rainLayer(c) {
    const s = this.s,
      profile = s.profile
    if (profile && !profile.observed) {
      c.save()
      c.beginPath()
      for (const ring of this.q.boundary) {
        ring.forEach((p, i) => {
          const [x, y] = this.xy(degrees(p, this.q))
          if (!i) c.moveTo(x, y)
          else c.lineTo(x, y)
        })
        c.closePath()
      }
      c.clip('evenodd')
      const knots = (k) => [...new Set(profile.samples.map((p) => p[k]))].sort((a, b) => a - b)
      const X = knots(0),
        Y = knots(1)
      const sides = (a, x) => {
        const i = a.indexOf(x)
        return [((a[i - 1] ?? 2 * x - a[i + 1]) + x) / 2, ((a[i + 1] ?? 2 * x - a[i - 1]) + x) / 2]
      }
      for (const [lon, lat, v] of profile.samples) {
        const [west, east] = sides(X, lon),
          [south, north] = sides(Y, lat)
        const pts = [
          [west, north],
          [east, north],
          [east, south],
          [west, south],
        ].map((p) => this.xy(p))
        if (
          pts.every((p) => p[0] < 0) ||
          pts.every((p) => p[0] > this.w) ||
          pts.every((p) => p[1] < 0) ||
          pts.every((p) => p[1] > this.h)
        )
          continue
        const q = v * 2
        const hue = clamp(181 + q * 1.65, 185, 354)
        c.fillStyle =
          q < 0.1 ? '#236fa006' : 'hsla(' + hue + ',83%,53%,' + clamp(0.17 + q / 150, 0.2, 0.64) + ')'
        c.beginPath()
        pts.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y)))
        c.closePath()
        c.fill()
        c.strokeStyle = '#ffffff4f'
        c.stroke()
        if (this.z >= 12.1 && this.z < 14.8 && q > 0) {
          const [u, w] = this.xy([lon, lat])
          text(c, Number(q.toFixed(1)), u, w, 11, s.night ? '#fff' : '#133055')
        }
      }
      c.restore()
    }
    if (!profile)
      for (const [i, cell] of s.cells.entries()) {
        const [x, y, r] = rainBoundary(c, this.view, cell.point, cell.radius, this.q)
        if (!this.visible(x, y, r + 25)) continue
        const fill = c.createRadialGradient(x, y, 0, x, y, r)
        const ink = cell.intensity >= s.weather.intensity ? '#5c55ed' : '#0aabcc'
        fill.addColorStop(0, ink + '88')
        fill.addColorStop(1, ink + '10')
        c.setLineDash([5, 5])
        c.fillStyle = fill
        c.fill()
        c.strokeStyle = ink
        c.lineWidth = s.cloud === i ? 2 : 1.3
        c.stroke()
        c.setLineDash([])
        circle(c, x, y, 16, ink, 'white', 2)
        text(c, cell.intensity, x, y, 10.7, '#fff')
        this.geoHits.push({ x, y, kind: 'cloud', index: i, r: 18 })
        this.reserved.push([x - 18, y - 18, x + 18, y + 18])
      }
  }
  gauges(c) {
    const s = this.s
    const stations = s.profile.stations
      .map((item) => {
        const [x, y] = this.xy(item.point)
        return { item, x, y, kind: 'gauge', r: 10 }
      })
      .filter((h) => this.visible(h.x, h.y, 0))
      .sort((a, b) => (b.item.mm ?? -1) - (a.item.mm ?? -1))
    // Retain every point even when screen space cannot hold every name.
    for (const hit of stations) {
      const { x, y, item } = hit
      circle(c, x, y, this.z < 9 ? 3.5 : 4.5, item.mm == null ? '#8194a6' : '#0067d9', '#fff', 1.6)
      this.reserved.push([x - 6, y - 6, x + 6, y + 6])
      this.geoHits.push(hit)
    }
    const rows = []
    const dense = this.small || this.z < 10.5
    for (const hit of stations) {
      const { x, y, item } = hit
      const name = nameOf(item.name, s.en)
      const value = item.mm == null ? (s.en ? 'No data' : '缺測') : item.mm + ' mm'
      const tag = name + '  ' + value
      c.font = '780 11px ' + font
      const w = Math.ceil(c.measureText(tag).width / 2) + 9
      const limit = dense ? (this.small ? 5 : 13) : 40
      if (rows.length >= limit) break
      const choices = dense
        ? [
            [0, -25],
            [0, 25],
          ]
        : [
            [0, -24],
            [0, 24],
            [w + 13, 0],
            [-w - 13, 0],
          ]
      for (const [dx, dy] of choices) {
        const u = x + dx,
          v = y + dy
        const pad = dense ? 5 : 3
        const box = [u - w - pad, v - 11 - pad, u + w + pad, v + 11 + pad]
        if (
          box[0] < 2 ||
          box[2] > this.w - 2 ||
          box[1] < 2 ||
          box[3] > this.h - 2 ||
          this.reserved.some((g) => overlap(g, box))
        )
          continue
        hit.box = [u - w, v - 11, u + w, v + 11]
        this.reserved.push(box)
        rows.push([u, v, w, tag, item.mm])
        break
      }
    }
    for (const [u, v, w, tag, mm] of rows) {
      round(
        c,
        u - w,
        v - 11,
        2 * w,
        22,
        11,
        mm == null ? '#546c84' : mm > 0 ? '#2452d5' : '#1164bb',
        '#fff',
      )
      text(c, tag, u, v, 11, 'white')
    }
  }
  network(c) {
    const s = this.s,
      z = this.z,
      detailed = z > 15.2
    const iv = this.viewport,
      flow = s.frame?.series
    const paths = Array.from({ length: 10 }, () => new Path2D())
    const junction = new Path2D(),
      important = new Path2D()
    const ids = new Set(),
      show = s.pipes
    const minz = clamp((z - 11.2) / 4, 0, 1)
    if (!show) return
    const region = visibleLinks(s.net, this.map.getCenter().toArray(), this.view.span, z)
    for (const e of region) {
      const [x1, y1, x2, y2] = e.bounds
      if (x1 > iv[2] || x2 < iv[0] || y1 > iv[3] || y2 < iv[1]) continue
      if (s.edit && !routeVisible(e, s.net, z, this.mpp)) continue
      if (z < 9.2 && e.l < this.mpp * 0.35 && e.d < (s.drain ? 1450 : 400)) continue
      const large = s.drain ? e.d >= 750 : e.d >= 300 || e.k === 'primary'
      let g = large ? 1 : 0
      if (s.drain && e.k === 'ch') g = 2
      if (!s.drain && (e.k === 'tie' || e.k === 'reservoir')) g = 3
      if (e.k === 'figure3' || e.k === 'retire') g = e.k === 'figure3' ? 4 : 5
      const i = e.i
      if (flow) {
        if (s.drain) {
          if (flow[2][i] > 0.00001) g = 9
          else if (flow[0][i] > 0.87) g = 8
          else if (flow[0][i] > 0.58) g = 7
          else if (flow[0][i] > 0.25) g = 6
        } else {
          if (flow[0][i] < 15) g = 9
          else if (flow[0][i] < 22) g = 8
          else if (flow[0][i] < 30) g = 7
          else if (flow[0][i] < 40) g = 6
        }
      }
      const [x, y] = traceGeometry(paths[g], e, this.view)
      if (detailed) {
        for (const id of [e.a, e.b])
          if (!ids.has(id)) {
            ids.add(id)
            const pt = s.net.nodes[id],
              [u, v] = this.xy(pt)
            if (!this.visible(u, v)) continue
            const r = clamp(1.45 + (z - 15.5) * 0.52, 1.35, 4.4)
            const icon = pt[s.drain ? 6 : 4] ? important : junction
            const radius = icon === important ? r + 1.2 : r
            icon.moveTo(u + radius, v)
            icon.arc(u, v, radius, 0, 2 * Math.PI)
          }
        if (flow && Math.abs(flow[1][i]) > (s.drain ? 0.0003 : 0.003) && e.l / this.mpp > 23)
          this.traces.push(e)
      }
      if (flow && s.drain && flow[2][i] > 0.0001 && z >= 14.85) this.spouts.push([x, y, flow[2][i]])
    }
    if (!show) return
    const colors = s.night
      ? [
          '#3ca6f7',
          '#6accff',
          '#45c9c5',
          '#9e80f3',
          '#83d2ff',
          '#e9b65c',
          '#4bceef',
          '#1cd495',
          '#ffbb49',
          '#ff735e',
        ]
      : [
          '#1682de',
          '#005fc5',
          '#079d9f',
          '#765bdc',
          '#004fd1',
          '#c0811a',
          '#328bdb',
          '#0a9ca9',
          '#d28209',
          '#ea4a28',
        ]
    const width =
      z < 14 ? clamp(0.88 + (z - 11.5) * 0.15, 0.65, 1.28) : clamp(1.4 + (z - 14) * 0.9, 1.4, 7.6)
    const weights = [1, 1.44, 1.12, 1.05, 1.6, 1.36, 1, 1.15, 1.32, 1.48]
    if (z > (flow && s.drain ? 16.25 : 14.05))
      for (let i = 0; i < 10; i++) {
        c.strokeStyle = s.night ? '#0b1f36b5' : '#ffffffce'
        c.lineWidth = width * weights[i] + clamp((z - 14) * 1.25, 1, 3.8)
        c.stroke(paths[i])
      }
    for (let i = 0; i < 10; i++) {
      c.lineWidth = width * weights[i]
      c.globalAlpha =
        i < 4
          ? flow && s.drain
            ? clamp(0.28 + minz * 0.44, 0.28, 0.78)
            : clamp((i === 1 ? 0.82 : 0.64) + minz * 0.28, 0.35, 0.95)
          : 0.97
      c.strokeStyle = colors[i]
      if ([3, 5].includes(i)) c.setLineDash(z < 15 ? [3, 4] : [8, 6])
      c.stroke(paths[i])
      c.setLineDash([])
    }
    c.globalAlpha = 1
    if (detailed) {
      c.fillStyle = s.night ? '#244664' : 'white'
      c.strokeStyle = colors[1]
      c.lineWidth = 1.45
      c.fill(junction)
      c.stroke(junction)
      c.fillStyle = s.drain ? '#056387' : '#06896a'
      c.strokeStyle = '#ffffff'
      c.fill(important)
      c.stroke(important)
    }
  }
  reservoirs(c) {
    const radius = clamp(3.2 + (this.z - 11.4) * 0.7, 3.2, 8.5)
    // Outlined locations are official reference records, never model sources.
    if (this.z >= 11.4)
      for (const item of this.data.waterworks) {
        const chosen = this.s.inspection?.worksite?.code === item.code
        if (item.reservoir || (!chosen && this.z < (item.kind === 'RV' ? 11.4 : 12.6))) continue
        const [x, y] = this.xy(item.point)
        if (!this.visible(x, y)) continue
        const r = chosen ? 7 : radius * 0.77
        round(c, x - r, y - r, r * 2, r * 2, Math.max(1, r * 0.35), '#fff', '#146A82')
        if (r > 4) round(c, x - 2, y - 2, 4, 4, 1, '#146A82')
        this.geoHits.push({ x, y, r: r + 4, kind: 'worksite', item })
        if (chosen || this.z >= 16.2) {
          const name = nameOf(item.name, this.s.en)
          c.font = '650 11px ' + font
          const half = c.measureText(name).width / 2 + 8
          const box = [x - half, y + 10, x + half, y + 33]
          if (box[0] > 3 && box[2] < this.w - 3 && !this.reserved.some((g) => overlap(box, g))) {
            round(c, x - half, y + 10, half * 2, 21, 8, '#15586aed', '#fff')
            text(c, name, x, y + 20, 11, '#fff', 650)
            this.reserved.push(box)
          }
        }
      }
    for (const item of this.data.reservoirs) {
      const [x, y] = this.xy(item.point)
      if (!this.visible(x, y)) continue
      circle(c, x, y, radius + 1, '#f7fcff', '#1c7389', 1)
      circle(c, x, y, radius - 1.1, '#008972')
      this.geoHits.push({ x, y, r: radius + 4, kind: 'reservoir', item })
      if (this.z >= 14.75) {
        const name = nameOf(item.name, this.s.en)
        c.font = '700 11px ' + font
        const half = c.measureText(name).width / 2 + 8
        const box = [x - half, y - 33, x + half, y - 11]
        if (!this.reserved.some((g) => overlap(box, g))) {
          round(c, x - half, y - 33, half * 2, 21, 8, '#006d62ed', '#fff')
          text(c, name, x, y - 23, 11, '#fff', 700)
          this.reserved.push(box)
        }
      }
    }
  }
  hydrants(c) {
    for (const e of this.data.hydrants) {
      const [x, y] = this.xy(e)
      if (!this.visible(x, y)) continue
      const radius = this.z >= 17 ? 7.3 : 4.3
      circle(c, x, y, radius, e[3] === 'SWH' ? '#7c63ce' : '#0e9370', '#fff', 1.45)
      if (this.z >= 17) text(c, e[3] === 'SWH' ? 'S' : 'H', x, y, 9, '#fff')
      this.reserved.push([x - 8, y - 8, x + 8, y + 8])
      this.geoHits.push({ x, y, r: 10, kind: 'hydrant', item: e })
    }
  }

  typography(c) {
    const s = this.s,
      z = this.z,
      night = s.night
    const used = new Map()
    const keys = [
      [114.155, 22.262, '香港島', 'Hong Kong Island', 7, 'urban'],
      [114.173, 22.325, '九龍', 'Kowloon', 7, 'urban'],
      [113.943, 22.253, '大嶼山', 'Lantau Island', 7, 'urban'],
      [114.11, 22.432, '新界', 'New Territories', 7, 'urban'],
      [114.025, 22.445, '元朗', 'Yuen Long', 8, 'DIS'],
      [113.975, 22.394, '屯門', 'Tuen Mun', 8, 'DIS'],
      [114.272, 22.384, '西貢', 'Sai Kung', 8, 'DIS'],
      [114.164, 22.45, '大埔', 'Tai Po', 8, 'DIS'],
      [114.127, 22.504, '上水', 'Sheung Shui', 8, 'DIS'],
      [114.19, 22.386, '沙田', 'Sha Tin', 8, 'DIS'],
      [114.107, 22.374, '荃灣', 'Tsuen Wan', 8, 'DIS'],
      [113.941, 22.289, '東涌', 'Tung Chung', 8, 'DIS'],
      [114.029, 22.209, '長洲', 'Cheung Chau', 8.5, 'DIS'],
      [114.12, 22.208, '南丫島', 'Lamma Island', 8.5, 'DIS'],
      [114.227, 22.418, '馬鞍山', 'Ma On Shan', 9, 'DIS'],
      [114.253, 22.311, '將軍澳', 'Tseung Kwan O', 9, 'DIS'],
      [113.867, 22.256, '大澳', 'Tai O', 9.3, 'DIS'],
      [114.203, 22.3, '維多利亞港', 'Victoria Harbour', 9.3, 'sea'],
      [114.303, 22.501, '大鵬灣', 'Mirs Bay', 9.4, 'sea'],
      [113.956, 22.471, '后海灣', 'Deep Bay', 9.4, 'sea'],
      [114.108, 22.347, '青衣', 'Tsing Yi', 9.6, 'DIS'],
      [114.001, 22.46, '天水圍', 'Tin Shui Wai', 9.7, 'DIS'],
      [114.158, 22.282, '中環', 'Central', 9.8, 'DIS'],
      [114.221, 22.312, '觀塘', 'Kwun Tong', 9.8, 'DIS'],
      [114.162, 22.331, '深水埗', 'Sham Shui Po', 10, 'DIS'],
      [114.099, 22.421, '八鄉', 'Pat Heung', 10.3, 'DIS'],
      [114.0436, 22.4522, '東成里', 'Tung Shing Lei', 11.5, 'DIS'],
    ].filter((p) => p[4] <= z + 0.05 && (p[5] !== 'urban' || z < 10.6))
    const area = z < 10.95 ? keys : z < 13.3 ? keys.concat(this.data.places) : this.data.places
    for (const a of area) {
      if (a[4] > z + 0.05) continue
      if (z < 12 && a[5] === 'DIS' && !keys.includes(a) && this.small) continue
      if (!this.view.contains(a)) continue
      const [x, y] = this.xy(a)
      if (!this.visible(x, y, -6)) continue
      const road = a[5] === 'rd',
        main = ['DIS', 'TOW', 'urban', 'sea'].includes(a[5])
      const txt = a[s.en ? 3 : 2] || a[2]
      if (
        !txt ||
        txt.length > 38 ||
        used.get(txt)?.some((p) => Math.hypot(p[0] - x, p[1] - y) < (road ? 378 : 600))
      )
        continue
      const angle = road ? (Math.PI / 180) * (((a[6] - this.view.bearing + 450) % 180) - 90) : 0
      const size =
        (a[5] === 'urban'
          ? z < 8.5
            ? 14
            : 17.5
          : main
            ? clamp(z + 3.2, 12.3, 15.5)
            : road
              ? 12
              : 12.5) -
        (this.small ? 2 : 0) -
        (s.en && main ? 1 : 0)
      c.font = (main ? '810 ' : road ? '670 ' : '720 ') + size + 'px ' + font
      const len = c.measureText(txt).width / 2
      const dx = Math.abs(len * Math.cos(angle)) + (main ? 10 : 8),
        dy = Math.abs(len * Math.sin(angle)) + (main ? 14 : 9)
      let dy2 = 0,
        placed = null
      for (const v of main && !this.small && z >= 10.5
        ? [0, -20, 20]
        : main && z >= 8.25
          ? [0, -10, 12]
          : [0]) {
        const box = [x - dx, y + v - dy, x + dx, y + v + dy]
        if (box[0] >= -4 && box[2] <= this.w + 4 && !this.reserved.some((g) => overlap(g, box))) {
          placed = box
          dy2 = v
          break
        }
      }
      if (!placed) continue
      this.reserved.push(placed)
      if (!used.has(txt)) used.set(txt, [])
      used.get(txt).push([x, y])
      c.save()
      c.translate(x, y + dy2)
      c.rotate(angle)
      c.textAlign = 'center'
      c.textBaseline = 'middle'
      c.lineJoin = 'round'
      c.strokeStyle = night ? '#122638ea' : '#fffffff2'
      c.lineWidth = main ? 4.1 : 3
      c.strokeText(txt, 0, 0)
      c.fillStyle = night
        ? main
          ? '#f0f6ff'
          : '#b9d2de'
        : a[5] === 'sea'
          ? '#3e87ad'
          : main
            ? '#304b63'
            : a[5] === 'PAR'
              ? '#417255'
              : '#596f80'
      c.fillText(txt, 0, 0)
      c.restore()
    }
  }
  water(c) {
    paintDepth(
      c,
      this.s.frame.wet,
      this.q,
      this.map.getCenter().toArray(),
      this.mpp,
      this.w,
      this.h,
      (point) => this.xy(point),
      this.view,
    )
  }
  // The canvas still draws each individual marker. Counts are real buttons so
  // keyboard and touch users can expand the same group without precise aiming.
  stackButtons() {
    const tray = this.tray
    while (tray.children.length > this.stacks.length) tray.lastChild.remove()
    tray.classList.toggle('placing-rain', this.s.phase === 'edit' && this.s.rain === 'cloud')
    for (const [i, hit] of this.stacks.entries()) {
      let b = tray.children[i]
      if (!b) {
        b = document.createElement('button')
        b.type = 'button'
        b.className = 'pin-bundle'
        b.onclick = () => {
          const h = this.stacks[i]
          if (!h || this.map.isMoving()) return
          if (this.z < 18.65) this.fit(h.pack.points, true, 20.25)
          else this.events.hit(h)
        }
        tray.appendChild(b)
      }
      const count = hit.pack.ids.length
      const label =
        this.z < 18.65
          ? this.s.en
            ? 'Zoom to ' + count + ' pins'
            : '放大這 ' + count + ' 個點'
          : this.s.en
            ? 'View ' + count + ' pins'
            : '查看這 ' + count + ' 個點'
      if (b.title !== label) {
        b.title = label
        b.setAttribute('aria-label', label)
        b.textContent = '×' + count
      }
      b.style.left = Math.round(hit.x - 21) + 'px'
      b.style.top = Math.round(hit.y - 15) + 'px'
      b.tabIndex = tray.classList.contains('placing-rain') ? -1 : 0
      b.classList.toggle('complete', !!hit.pack.fixed)
    }
  }
  markers() {
    const s = this.s,
      edit = s.phase === 'edit'
    const rows = edit ? s.sites : s.marked
    this.stacks = []
    if (!rows) return []
    const list = [],
      boxes = this.reserved.slice()
    const compact = rows.length > 10 || (this.small && rows.length > 3)
    const candidates = []
    for (const entry of rows) {
      const e = s.net.links[entry.i]
      if (!e) continue
      const pin = markerPoint(s.net, entry.i, entry.point)
      const [x, y] = this.xy(pin)
      if (!this.visible(x, y, 80)) continue
      candidates.push({ entry, pin, x, y })
    }
    // Keep a selected pin and the current instrument visible and individually draggable.
    const canStack = candidates.filter(
      ({ entry: e }) => e.i !== s.active && e.i !== s.report?.pending?.site,
    )
    const stacks = crowdedPins(canStack, this.small)
    const grouped = new Set(stacks.flatMap((g) => g.ids))
    const single = candidates.filter((p) => !grouped.has(p.entry.i))
    const used = single
      .map((p) => p.entry)
      .sort((a, b) => Number(b.i === s.active) - Number(a.i === s.active))
    for (const { x, y } of single) boxes.push([x - 9, y - 9, x + 9, y + 9])
    for (const pack of stacks) {
      let placement
      for (const [dx, dy] of [
        [0, 0],
        [0, -34],
        [0, 34],
        [-38, 0],
        [38, 0],
        [-37, -36],
        [37, -36],
        [-37, 36],
        [37, 36],
        [0, -70],
        [0, 70],
      ]) {
        const x = pack.x + dx,
          y = pack.y + dy
        const box = [x - 23, y - 17, x + 23, y + 17]
        if (box[0] < 0 || box[1] < 0 || box[2] > this.w || box[3] > this.h) continue
        if (!placement) placement = { x, y, box }
        if (!boxes.some((r) => overlap(box, r))) {
          placement = { x, y, box }
          break
        }
      }
      if (!placement) continue
      boxes.push(placement.box)
      this.reserved.push(placement.box)
      this.stacks.push({ kind: 'stack', ...placement, r: 20, pack })
    }
    for (const entry of used) {
      const e = s.net.links[entry.i]
      if (!e) continue
      const pin = markerPoint(s.net, entry.i, entry.point)
      const [x, y] = this.xy(pin)
      if (!this.visible(x, y, 80)) continue
      const focus = entry.i === s.active
      const local = entry.positive || edit
      const certain = !edit && entry.visits && entry.positive
      const must = entry.i === s.report?.pending?.site
      const fixed = entry.fixed,
        hot = entry.p >= 0.8 || edit
      const severity = edit ? entry.level : !local ? 0 : Math.max(1, Math.round(entry.mu))
      let label = edit
        ? severity + '%'
        : fixed
          ? '✓'
          : certain
            ? '≈' + severity + '%'
            : probability(entry.p, 0)
      if (!edit && !certain && !fixed) label = 'P ' + label
      if (entry.uncertain) label = '?'
      if (entry.retested) label = s.en ? 'Not detected' : '未檢出'
      const num = entry.displayNo ?? rows.findIndex((r) => r.i === entry.i) + 1
      if (!fixed && (compact || (this.small && this.z < 11.5)) && !focus) label = String(num)
      const color = must
        ? '#7045e9'
        : entry.retested
          ? '#3b7995'
          : entry.uncertain
            ? '#a76818'
            : fixed
              ? '#087f64'
              : hot
                ? '#e94d34'
                : entry.p > 0.5
                  ? '#e98519'
                  : '#c18c16'
      const w = Math.max(28, label.length * 7.5 + 18),
        h = compact && !focus ? 24 : 29
      let bx = x,
        by = y - 30 - h * 0.25,
        box = null
      for (const [dx, dy] of [
        [0, -34],
        [0, 34],
        [0.5 * w + 16, -8],
        [-0.5 * w - 16, -8],
        [0, -67],
        [0, 67],
        [w + 12, -44],
        [-w - 12, 37],
        [-w - 9, -39],
        [w + 9, 39],
        [0, -95],
        [0, 95],
      ]) {
        const candidate = [
          x + dx - w / 2 - 3,
          y + dy - h / 2 - 2,
          x + dx + w / 2 + 3,
          y + dy + h / 2 + 2,
        ]
        if (candidate[0] < 0 || candidate[2] > this.w || candidate[1] < 0 || candidate[3] > this.h)
          continue
        if (!boxes.some((r) => overlap(candidate, r))) {
          bx = x + dx
          by = y + dy
          box = candidate
          break
        }
      }
      if (box) boxes.push(box)
      list.push({
        i: e.i,
        x,
        y,
        bx,
        by,
        w,
        h,
        label,
        num,
        color,
        focus,
        box: box || [x - 5, y - 5, x + 5, y + 5],
        tag: !!box,
        local,
        certain,
        entry,
        r: 12,
        kind: 'site',
      })
    }
    return list.reverse()
  }
  line(c, e, color, width, dash) {
    c.beginPath()
    traceGeometry(c, e, this.view)
    c.strokeStyle = color
    c.lineWidth = width
    if (dash) c.setLineDash(dash)
    c.stroke()
    if (dash) c.setLineDash([])
  }
  pulse(c, x, y, color, t, scale = 1) {
    const u = (t / 1550) % 1
    c.save()
    c.globalAlpha = 0.58 * (1 - u)
    circle(c, x, y, (12 + 29 * u) * scale, null, color, 2)
    c.restore()
  }

  scan(c, ts) {
    const s = this.s
    const pending = s.report?.pending
    if (!pending) return
    const index = pending.site
    const phase = ts ? fade(((ts - this.origin) / (index < 0 ? 1750 : 980)) * s.speed) : 0.5
    if (index < -1 && s.report.targets?.length) {
      c.save()
      const sites = s.report.targets
      const color = index === -4 ? '#08789d' : index === -2 ? '#5d45da' : '#bc5c14'
      for (const [k, i] of sites.entries()) {
        const e = s.net.links[i]
        const [x, y] = this.xy([e.x, e.y])
        if (!this.visible(x, y)) continue
        const a = phase - (k / (sites.length + 2)) * 0.72
        if (a < 0) continue
        const radius = sites.length < 25 ? 5 : 2.2
        c.globalAlpha = 1
        circle(c, x, y, radius, color, '#fff', 1.2)
        if (a < 0.28) {
          c.globalAlpha = 1 - a / 0.28
          circle(c, x, y, radius + a * 45, null, color, 1.5)
        }
      }
      c.restore()
      return
    }
    if (index < 0) {
      const left = this.xy(this.bounds[0])[0],
        right = this.xy(this.bounds[1])[0]
      const u = clamp(left, 0, this.w),
        v = clamp(right, 0, this.w)
      const x = u + (v - u) * (index === -1 ? phase : 1 - phase)
      c.save()
      c.beginPath()
      for (const ring of s.net.path) {
        for (let i = 0; i < ring.length; i += 2) {
          const [a, b] = this.view.project(ring[i], ring[i + 1])
          if (!i) c.moveTo(a, b)
          else c.lineTo(a, b)
        }
        c.closePath()
      }
      c.clip('evenodd')
      const g = c.createLinearGradient(x - 150, 0, x + 150, 0)
      g.addColorStop(0, '#0c8bfd00')
      g.addColorStop(0.49, index === -1 ? '#008ffff0' : '#7146eddd')
      g.addColorStop(0.505, '#a6fdffdd')
      g.addColorStop(1, '#0c8bfd00')
      c.globalAlpha = 0.62
      c.fillStyle = g
      c.fillRect(x - 150, 0, 300, this.h)
      segment(c, x, 0, x, this.h, '#fff', 2.8)
      c.restore()
    } else {
      if (s.report?.fleet) {
        c.save()
        for (const crew of s.report.fleet.units) {
          if (crew.site == null) continue
          const color = ['#2548d6', '#077b71', '#bb4a20', '#6552ca', '#b12e72'][crew.team - 1]
          const [u, v] = this.xy(crew.point)
          const [a, b] = this.xy(crew.next)
          const dest = s.net.links[crew.site]
          const [m, n] = this.xy([dest.x, dest.y])
          c.setLineDash([4, 5])
          segment(c, u, v, m, n, color, 1.45)
          c.setLineDash([])
          const f = fade(phase * (s.report.steps > 18 ? 2.55 : 1))
          const x = u + (a - u) * f,
            y = v + (b - v) * f
          const dy = Math.hypot(x - m, y - n) < 23 ? -26 : 0
          if (dy) segment(c, x, y, x, y + dy, color, 1.6)
          circle(c, x, y + dy, 11, color, '#fff', 2.2)
          text(c, String.fromCharCode(64 + crew.team), x, y + dy, 11, '#fff', 800)
        }
        c.restore()
      }
      const e = s.net.links[index]
      const [x, y] = this.xy([e.x, e.y])
      this.line(c, e, '#fff', 9)
      this.line(c, e, '#7746f6', 5.8)
      this.pulse(c, x, y, '#7142f7', ts, 1.35)
      circle(c, x, y, 10.8, '#7341f6', '#fff', 2)
      const a = ts / 430
      segment(c, x, y, x + Math.cos(a) * 6, y + Math.sin(a) * 6, '#fff', 1.9)
      circle(c, x, y, 2, '#fff')
    }
  }
  render(time) {
    const c = this.c,
      s = this.s,
      ts = s.paused ? this.pauseTime || this.last : time
    c.clearRect(0, 0, this.w, this.h)
    c.lineCap = 'round'
    c.lineJoin = 'round'
    c.drawImage(this.static, 0, 0, this.w, this.h)
    this.hits = this.geoHits.slice()
    if (s.frame && s.pipes && this.z > 15.2) {
      c.lineDashOffset = -ts * 0.019
      c.globalAlpha = 0.86
      for (const e of this.traces) {
        c.lineDashOffset = (s.frame.series[1][e.i] < 0 ? 1 : -1) * ((ts * 0.016) % 24)
        this.line(c, e, '#fff', clamp((this.z - 14) * 0.4, 0.92, 1.6), [3, 21])
      }
      c.lineDashOffset = 0
      c.globalAlpha = 1
      for (const [x, y, p] of this.spouts) {
        this.pulse(c, x, y, '#0065fd', ts + 80 * x, 0.6)
        circle(c, x, y, clamp(Math.sqrt(p) * 17, 2.6, 6), '#176de7', '#ffffff', 1.35)
      }
    }
    c.drawImage(this.labels, 0, 0, this.w, this.h)
    if (s.highlight != null && s.net.links[s.highlight])
      this.line(c, s.net.links[s.highlight], '#7c40de', 6.5)
    if (this.highlight >= 0 && s.net.links[this.highlight])
      this.line(c, s.net.links[this.highlight], '#066adf', 6)
    if (this.scanning()) this.scan(c, ts)
    if (this.scanning() && s.report?.sweeps === 1) {
      for (const item of s.report.evidence || [])
        for (const i of item.pair || []) {
          const e = s.net.links[i]
          const [x, y] = this.xy([e.x, e.y])
          if (!this.visible(x, y)) continue
          circle(c, x, y, 5, '#e48016', '#fff', 1.65)
        }
    }
    for (const row of this.badges) {
      const { x, y, i, color } = row
      const e = s.net.links[i]
      this.line(c, e, '#fff', this.z > 15 ? 8 : 4)
      this.line(c, e, color, this.z > 15 ? 5 : 2.8)
      if (this.scanning() && s.report?.pending?.site === i) this.pulse(c, x, y, color, ts)
      if (s.frame && !s.drain && s.frame.series[2][i] > 0.02) {
        this.pulse(c, x, y, '#0b86f9', ts)
        const t = Math.min(22, 6 + s.frame.series[2][i] * 1.6)
        circle(c, x, y, t, '#34baf44a')
      }
    }
    // Counts use a double rim and multiplication sign, distinct from pin IDs.
    for (const hit of this.stacks) {
      const { x, y, pack } = hit
      const color = pack.fixed ? '#087f64' : '#d3422f'
      if (x !== pack.x || y !== pack.y) {
        segment(c, pack.x, pack.y, x, y, color, 2)
        circle(c, pack.x, pack.y, 4.6, color, '#fff', 1.6)
      }
    }
    for (const row of this.badges) {
      const { x, y, bx, by, label, color, focus, w, h, tag } = row
      if (focus) circle(c, x, y, 15, color + '32', color, 1.3)
      if (tag) segment(c, x, y, bx, by, color, 2.2)
      circle(c, x, y, focus ? 7.9 : 6.2, color, '#fff', 2.4)
      if (tag) {
        c.save()
        c.shadowColor = '#0a264a54'
        c.shadowBlur = 7
        c.shadowOffsetY = 2
        round(c, bx - w / 2, by - h / 2, w, h, h / 2, color, '#ffffffed')
        c.restore()
        text(c, label, bx, by, h === 24 ? 11 : 12.8, '#fff', 820)
      }
      this.hits.push(row)
    }
    if (this.drag?.moved) {
      const drag = this.drag
      if (drag.ok) {
        const [x, y] = this.xy(drag.next.point)
        this.line(c, s.net.links[drag.next.i], '#ffffff', 8)
        this.line(c, s.net.links[drag.next.i], '#007aff', 5)
        circle(c, x, y, 16, '#087af725', '#007aff', 1.7)
        circle(c, x, y, 8, '#007aff', '#fff', 2.5)
        const caption = s.net.links[drag.next.i].id
        const w = caption.length * 8 + 22
        round(c, x - w / 2, y - 54, w, 29, 15, '#0069d9', '#fff')
        text(c, caption, x, y - 40, 12.3, '#fff')
      } else {
        const { x, y } = drag
        circle(c, x, y, 13, '#e84435', '#fff', 2)
        segment(c, x - 6, y, x + 6, y, 'white', 2.5)
      }
    }
    if (s.inspection?.point) {
      const [x, y] = this.xy(s.inspection.point)
      circle(c, x, y, 8, '#fff8', '#002b53', 1.4)
      circle(c, x, y, 3, '#14304f', '#fff', 1.1)
    }
  }
}
