import React, { useLayoutEffect, useEffect, useMemo, useRef, useState } from 'react'
import { Map as MapGL } from '/vendor/maplibre-gl.mjs'
import { ChevronLeft, ChevronRight, Maximize2, X } from 'lucide-react'
import { style, dataLayers } from './stylemap'
import {
  shortDistance,
  clamp,
  visibleLinks,
  markerPoint,
  unit,
  east,
  degrees,
  nameOf,
  listNumber,
} from './citygeo'

// The inset is a second view of the real local tiles. Both views use the
// same preloaded atlas, so panning it requests no location-dependent URL.
function lensStyle(night) {
  const map = style(night)
  map.sources.hk.tiles = ['tidemap://base/{z}/{x}/{y}']
  map.sources.hk.maxzoom = 13
  map.layers = map.layers.filter((l) => !dataLayers.includes(l.id))
  return map
}

function geometry(mesh, site) {
  const host = mesh.links[site.i]
  const center = site.point
  const span = Math.min(125, Math.max(14, host.l || 60))
  return { host, center, span }
}

function paint(map, canvas, s, layout) {
  if (!canvas?.clientWidth || !canvas.clientHeight) return
  const { mesh, site, night, frame } = s
  const w = canvas.clientWidth,
    h = canvas.clientHeight,
    r = Math.min(2, devicePixelRatio || 1)
  const c = canvas.getContext('2d')
  if (canvas.width !== Math.round(w * r) || canvas.height !== Math.round(h * r)) {
    canvas.width = Math.round(w * r)
    canvas.height = Math.round(h * r)
  }
  c.setTransform(r, 0, 0, r, 0, 0)
  c.clearRect(0, 0, w, h)
  const { center, host } = layout
  const merc = unit(center),
    scale = 512 * 2 ** map.getZoom(),
    tx = w / 2 - merc[0] * scale,
    ty = h / 2 - merc[1] * scale
  const mpp = (40075016.69 * Math.cos((center[1] * Math.PI) / 180)) / scale
  const radius = Math.hypot(w, h) * mpp * 0.55
  const px = (point) => {
    const [x, y] = unit(point)
    return [x * scale + tx, y * scale + ty]
  }
  const trace = (e) => {
    const p = e.merc
    c.moveTo(tx + scale * p[0], ty + scale * p[1])
    for (let k = 2; k < p.length; k += 2) c.lineTo(tx + scale * p[k], ty + scale * p[k + 1])
  }
  const stroke = (color, size) => {
    c.lineWidth = size
    c.strokeStyle = color
    c.stroke()
  }
  const ring = (x, y, radius, color, line, weight) => {
    c.beginPath()
    c.arc(x, y, radius, 0, Math.PI * 2)
    c.fillStyle = color
    c.fill()
    if (line) stroke(line, weight)
  }
  // Map the actual 5 m surface depths into the magnifier at the selected minute.
  if (frame?.wet?.length && mesh.mode === 'drain') {
    const [ox, oy, cols] = mesh.q.grid
    const [cx, cy] = east(center, mesh.q)
    const pad = radius + 8
    const side = Math.max(1.25, 5 / mpp + 0.6)
    const wet = frame.wet
    for (let k = 0; k < wet.length; k += 2) {
      const x = ox + 5 * (wet[k] % cols),
        y = oy - 5 * Math.floor(wet[k] / cols)
      if (Math.abs(x - cx) > pad || Math.abs(y - cy) > pad) continue
      const [u, v] = px(degrees([x, y], mesh.q))
      c.fillStyle = wet[k + 1] > 250 ? '#1c30bec9' : wet[k + 1] > 70 ? '#1559e5ad' : '#00b9ff7d'
      c.fillRect(u - side * 0.5, v - side * 0.5, side, side)
    }
  }
  c.lineJoin = 'round'
  c.lineCap = 'round'
  const pipes = visibleLinks(mesh, center, Math.min(1700, radius + 12), map.getZoom())
  c.beginPath()
  for (const e of pipes) if (e.i !== site.i) trace(e)
  stroke(night ? '#061524ad' : '#ffffffe5', 4)
  stroke(night ? '#47b9f6cf' : '#117ac4bc', 1.9)
  const color = site.fixed ? '#059268' : '#f03547'
  const [x, y] = px(site.point)
  c.beginPath()
  trace(host)
  stroke('#ffffffee', 8)
  stroke(color, 5)
  for (const i of [0, host.merc.length - 2])
    ring(tx + host.merc[i] * scale, ty + host.merc[i + 1] * scale, 3.3, color, '#ffffff', 1.5)
  c.shadowColor = '#0d1a4055'
  c.shadowBlur = 4
  ring(x, y, 12, color + '45', color + '99', 1.2)
  ring(x, y, 6, color, 'white', 2.5)
  c.shadowBlur = 0
  // Short scale and a registration mark, never a fixed "zoom multiplier".
  if (w > 150) {
    const unit =
      [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000]
        .filter((m) => m / mpp <= w * 0.22)
        .at(-1) || 1
    const width = unit / mpp
    c.beginPath()
    c.moveTo(12, h - 12)
    c.lineTo(12, h - 8)
    c.lineTo(12 + width, h - 8)
    c.lineTo(12 + width, h - 12)
    stroke('#fff', 3.5)
    stroke('#10283c', 1.5)
    c.font = 'bold 10px Manrope,system-ui,sans-serif'
    c.lineWidth = 3
    c.strokeStyle = 'white'
    c.fillStyle = '#10283c'
    c.strokeText(shortDistance(unit), 12, h - 16)
    c.fillText(shortDistance(unit), 12, h - 16)
  }
}

function DetailMap({ mesh, site, night, frame, layout }) {
  const container = useRef(),
    canvas = useRef(),
    controller = useRef(),
    latest = useRef()
  latest.current = { mesh, site, night, frame, layout }
  useLayoutEffect(() => {
    const root = container.current
    const map = new MapGL({
      container: root,
      style: lensStyle(night),
      center: layout.center,
      zoom: 17,
      maxZoom: 20.6,
      interactive: false,
      attributionControl: false,
      renderWorldCopies: false,
      fadeDuration: 0,
      canvasContextAttributes: { antialias: true },
    })
    let stopped = false
    const draw = (resize = false) => {
      if (stopped || !canvas.current) return
      const item = latest.current
      const { center, span } = item.layout
      if (resize) {
        map.resize()
        const mpp = Math.max(
          (span + 18) / Math.max(root.clientWidth, 60),
          15 / Math.max(root.clientHeight * 0.76, 46),
        )
        const z = clamp(
          Math.log2((40075016.69 * Math.cos((center[1] * Math.PI) / 180)) / (mpp * 512)),
          8.5,
          20.35,
        )
        map.jumpTo({ center, zoom: z })
      }
      paint(map, canvas.current, item, item.layout)
    }
    controller.current = draw
    const resize = new ResizeObserver(() => draw(true))
    resize.observe(root)
    map.on('load', () => draw(true))
    draw(true)
    return () => {
      stopped = true
      controller.current = null
      resize.disconnect()
      map.remove()
    }
  }, [night, mesh])
  useLayoutEffect(() => controller.current?.(true), [layout])
  useLayoutEffect(() => controller.current?.(false), [frame, site.fixed])
  return (
    <>
      <div className="lens-base" ref={container} />
      <canvas ref={canvas} aria-hidden="true" className="lens-ink" />
    </>
  )
}

// Place the card on the free side of the measured point. Re-evaluate when
// the score sheet, keyboard or map moves. Never pan away from the network.
function dock(root, map, card, wire, site, all, city) {
  const page = root.closest('main')
  const field = page.querySelector('.field') || page
  const box = field.getBoundingClientRect()
  const isMobile = page.clientWidth <= 800
  const pad = isMobile ? 12 : 20
  let left = pad,
    top = isMobile ? 68 : 84,
    right = box.width - pad,
    bottom = box.height - (isMobile ? 12 : 42)
  const blocked = []
  const avoid = page.querySelectorAll(
    '.water-card,.water-time,.water-chip,.map-buttons,.map-tools,.legend,.map-name,.map-foot,.controls,.info-glass,.city-time,.stage-label,header,.dock',
  )
  for (const el of avoid) {
    const b = el.getBoundingClientRect()
    if (!b.width || !b.height) continue
    if (city && el.matches('.controls,.info-glass') && b.width > box.width * 0.6)
      bottom = Math.min(bottom, b.top - 9)
    else if (city && el.matches('.controls,.info-glass') && b.left < box.width * 0.33)
      left = Math.max(left, b.right + 10)
    if (el.matches('header')) top = Math.max(top, b.bottom + 8)
    if (el.matches('.city-time') && b.width > box.width * 0.6) bottom = Math.min(bottom, b.top - 10)
    blocked.push([b.left - 5, b.top - 5, b.right + 5, b.bottom + 5])
  }
  root.dataset.size = box.width < 630 || bottom - top < 305 || right - left < 480 ? 'compact' : 'large'
  const drawer = page.querySelector('.water-card')
  if (drawer?.offsetWidth && box.width - drawer.offsetWidth < 675) root.dataset.size = 'compact'
  const w = card.offsetWidth,
    h = card.offsetHeight
  if (bottom - top < h) bottom = top + h
  if (right - left < w) left = pad
  const p = map.project(site.point)
  const x = p.x,
    y = p.y
  const pins = all.map((r) => map.project(r.point))
  const gutter = isMobile ? 37 : 77
  const candidates = [
    [x + gutter, y - h * 0.65],
    [x - gutter - w, y - h * 0.65],
    [x + gutter, y - h + 8],
    [x - gutter - w, y - h + 8],
    [x + gutter, y - 8],
    [x - gutter - w, y - 8],
    [x - w * 0.5, y - gutter - h],
    [x - w * 0.5, y + gutter],
    [right - w, top],
    [left, top],
    [right - w, bottom - h],
    [left, bottom - h],
    [right - w, y - h * 0.5],
    [left, y - h * 0.5],
  ]
  let best = Infinity,
    coord
  for (const [cx, cy] of candidates) {
    const px = Math.round(clamp(cx, left, right - w)),
      py = Math.round(clamp(cy, top, bottom - h))
    const dx = Math.max(px - x, x - px - w, 0),
      dy = Math.max(py - y, y - py - h, 0)
    const range = Math.hypot(dx, dy)
    let loss = Math.abs(range - gutter) * 0.65 + 0.22 * Math.hypot(cx - px, cy - py)
    if (range < 33) loss += 50000
    for (const at of pins)
      if (at.x > px - 24 && at.x < px + w + 24 && at.y > py - 26 && at.y < py + h + 26) loss += 1450
    for (const [a, b, c, d] of blocked) {
      const overlap =
        Math.max(0, Math.min(px + w, c) - Math.max(px, a)) *
        Math.max(0, Math.min(py + h, d) - Math.max(py, b))
      if (overlap) loss += 3000 + overlap
    }
    if (loss < best) {
      best = loss
      coord = [px, py]
    }
  }
  const [a, b] = coord
  card.style.left = a + 'px'
  card.style.top = b + 'px'
  const u = clamp(x, a + 17, a + w - 17),
    v = clamp(y, b + 16, b + h - 16)
  const len = Math.hypot(x - u, y - v) || 1
  const hide = x < 0 || y < top - 12 || x > box.width || y > bottom + 8 || len < 36
  wire.style.display = hide ? 'none' : 'block'
  if (!hide) {
    const headX = x + ((u - x) * 22) / len,
      headY = y + ((v - y) * 22) / len
    const path = 'M' + headX + ',' + headY + ' L' + u + ',' + v
    for (const line of wire.querySelectorAll('path')) line.setAttribute('d', path)
    wire.querySelector('circle').setAttribute('cx', headX)
    wire.querySelector('circle').setAttribute('cy', headY)
  }
}

export function FaultLens({
  mesh,
  main,
  records,
  selected,
  anchor,
  center,
  frame,
  phase,
  night,
  en,
  city = false,
}) {
  // This component deliberately has no access to draft pins or ground truth.
  const options = (records || [])
    .filter((r) => r.visits > 0 && r.positive && r.point && Number.isInteger(r.i) && mesh?.links[r.i])
    .map((r) => ({ ...r, point: markerPoint(mesh, r.i, r.point) }))
  const [manual, pick] = useState(null)
  const [closed, hide] = useState(false)
  const ids = options.map((s) => s.i).join(',')
  const seen = useRef([])
  const root = useRef(),
    card = useRef(),
    wire = useRef()
  const site =
    options.find((r) => r.i === manual) || options.find((r) => r.i === selected) || options.at(-1)
  const index = options.indexOf(site)
  const layout = useMemo(
    () => site && geometry(mesh, site),
    [mesh, site?.i, site?.point[0], site?.point[1]],
  )
  const L = (zh, eng) => (en ? eng : zh)
  useLayoutEffect(() => {
    const more = options.filter((o) => !seen.current.includes(o.i))
    seen.current = options.map((o) => o.i)
    if (more.length) {
      pick(more.at(-1).i)
      hide(false)
    }
  }, [ids])
  useEffect(() => {
    if (selected != null && options.some((x) => x.i === selected)) {
      pick(selected)
      hide(false)
    }
  }, [selected, anchor])
  useLayoutEffect(() => {
    if (!root.current || closed || !site || !main.current?.map) return
    const map = main.current.map
    const el = root.current
    const page = el.closest('main')
    const update = () => {
      if (card.current && wire.current) dock(el, map, card.current, wire.current, site, options, city)
    }
    let ticket
    const schedule = () => {
      if (!ticket)
        ticket = requestAnimationFrame(() => {
          ticket = 0
          update()
        })
    }
    const ro = new ResizeObserver(schedule)
    for (const item of [
      page,
      el,
      card.current,
      ...page.querySelectorAll(
        '.water-card,.water-time,.dock,.field,.controls,.city-time,.info-glass,.map-name',
      ),
    ])
      ro.observe(item)
    map.on('move', schedule)
    map.on('idle', schedule)
    update()
    return () => {
      cancelAnimationFrame(ticket)
      ro.disconnect()
      map.off('move', schedule)
      map.off('idle', schedule)
    }
  }, [layout, phase, ids, closed, !!frame])
  if (!site || closed || !mesh) return null
  const next = (delta) => {
    const item = options[(index + delta + options.length) % options.length]
    pick(item.i)
    const p = main.current.map.project(item.point)
    const clip = root.current.closest('main').querySelector('.field') || root.current
    if (p.x < 16 || p.x > clip.clientWidth - 16 || p.y < 69 || p.y > clip.clientHeight - 22) center(item)
  }
  const drain = mesh.mode === 'drain'
  const { host } = layout
  const street = nameOf(host.name, en) || nameOf(mesh.q.districts[host.region]?.name, en) || host.id
  const value = listNumber(site.mu, 1) + '%'
  const amount = frame?.series?.[2]?.[site.i]
  const observation =
    amount == null
      ? 'Ø ' + listNumber(host.d) + ' mm'
      : (drain ? L('溢流 ', 'Spill ') : L('漏水 ', 'Leak ')) +
        listNumber(amount * (drain ? 1000 : 1), 2) +
        ' L/s'
  const name = site.fixed
    ? frame?.key === 'verified'
      ? L('已處理', 'Treated')
      : L('預覽', 'Preview')
    : drain
      ? L('堵塞', 'Blocked')
      : L('漏水', 'Leak')
  return (
    <div className="fault-lens" ref={root} data-size="large" data-test="lens" data-host={host.id}>
      <svg ref={wire} className="lens-wire" aria-hidden="true">
        <path fill="none" stroke="white" strokeWidth="4" opacity=".85" />
        <path fill="none" stroke="#1972c5" strokeWidth="1.6" />
        <circle r="3.5" fill="#1972c5" stroke="white" strokeWidth="1.5" />
      </svg>
      <aside ref={card} className="frost lens-card" aria-label={L('異常管段放大圖', 'Fault close-up')}>
        <button
          type="button"
          className="lens-window"
          onClick={() => center(site)}
          title={L('在主圖定位', 'Locate on map')}
          aria-label={L('在主圖定位', 'Locate on map')}
        >
          <DetailMap {...{ mesh, site, night, frame, layout }} />
          <span className={'lens-severity' + (site.fixed ? ' fixed' : '')}>
            {name} {value}
          </span>
          <span className="lens-inspect">
            <Maximize2 size={13} />
          </span>
        </button>
        <div className="lens-notes">
          <div aria-live="polite" className="lens-id">
            <b title={street}>{street}</b>
            <small>
              {host.id} <span>· {observation}</span>
            </small>
          </div>
          <nav aria-label={L('切換放大位置', 'Switch close-up')}>
            {options.length > 1 && (
              <>
                <button
                  type="button"
                  data-test="lens-prev"
                  onClick={() => next(-1)}
                  aria-label={L('上一個異常點', 'Previous fault')}
                >
                  <ChevronLeft size={16} />
                </button>
                <span>
                  {index + 1} / {options.length}
                </span>
                <button
                  type="button"
                  data-test="lens-next"
                  onClick={() => next(1)}
                  aria-label={L('下一個異常點', 'Next fault')}
                >
                  <ChevronRight size={16} />
                </button>
              </>
            )}
            <button
              type="button"
              data-test="lens-close"
              onClick={() => hide(true)}
              aria-label={L('關閉放大圖', 'Close magnifier')}
            >
              <X size={16} />
            </button>
          </nav>
        </div>
      </aside>
    </div>
  )
}
