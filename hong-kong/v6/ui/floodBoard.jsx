import { createPortal } from 'react-dom'
import React, { useLayoutEffect, useState, useRef, useEffect } from 'react'
import {
  Glass,
  IconButton,
  Action,
  ChevronRight,
  Play,
  Pause,
  RotateCcw,
  Waves,
  ChartNoAxesCombined,
  Check,
  X,
  LocateFixed,
  LoaderCircle,
  LockKeyhole,
  PanelLeftClose,
  ArrowLeft,
  Undo2,
} from './glasskit'
import { Evidence, Metrics, Plans } from './citydialogs'
import { Evolution } from './evolution'
import { planName } from './citypanels'
import { listNumber as num, clamp, degrees, atDepth } from './citygeo'

function Timebar({ s, a }) {
  const { L, choice, reading: f, playing } = s
  const frames = choice.frames
  const minute = f.t
  const now = L('現在', 'Now')
  const max = Math.max(1, choice.metrics.wet, ...frames.map((q) => q.wet))
  const path = frames.map((q, i) => (i ? 'L' : 'M') + i * 10 + ' ' + (28 - (q.wet / max) * 22)).join(' ')
  const jump = (e) => {
    const rect = e.currentTarget.getBoundingClientRect()
    a.setTime(clamp(Math.round((30 * (e.clientX - rect.left)) / rect.width), 0, 30))
  }
  const move = (e) => {
    const step = { ArrowRight: 1, ArrowLeft: -1, Home: -30, End: 30, PageUp: 5, PageDown: -5 }[e.key]
    if (step) {
      e.preventDefault()
      a.setTime(clamp(minute + step, 0, 30))
    }
  }
  return (
    <Glass className="water-time" data-test="water-time">
      <button
        type="button"
        className="water-play"
        data-test="water-play"
        aria-label={playing ? L('暫停積水預測', 'Pause forecast') : L('播放積水預測', 'Play forecast')}
        onClick={() => a.patch({ playing: !playing, minute: !playing && minute === 30 ? 0 : minute })}
      >
        {playing ? (
          <Pause size={17} fill="currentColor" />
        ) : minute === 30 ? (
          <RotateCcw size={18} />
        ) : (
          <Play size={16} fill="currentColor" />
        )}
      </button>
      <div className="water-curve">
        <div
          role="group"
          aria-label={L('積水面積 · 拖動或按方向鍵', 'Wet area · Drag or use arrow keys')}
          className="water-plot"
          tabIndex={0}
          onKeyDown={move}
          onPointerDown={(e) => {
            e.currentTarget.setPointerCapture(e.pointerId)
            jump(e)
          }}
          onPointerMove={(e) => {
            if (e.currentTarget.hasPointerCapture(e.pointerId)) jump(e)
          }}
        >
          <svg aria-hidden="true" viewBox="0 0 300 31" preserveAspectRatio="none">
            <path d={path + ' L300 31 L0 31 Z'} fill="currentColor" fillOpacity=".15" />
            <path
              d={path}
              fill="none"
              stroke="currentColor"
              strokeWidth="1.85"
              vectorEffect="non-scaling-stroke"
            />
          </svg>
          <i style={{ left: (100 * minute) / 30 + '%' }} />
        </div>
        <div className="water-ticks">
          {[0, 5, 10, 15, 20, 25, 30].map((t) => (
            <button
              key={t}
              type="button"
              data-minute={t}
              style={{ left: (100 * t) / 30 + '%' }}
              aria-current={t === minute ? 'true' : undefined}
              onClick={() => a.setTime(t)}
            >
              {t ? '+' + t : now}
            </button>
          ))}
        </div>
      </div>
      <div className="water-when">
        <b>{minute ? '+' + minute + ' min' : now}</b>
        <span>{num(f.wet)} m²</span>
      </div>
    </Glass>
  )
}

function Overview({ s, a, inline, fold }) {
  const { L, choice, reading: f, outlook: o, done, pre, report: r, frame } = s
  const preview = s.phase === 'preview'
  const base = o.choices[0]
  const recommendation = o.recommended
  const diff = f.wet - base.frames[f.t].wet
  const partial = o.provisional || r.unknown > 0 || r.profile === 'sparse'
  const focus = () => {
    if (!frame?.wet.length) return
    const cells = frame.wet
    let idx = 0
    for (let n = 2; n < cells.length; n += 2) if (cells[n + 1] > cells[idx + 1]) idx = n
    const [x, y, width] = s.net.q.grid
    const pos = degrees([x + (cells[idx] % width) * 5, y - Math.floor(cells[idx] / width) * 5], s.net.q)
    inline.readPoint(pos)
    inline.focus(pos, 16.5)
    if (matchMedia('(max-width: 1100px)').matches) fold(true)
  }
  const spot = inline.probe && frame ? atDepth(inline.probe, frame, s.net.q) : null
  return (
    <>
      <div className="water-hero">
        <div className="row spread">
          <span>{L('全港積水面積', 'Wet area · Hong Kong')}</span>
          <strong>{f.t ? '+' + f.t + ' min' : L('現在', 'Now')}</strong>
        </div>
        <div className="water-value">
          {num(f.wet)} <small>m²</small>
        </div>
        {preview && (
          <small>
            {diff === 0
              ? L('與不處理相同', 'Same area as no action')
              : L('較不處理 ', 'vs no action ') + (diff > 0 ? '+' : '−') + num(Math.abs(diff)) + ' m²'}
          </small>
        )}
      </div>
      <div className="water-stats">
        {[
          [L('道路積水 ≥ 5 cm', 'Roads ≥ 5 cm'), num(f.road), 'm²'],
          [L('累計溢流', 'Total spill'), num(f.volume, 1), 'm³'],
          [L('溢流渠段', 'Spilling links'), num(f.flooding), ''],
          [L('最高水深', 'Max. depth'), num(f.depth, 1), 'cm'],
        ].map(([name, value, unit]) => (
          <div key={name}>
            <small>{name}</small>
            <b>
              {value} <em>{unit}</em>
            </b>
          </div>
        ))}
      </div>
      <div className="depth-key" title={L('顏色表示每格積水深度', 'Cell water depth')}>
        <span>1 cm</span>
        <i />
        <span>≥ 49 cm</span>
      </div>
      <div className="row spread water-probe">
        {spot != null ? (
          <button type="button" onClick={() => inline.readPoint(null)}>
            {L('此處水深', 'Here')} · {num(spot, 1)} cm <X size={13} />
          </button>
        ) : (
          <small>{L('點地圖查看水深', 'Tap map for depth')}</small>
        )}
        <button
          type="button"
          className="link"
          onClick={focus}
          disabled={!frame?.wet.length}
          data-test="water-deep"
        >
          <LocateFixed size={14} />
          {L('最深處', 'Deepest')}
        </button>
      </div>
      {partial && (
        <small className="warn">
          {L('量測有限，仍可能有未發現的堵塞。', 'Limited readings. Other faults may remain.')}
        </small>
      )}
      <div className="water-tools">
        <button type="button" data-test="water-details" onClick={() => a.open('metrics')}>
          {L('詳細數據', 'Details')}
        </button>
        {o.evolution && !done && (
          <button type="button" data-test="evolution" onClick={() => a.open('evolution')}>
            <ChartNoAxesCombined size={14} />
            {L('兩小時', '2 hours')}
          </button>
        )}
      </div>
      {done ? (
        <div className="water-advice" data-test="after-work">
          <div className="row spread">
            <b>{planName(s.verified.id, L)}</b>
            <b>{L('複查完成', 'Rechecked')}</b>
          </div>
          <small>
            {L('溢流量與預測相差 ', 'Spill difference ')}
            {num(s.verified.volumeError, 2)} m³
          </small>
          <small>
            {L('仍有異常', 'Still detected')} · {r.points.length}
            {r.status === 'uncertain' ? L(' · 證據不足', ' · Inconclusive') : ''}
          </small>
          {['located', 'partial'].includes(r.status) && (
            <Action
              data-test="follow"
              icon={RotateCcw}
              busy={s.busy}
              onClick={a.follow}
              label={L('處理剩餘堵塞', 'Treat remaining faults')}
            />
          )}
        </div>
      ) : recommendation ? (
        <div className="water-advice">
          <div className="row spread">
            <div>
              <small>{preview ? L('預覽中', 'Preview') : L('AI 建議', 'AI recommendation')}</small>
              <b>{!preview && o.decision?.monitor ? L('持續監測','Keep monitoring') : planName(preview ? choice.id : recommendation, L)}</b>
            </div>
            <button type="button" className="link" data-test="compare" onClick={() => a.open('plans')}>
              {L('比較', 'Compare')}
              <ChevronRight size={15} />
            </button>
          </div>
          {preview ? (
            <div className="water-actions">
              <IconButton
                label={L('返回原況', 'Back to baseline')}
                icon={Undo2}
                onClick={() => a.preview('wait')}
                disabled={s.busy}
              />
              {pre ? (
                <span data-test="locked-preview">
                  <LockKeyhole size={14} />
                  {L('揭曉後可執行', 'Apply after reveal')}
                </span>
              ) : (
                <Action
                  data-test="execute"
                  busy={s.busy}
                  label={s.busy ? L('重新計算', 'Recomputing') : L('執行並複查', 'Apply & recheck')}
                  icon={Check}
                  onClick={a.execute}
                />
              )}
            </div>
          ) : (
            <Action
              data-test={pre || o.decision?.monitor ? 'preview' : 'use-advice'}
              label={pre || o.decision?.monitor ? L('預覽疏通效果', 'Preview clearance') : L('執行建議並複查','Apply & recheck')}
              icon={Waves}
              busy={s.busy}
              onClick={pre || o.decision?.monitor ? () => a.preview() : a.applyNow}
            />
          )}
        </div>
      ) : (
        <small data-test="no-intervention">
          {L('尚無已確認的堵塞，暫不建議施工。', 'No confirmed blockage. No work proposed.')}
        </small>
      )}
      <small className="water-fine">
        {pre
          ? L('合成推演 · 揭曉前已封存', 'Synthetic · Sealed before reveal')
          : done
            ? L('已開封情境 · 合成複查', 'Opened case · Synthetic recheck')
            : L('合成推演 · 不作防洪預報', 'Synthetic · For demonstration only')}
      </small>
    </>
  )
}

export function FloodBoard({ s, a, inline }) {
  const { L, phase, frame, marked, dialog, reading, report, choice } = s
  const [folded, fold] = useState(() => matchMedia('(max-width:1100px), (max-height:560px)').matches)
  const scroll = useRef()
  const modeled = phase === 'preview' || phase === 'verified' || phase === 'review'
  useLayoutEffect(() => {
    inline.show({ frame, marked, modeled, phase, report })
  }, [frame, marked, modeled, phase, report])
  useLayoutEffect(() => {
    scroll.current?.scrollTo(0, 0)
  }, [dialog, phase])
  useEffect(() => {
    const key = (e) => {
      if (e.key !== 'Escape' || document.querySelector('dialog[open]')) return
      if (dialog) a.open('')
      else if (!folded && matchMedia('(max-width:1100px)').matches) fold(true)
      else if (!s.busy && !s.checking) a.reset()
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [dialog, folded, s.busy, s.checking])
  const label =
    {
      metrics: L('積水詳情', 'Flood details'),
      plans: L('疏通方案', 'Clearance plans'),
      evolution: L('局部兩小時推演', 'Local 2-hour outlook'),
      reset: L('結束推演？', 'End forecast?'),
    }[dialog] ||
    (s.done
      ? L('疏通複查', 'Recheck')
      : s.checking
        ? L('正在複查', 'Rechecking')
        : L('積水預測', 'Flood forecast'))
  const Content = { metrics: Metrics, plans: Plans, evolution: Evolution }[dialog]
  const close = () => {
    if (s.checking || (s.busy && phase === 'preview')) a.open('reset')
    else a.reset()
  }
  return (
    <div
      className="water-layer"
      data-phase={phase}
      data-test="water-layer"
      data-folded={folded ? 'yes' : 'no'}
    >
      {inline.evidence &&
        report?.history &&
        createPortal(
          <section className="water-body water-record" data-test="water-record">
            {s.done && <h4>{L('處理後複查', 'Post-treatment recheck')}</h4>}
            <Evidence s={s} a={a} />
          </section>,
          inline.evidence,
        )}
      {folded ? (
        <button
          type="button"
          className="frost water-chip"
          data-test="water-expand"
          aria-label={L('展開積水詳情', 'Open flood details')}
          aria-expanded="false"
          onClick={() => fold(false)}
        >
          <Waves size={15} />
          <span className="water-full">
            {s.checking
              ? L('複查中', 'Rechecking')
              : s.done
                ? L('複查完成', 'Rechecked')
                : L('積水詳情', 'Flood details')}{' '}
          </span>
          <span className="water-short">
            {s.checking ? L('複查中', 'Review') : L('詳情', 'Details')}
          </span>
          <ChevronRight size={14} />
        </button>
      ) : (
        <>
          <button
            type="button"
            tabIndex={-1}
            className="water-shade"
            aria-label={L('收起左側看板', 'Collapse left panel')}
            onClick={() => fold(true)}
          />
          <aside
            className="frost water-card"
            aria-label={label}
            data-test="water-card"
            data-section={dialog || 'overview'}
          >
            <div className="water-title">
              {dialog ? (
                <IconButton
                  data-test="water-back"
                  label={L('返回積水看板', 'Back to overview')}
                  icon={ArrowLeft}
                  onClick={() => a.open('')}
                />
              ) : (
                <Waves size={19} />
              )}
              <h2>{label}</h2>
              {!dialog && (
                <IconButton
                  data-test="water-fold"
                  label={L('收起詳情', 'Collapse details')}
                  icon={PanelLeftClose}
                  onClick={() => fold(true)}
                />
              )}
              <IconButton
                data-test="back-score"
                label={L('關閉積水預測', 'Close flood forecast')}
                icon={X}
                onClick={close}
              />
            </div>
            <div className="water-body" ref={scroll}>
              {dialog === 'reset' ? (
                <>
                  <p>
                    {L(
                      '關閉會中止這次複查。封存的結果會保留。',
                      'Closing stops this recheck and keeps the sealed result.',
                    )}
                  </p>
                  <Action label={L('繼續複查', 'Keep reviewing')} onClick={() => a.open('')} />
                  <Action alt label={L('結束', 'End')} onClick={a.reset} />
                </>
              ) : Content ? (
                <Content s={s} a={a} />
              ) : s.checking ? (
                <div className="water-check">
                  <p>{L('以處理後的新讀數重新診斷。', 'Diagnosing fresh readings after clearance.')}</p>
                  <b>
                    {L('檢查批次', 'Batches')} · {report.steps}　 {L('到場', 'Visits')} · {report.visits}
                  </b>
                  <Action
                    alt
                    icon={s.paused ? Play : Pause}
                    label={s.paused ? L('繼續', 'Resume') : L('暫停', 'Pause')}
                    onClick={() => a.toggle('paused')}
                  />
                </div>
              ) : choice && reading ? (
                <Overview {...{ s, a, inline, fold }} />
              ) : s.paused ? (
                <p className="warn">
                  {L(
                    '預測未能通過核對，請關閉再試。',
                    'Could not verify forecast. Close and try again.',
                  )}
                </p>
              ) : (
                <div role="status" className="row">
                  <LoaderCircle size={18} className="spin" />
                  {L('載入封存預測', 'Loading sealed forecast')}
                </div>
              )}
              {s.toast && (
                <p className="warn" role="status">
                  {s.toast.txt}
                </p>
              )}
            </div>
          </aside>
        </>
      )}
      {choice && reading && <Timebar s={s} a={a} />}
      {folded && !reading && (
        <span className="frost water-mini">
          {s.checking
            ? L('複查中', 'Rechecking')
            : s.paused
              ? L('請重新開啟', 'Retry')
              : L('載入預測', 'Loading forecast')}
        </span>
      )}
    </div>
  )
}
