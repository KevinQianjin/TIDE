import React, { useState, useRef, useEffect, useLayoutEffect } from 'react'
import { WifiOff, ChevronLeft, ChevronRight, X, Eye, EyeOff, LocateFixed } from 'lucide-react'
import { stationGroups } from './stationMap'
import { markerPoint, nameOf } from './citygeo'

export function StationLayer({ data, root, en, gaps, visible, toggle, selection, select, water }) {
  const L = (a, b) => (en ? b : a)
  const format = (v) => v.toLocaleString('en-US')
  const [marks, setMarks] = useState([])
  const panel = useRef()
  const layer = useRef()
  const current = selection?.row
  const move = (row, i = row.links[0]) => select({ row, link: i })
  // Wait until the station card has replaced the compact counter. Its real
  // position depends on the language, forecast tools and available map area.
  useLayoutEffect(() => {
    if (!selection || !panel.current) return
    const state = root.current
    state.overview = false
    const field = panel.current.closest('.field').getBoundingClientRect()
    const card = panel.current.getBoundingClientRect()
    const rect = state.map.getContainer().getBoundingClientRect()
    const offset = state.off()
    if (field.width < 650 && field.height - card.bottom > 38) {
      const base = field.bottom - (water ? 67 : 8)
      const y = (card.bottom + Math.max(base, card.bottom + 30)) / 2
      offset[1] = y - (rect.top + rect.height / 2)
      offset[0] = field.left + field.width * 0.44 - (rect.left + rect.width / 2)
    } else if (!water) offset[0] += 55
    const zoom = Math.max(17.3, state.map.getZoom())
    state.map.easeTo({
      center: markerPoint(data.mesh, selection.link),
      zoom,
      pitch: state.pitch(zoom),
      offset,
      duration: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 440,
      retainPadding: false,
    })
  }, [selection])
  const choose = ({ count, row }) => {
    const state = root.current
    const z = state.map.getZoom()
    if (count === 1 || z >= 17) return move(row)
    select(null)
    state.overview = false
    state.map.easeTo({
      center: row.pt,
      zoom: Math.min(17.5, z + Math.min(4, 1.65 + Math.log10(count))),
      pitch: state.pitch(z + 2.6),
      offset: state.off(),
      duration: 460,
      retainPadding: false,
    })
  }
  const shift = (d) => move(gaps.list[(current.order + d + gaps.list.length) % gaps.list.length])
  useEffect(() => {
    if (!current) return
    const onKey = (e) => {
      if (e.key === 'Escape' && !document.querySelector('dialog[open]')) select(null)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [current])
  useEffect(() => {
    const state = root.current
    if (!visible || !state.map) {
      setMarks([])
      return
    }
    const box = layer.current.closest('.field')
    const stage = box.closest('.stage')
    let raf,
      key = ''
    const place = () => {
      if (!state.stationFrame || state.map.isMoving() || !layer.current) return
      const { frame, pins, target } = state.stationFrame
      const r = box.getBoundingClientRect()
      const rect = {
        top: Math.max(56, r.top),
        left: r.left + 2,
        right: r.right - 2,
        bottom: r.bottom - 5,
      }
      const blocks = pins.map(({ xy: [x, y] }) => [x - 23, y - 23, x + 23, y + 23])
      for (const el of stage.querySelectorAll(
        '.map-tools,.map-name,.brand,.pref,.station-controls,.legend,.lens-card,.water-card,.water-time,.water-chip,.map-credit',
      )) {
        if (getComputedStyle(el).visibility === 'hidden') continue
        const b = el.getBoundingClientRect()
        if (b.width && b.height) blocks.push([b.left - 4, b.top - 4, b.right + 4, b.bottom + 4])
      }
      const id = [
        frame.camera,
        rect.right,
        rect.bottom,
        ...(target?.xy || []),
        ...blocks.flat().map(Math.round),
      ].join(',')
      if (key === id) return
      key = id
      layer.current.hidden = false
      const focus = current && target ? stationGroups({ list: [target] }, frame, rect, blocks, null) : []
      if (focus.length) {
        const mark = focus[0]
        mark.active = true
        blocks.push([mark.x - 21, mark.y - 21, mark.x + 21, mark.y + 21])
      }
      setMarks([...focus, ...stationGroups(gaps, frame, rect, blocks, current)])
    }
    const refresh = () => {
      cancelAnimationFrame(raf)
      raf = requestAnimationFrame(place)
    }
    const hide = () => {
      key = ''
      if (layer.current) layer.current.hidden = true
    }
    state.placeStations = refresh
    state.map.on('movestart', hide)
    state.map.on('moveend', refresh)
    const settled = () => {
      key = ''
      refresh()
    }
    state.map.on('idle', settled)
    const observer = new ResizeObserver(refresh)
    observer.observe(box)
    observer.observe(panel.current)
    state.draw()
    return () => {
      cancelAnimationFrame(raf)
      state.placeStations = null
      observer.disconnect()
      state.map.off('movestart', hide)
      state.map.off('moveend', refresh)
      state.map.off('idle', settled)
    }
  }, [gaps, visible, selection, en, water])
  const count = format(gaps.list.length)
  const label = L(
    count + ' 個測站未回應',
    count + (gaps.list.length === 1 ? ' station did not respond' : ' stations did not respond'),
  )
  const line = current && data.mesh.links[selection.link]
  const place = line && (nameOf(line.name, en) || nameOf(data.q.districts[line.region].name, en))
  return (
    <>
      <div
        ref={layer}
        className="station-symbols"
        aria-label={L('未回應測站位置', 'Unresponsive stations')}
      >
        {visible && (
          <svg width="100%" height="100%" className="station-leaders" aria-hidden="true">
            {marks
              .filter((m) => m.origin)
              .map((m) => (
                <g key={m.row.id}>
                  <path
                    d={'M' + m.origin.join(' ') + 'L' + m.x + ' ' + m.y}
                    fill="none"
                    stroke="white"
                    strokeWidth={2.5}
                  />
                  <path
                    d={'M' + m.origin.join(' ') + 'L' + m.x + ' ' + m.y}
                    fill="none"
                    stroke="#344962"
                    strokeWidth={1.25}
                  />
                  <circle cx={m.origin[0]} cy={m.origin[1]} r="2.5" stroke="white" fill="#344962" />
                </g>
              ))}
          </svg>
        )}
        {visible &&
          marks.map((m) => {
            const group = m.count > 1
            const text = group
              ? L(
                  '放大此區 · ' + format(m.count) + ' 站未回應',
                  'Zoom to ' + format(m.count) + ' unresponsive stations',
                )
              : L('測站 ' + (m.row.id + 1) + ' 未回應', 'Station ' + (m.row.id + 1) + ' did not respond')
            if (m.active)
              return (
                <span
                  key={m.row.id}
                  role="img"
                  aria-label={text}
                  data-test="offline-selected"
                  data-id={m.row.id}
                  className="station-symbol active"
                  style={{ left: m.x, top: m.y }}
                >
                  <WifiOff size={16} strokeWidth={2.4} aria-hidden="true" />
                </span>
              )
            return (
              <button
                key={m.row.id}
                className={'station-symbol' + (group ? ' many' : '')}
                data-test={group ? 'offline-cluster' : 'offline-station'}
                data-id={m.row.id}
                data-count={m.count}
                style={{ left: m.x, top: m.y }}
                aria-label={text}
                title={text}
                onClick={() => choose(m)}
              >
                <WifiOff size={group ? 12 : 14} strokeWidth={2.4} aria-hidden="true" />
                {group ? format(m.count) : null}
              </button>
            )
          })}
      </div>
      <div className="station-controls frost" ref={panel}>
        {current && visible ? (
          <div
            className="station-detail"
            data-test="offline-card"
            data-id={current.id}
            data-link={selection.link}
          >
            <div className="station-head">
              <WifiOff size={15} />
              <b>{L('測站 ' + (current.id + 1) + ' · 未回應', 'No reply · #' + (current.id + 1))}</b>
              <button
                aria-label={L('關閉測站資料', 'Close station details')}
                data-test="offline-close"
                onClick={() => select(null)}
              >
                <X size={16} />
              </button>
            </div>
            <div className="station-route">
              {current.links.map((i) => (
                <button
                  key={i}
                  data-test="offline-route"
                  data-id={i}
                  aria-pressed={i === selection.link}
                  onClick={() => move(current, i)}
                >
                  <LocateFixed size={12} />
                  {data.mesh.links[i].id}
                </button>
              ))}
            </div>
            <div className="station-address">
              <span title={place}>{place}</span>
              {gaps.list.length > 1 && (
                <>
                  <button
                    onClick={() => shift(-1)}
                    aria-label={L('上一個未回應測站', 'Previous unresponsive station')}
                  >
                    <ChevronLeft size={16} />
                  </button>
                  <button
                    onClick={() => shift(1)}
                    aria-label={L('下一個未回應測站', 'Next unresponsive station')}
                  >
                    <ChevronRight size={16} />
                  </button>
                </>
              )}
            </div>
            <small>
              {L(
                '虛擬測站 · 虛線管段缺少初查讀數',
                'Virtual station · Dashed links lack initial readings',
              )}
            </small>
          </div>
        ) : (
          <button
            className="station-toggle"
            data-test="offline-toggle"
            data-missing={gaps.list.length}
            data-links={gaps.missing}
            aria-pressed={visible}
            title={label + ' · ' + format(gaps.missing) + L(' 段沒有讀數', ' links without readings')}
            aria-label={
              label +
              ' · ' +
              (visible ? L('隱藏位置', 'Hide locations') : L('標出位置', 'Show locations'))
            }
            onClick={toggle}
          >
            <WifiOff size={15} />
            <span>
              {L('未回應', 'No reply')} <b>{count}</b>
            </span>
            {visible ? <Eye size={14} /> : <EyeOff size={14} />}
          </button>
        )}
      </div>
    </>
  )
}
