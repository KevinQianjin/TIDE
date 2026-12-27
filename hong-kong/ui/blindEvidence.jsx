import React, { useEffect, useState, useMemo } from 'react'
import {
  FastForward,
  ChevronRight,
  ArrowRight,
  Play,
  Pause,
  RotateCcw,
  LocateFixed,
  Radio,
  ArrowLeft,
  ScanLine,
} from 'lucide-react'
import { Investigation, Pace } from './sixDesk'
import { IconButton, Quantity } from './glasskit'
import { dual, pct, fmt, level, Counts, Stability } from './blindShared'
import { siteName, stagePt } from './blindMap'
import { ModelEvidence } from './modelEvidence'
export function purpose(why, en) {
  const L = dual(en)
  return (
    {
      survey: L('全港初查', 'Network survey'),
      telemetry: L('補取水力讀數', 'Hydraulic survey'),
      mobile: L('流動查證', 'Mobile inspection'),
      reverse: L('反向量測', 'Reverse scan'),
      gate: L('分離相鄰訊號', 'Isolate paired signals'),
      hydraulic: L('讀取在線感測器', 'Read online sensors'),
      stability: L('變化檢測', 'Change test'),
      confirm: L('到場確認', 'Confirm on site'),
      control: L('鄰段對照', 'Check the neighbour'),
      repeat: L('再次量測', 'Repeat reading'),
      resolve: L('縮小範圍', 'Resolve ambiguity'),
      audit: L('低風險抽查', 'Low-risk audit'),
    }[why] || L('核實讀數', 'Verify reading')
  )
}
function whyHere(c, sparse, en) {
  const L = dual(en)
  if (c.pulse)
    return L(
      '雜訊較強，向訊號有分歧的測站再取一組獨立讀數。這次複測另計費用。',
      'High dispersion warrants a fresh, paid pulse at stations with conflicting signals.',
    )
  const reason = {
    telemetry: L(
      '只向已回應的測站收集三個時段的流量和壓力或水位變化。',
      'Read flow and pressure or depth changes over three epochs at responding stations.',
    ),
    mobile: L(
      '初查未收到此管段的讀數。鄰近測站有未解釋的變化，需獨立到場確認。',
      'The first scan missed this link. Changes at nearby stations warrant an independent visit.',
    ),
    survey: L(
      '先向全港測站請求訊號，再決定到場位置。',
      'Request readings from the network before selecting sites.',
    ),
    reverse: L(
      '複查高風險、訊號未明和抽查站，以左右互換的脈衝辨別兩段管道。',
      'Reverse the pulse for risky, ambiguous and control pairs to separate the two pipes.',
    ),
    gate: L(
      '調節測站的閥門，分辨相鄰兩段管道的訊號。',
      'Change the gate setting to separate signals from neighbouring pipes.',
    ),
    hydraulic: L(
      '根據已連線測站的三個時段讀數，排列可能位置。',
      'Use three epochs of connected sensor data to rank candidate locations.',
    ),
    stability: L(
      '在相同站點重測，檢查訊號變化有否超出量測噪聲。',
      'Repeat the same stations to test whether the change exceeds measurement noise.',
    ),
    confirm: L(
      '此處已有異常訊號，需要獨立到場讀數才能確認。',
      'An anomaly needs independent local evidence before it can be confirmed.',
    ),
    control: L(
      '核實相鄰管段，檢查會否遺漏另一處微弱異常。',
      'Check the other segment for a second, weaker fault.',
    ),
    repeat: L(
      '證據尚不一致，需取得獨立讀數。',
      'Measurements are not conclusive. Take an independent reading.',
    ),
    audit: L('從低風險區抽查，避免只追查高分位置。', 'Sample a low-ranked location as a control.'),
    resolve: sparse
      ? L(
          '水力殘差與管網關係提示此處值得核實；排名不代表故障機率。',
          'Hydraulic residuals and the network rank this site for a local test. Rank is not a probability.',
        )
      : L(
          '此處仍有多個可能，量測有助縮小範圍。',
          'A local test can distinguish remaining possibilities.',
        ),
  }[c.purpose]
  return reason
}
function clock(sec) {
  return (
    String(Math.floor(sec / 60)).padStart(2, '0') + ':' + String(Math.floor(sec % 60)).padStart(2, '0')
  )
}
function reading(r, sparse, drain, en) {
  const L = dual(en)
  if (!r.valid)
    return (
      <p className="warn">
        {L(
          '未收到有效讀數，此步沒有計作檢查。',
          'No valid observation. This step did not count as an inspection.',
        )}
      </p>
    )
  if ([-4,-6,-7].includes(r.site)) {
    const a = r.sample
    return (
      <>
        <small>
          {L('樣本測站', 'Sample sensor')} #{a[0] + 1} ·{' '}
          {L('水頭差與流量差', 'Head and flow differences')}
        </small>
        <div className="samples">
          {[0, 1, 2].map((i) => (
            <div key={i}>
              <small>
                {
                  (r.site === -7
                    ? drain ? ['60 s', '180 s', '300 s'] : [L('高壓','High'), L('低壓','Low'), L('基準','Base')]
                    : drain
                    ? ['60 s', '180 s', '360 s']
                    : r.site === -6
                      ? [L('低壓', 'Low'), L('基準', 'Base'), L('高壓', 'High')]
                      : ['0 min', '15 min', '30 min'])[Math.max(0, i - a[1])]
                }
                {i > 0 && i <= a[1] ? L(' · 重複', ' · Copy') : ''}
              </small>
              <b>{a[3 + 2 * i]} mm</b>
              <b>{a[4 + 2 * i] / 1000} L/s</b>
            </div>
          ))}
        </div>
      </>
    )
  }
  const unit = sparse ? 'L/s' : 'mm'
  const ticks = r.criteria?.clock === 4 ? ['8 s','9 s','10 s'] : sparse && !drain ? ['16 m', '25 m', '36 m'] : ['3 s', '6 s', '10 s']
  const a = r.sample.slice(0, 3)
  const site = Array.isArray(r.sampleStations?.[0]) ? r.sampleStations[0][0] : r.sampleStations?.[0]
  return (
    <>
      {site != null && (
        <small>
          {L('批次首站樣本', 'Batch sample')} #{site} ·{' '}
          {fmt(r.criteria.stations || r.result.last?.stations)} {L('站', 'stations')}
        </small>
      )}
      <div className="samples">
        {a.map((k, j) => (
          <div key={j}>
            <small>{ticks[j]}</small>
            <b>
              {fmt(k / (sparse ? 1e6 : 10))} {unit}
            </b>
          </div>
        ))}
      </div>
      {r.site >= 0 && (
        <small>
          {L('回波', 'Echo')} ·{' '}
          {r.sample
            .slice(3, 7)
            .map((x) => x / 10)
            .join(' / ')}{' '}
          ms
        </small>
      )}
      {r.site >= 0 && drain && (
        <small>
          {L('雨量', 'Rain')} ·{' '}
          {r.sample
            .slice(7, 10)
            .map((x) => x / 10)
            .join(' / ')}{' '}
          mm/h
        </small>
      )}
      {r.site < 0 && (
        <small>
          {L('所有測站原值保留於驗證包。', 'All raw station readings are retained in the export.')}
        </small>
      )}
    </>
  )
}
export function Evidence({ s, en, data, go, showAll = false, waterSlot }) {
  const L = dual(en),
    drain = s.common.mode === 'drain',
    sparse = s.common.hardware === 'sparse'
  const rows = s.trail || []
  const [at, choose] = useState(null)
  const j = at === null ? rows.length - 1 : Math.min(at, rows.length - 1),
    r = rows[j]
  if (!r) return null
  const c = r.criteria
  const chooseStep = (i) => {
    choose(i)
    if (data && rows[i]?.site >= 0) go({ i: rows[i].site })
  }
  return (
    <details
      className="line evidence"
      data-test={waterSlot ? 'water-evidence' : undefined}
      open={showAll || undefined}
    >
      <summary>
        <ScanLine size={16} />
        {waterSlot ? L('檢查證據', 'Inspection evidence') : L('證據紀錄', 'Evidence trail')} ·{' '}
        {rows.length}
      </summary>
      <div className="sub">
        <div className="row spread">
          <IconButton
            icon={ArrowLeft}
            size={16}
            label={L('上一步', 'Previous step')}
            disabled={j <= 0}
            onClick={() => chooseStep(j - 1)}
          />
          <select
            aria-label={L('選擇量測', 'Choose observation')}
            value={at === null ? 'latest' : j}
            onChange={(e) => (e.target.value === 'latest' ? choose(null) : chooseStep(+e.target.value))}
          >
            <option value="latest">
              {L('最新', 'Latest')} · {rows.length}
            </option>
            {rows.map((k, i) => (
              <option key={i} value={i}>
                {i + 1} · {purpose(k.reason, en)} {data?.mesh.links[k.site]?.id || ''}
              </option>
            ))}
          </select>
          <IconButton
            icon={ArrowRight}
            size={16}
            label={L('下一步', 'Next step')}
            disabled={j === rows.length - 1}
            onClick={() => chooseStep(j + 1)}
          />
        </div>
        <div className="row spread">
          <b>{purpose(r.reason, en)}</b>
          <small>+{clock(Math.max(0, r.at - s.start) / 1000)}</small>
        </div>
        {r.site >= 0 && (
          <button className="link" onClick={() => go({ i: r.site })}>
            <LocateFixed size={15} />
            {siteName(data, r.site, en)} · {data?.mesh.links[r.site]?.id}
          </button>
        )}
        <p>{whyHere(c, sparse, en)}</p>
        <ModelEvidence
          selection={r.result.selection}
          en={en}
          detail
          current={
            j === rows.length - 1 && (s.state === 'running' || s.state === 'checkpoint') && !showAll
          }
        />
        {r.site >= 0 && (
          <small>
            {L('隊伍', 'Team')} {c.team} · {L('預計抵達', 'ETA')} {fmt(c.eta)} min
            {c.purpose === 'mobile'
              ? ' · ' + L('獨立到場量測', 'Independent local measurement')
              : c.rankScore != null
                ? ' · ' + L('排序分數 ', 'Rank ') + fmt(c.rankScore)
                : ' · ' + L('資訊增益 ', 'Information gain ') + fmt(c.gain)}
          </small>
        )}
        {reading(r, sparse, drain, en)}
        {r.before != null && (
          <div className="row spread">
            <span>{L('異常機率', 'Fault probability')}</span>
            <b>
              {pct(r.before)} → {r.valid ? pct(r.after) : '—'}
            </b>
          </div>
        )}
        {r.result.omitted != null &&
          !['survey', 'waiting'].includes(r.result.status) &&
          r.site !== -1 && (
            <div className="row spread">
              <span>{L('整體漏檢風險估計', 'Estimated omission risk')}</span>
              <b>{pct(r.result.omitted)}</b>
            </div>
          )}
        {(sparse || r.result.unknown > 0) && (
          <small>
            {L('未觀測範圍沒有全網機率。', 'No network-wide probability for unobserved links.')}
          </small>
        )}
        <div className="row spread">
          <small>
            {fmt(r.inputs)} {L('個數值', 'values')}
          </small>
          <small>
            +{fmt(r.deltaSeconds)} s · +{fmt(r.deltaCost)} {L('成本單位', 'cost units')}
          </small>
        </div>
        <small>
          {L('下步', 'Next')} ·{' '}
          {r.result.pending ? purpose(r.result.pending.purpose, en) : L('停止檢查', 'Stop')}
        </small>
      </div>
      {waterSlot && <div className="evidence-slot" ref={waterSlot} />}
    </details>
  )
}
export function KeyLegend({ en, closed }) {
  const names = closed
    ? en
      ? ['Hit', 'Miss', 'False alarm']
      : ['命中', '漏檢', '誤報']
    : en
      ? ['Unseen', 'Measured', 'Review', 'High risk', 'Confirmed', 'Testing']
      : ['未觀測', '已量測', '可疑', '高風險', '已確認', '檢查中']
  return (
    <div className="legend">
      {names.map((n, j) => (
        <span key={n}>
          <i
            style={{
              background: (closed
                ? ['#08a477', '#e14255', '#eb8623']
                : ['#83929d', '#108bf2', '#ecb300', '#f4761c', '#ec3c50', '#9254eb'])[j],
            }}
          />
          {n}
        </span>
      ))}
    </div>
  )
}
export function Knowledge({ s, en, data, go }) {
  const r = s.report,
    L = dual(en)
  const p = r?.pending
  const reason = p?.purpose
  const list = (r?.evidence || []).filter((e) => e.positive && e.visits)
  const active = s.state === 'running' || s.state === 'checkpoint'
  const latest = s.trail?.at(-1)
  if (active && r?.selection?.generation === 6)
    return <Investigation {...{s, en, data, go}} title={p ? purpose(reason, en) : L('完成量測','Readings complete')} name={p?.site>=0 && data ? siteName(data,p.site,en) : ''} />
  return (
    <div className="knowledge">
      <div className="head">
        {active && s.state !== 'checkpoint' && !s.paused ? (
          <span className="spin" />
        ) : (
          <Radio size={21} />
        )}
        <h2>
          {s.paused
            ? L('檢查已暫停', 'Paused')
            : s.state === 'checkpoint'
              ? L('等待第二次封存', 'Awaiting second seal')
              : p
                ? purpose(reason, en)
                : s.seal
                  ? L('世界已封存', 'World sealed')
                  : L('評委正在出題', 'Judge setting up')}
        </h2>
      </div>
      <Counts s={s} en={en} />
      {r?.selection?.available ? (
        <ModelEvidence selection={r.selection} en={en} />
      ) : (
        <>
          <div className="row spread">
            <span>{L('管網規模', 'Network size')}</span>
            <b>
              {fmt(s.common.links)} {L('段', 'links')}
            </b>
          </div>
          {r?.available != null && (
            <div className="row spread">
              <span>{L('回應測站', 'Stations responding')}</span>
              <b>
                {fmt(r.available)} / {fmt(r.meters)}
              </b>
            </div>
          )}
        </>
      )}
      {!s.valueCount ? (
        <div className="facts">
          {[L('異常數量', 'Fault count'), L('位置', 'Locations'), L('程度', 'Severities')].map((k) => (
            <div className="row spread" key={k}>
              <span>{k}</span>
              <b>{L('未知', 'Unknown')}</b>
            </div>
          ))}
        </div>
      ) : (
        <>
          {p?.site >= 0 && (
            <button className="link" onClick={() => go({ i: p.site })}>
              <LocateFixed size={17} />
              {siteName(data, p.site, en)} · {data?.mesh.links[p.site]?.id}
            </button>
          )}
          {p && (!r?.selection || !['telemetry', 'reverse'].includes(p.purpose)) && (
            <p>{whyHere(p, s.common.hardware === 'sparse', en)}</p>
          )}
          <Stability value={r.stability} en={en} />
          {latest && (
            <div className="muted row spread">
              <span>
                {L('上一步', 'Last')} · {purpose(latest.reason, en)}
              </span>
              <b>
                {latest.before != null
                  ? pct(latest.before) + ' → ' + pct(latest.after)
                  : fmt(latest.inputs) + ' ' + L('數值', 'values')}
              </b>
            </div>
          )}
          {list.length > 2 ? (
            <select
              className="pin-select"
              aria-label={L('已確認位置', 'Confirmed sites')}
              value=""
              onChange={(e) => go(list[+e.target.value])}
            >
              <option value="" disabled>
                {L('查看已確認位置', 'Show confirmed sites')} · {list.length}
              </option>
              {list.map((r, i) => (
                <option key={r.i} value={i}>
                  {data?.mesh.links[r.i]?.id} · {siteName(data, r.i, en)} · {level(r.mu)}
                </option>
              ))}
            </select>
          ) : (
            list.length > 0 && (
              <div className="chips">
                {list.map((e) => (
                  <button key={e.i} onClick={() => go(e)}>
                    {data?.mesh.links[e.i]?.id} · {level(e.mu)}
                  </button>
                ))}
              </div>
            )
          )}
          <small>
            {L('到場確認', 'Confirmed on site')} · {list.length}
            {'　'}
            {L('累計模擬成本', 'Total simulated cost')} · {fmt(r.cost)}
          </small>
        </>
      )}
    </div>
  )
}
export function Replay({ s, en, step, setStep }) {
  const L = dual(en),
    [play, toggle] = useState(false), [rate, speed] = useState(1)
  const last = s.trail.length + 1
  useEffect(() => {
    if (!play) return
    if (step == null || step >= last) {
      toggle(false)
      return
    }
    const to = setTimeout(() => setStep(rate ? step + 1 : last), rate ? 1250 / rate : 0)
    return () => clearTimeout(to)
  }, [step, play, rate])
  if (step == null)
    return (
      <button
        className="link"
        onClick={() => {
          setStep(0)
          toggle(true)
        }}
      >
        <RotateCcw size={15} />
        {L('重播檢查過程', 'Replay inspections')}
      </button>
    )
  const finished = step >= last
  return (
    <div className="replay">
      <div className="row spread">
        <b>
          {L('紀錄重播', 'Recorded replay')} ·{' '}
          {finished ? L('揭曉', 'Reveal') : step + ' / ' + (last - 1)}
        </b>
        <button
          className="link"
          onClick={() => {
            toggle(false)
            setStep(null)
          }}
        >
          {L('返回評分', 'Back to score')}
        </button>
      </div>
      <div className="row">
        <IconButton
          label={play ? L('暫停', 'Pause') : L('播放', 'Play')}
          icon={play ? Pause : Play}
          onClick={() => {
            if (finished) setStep(0)
            toggle(!play)
          }}
        />
        <Quantity unit="" caption={null} label={L('重播時間軸','Playback timeline')}
          min={0} max={last} value={step} onChange={n=>{toggle(false);setStep(n)}}/>
      </div>
      <nav aria-label={L('跳至步驟','Jump to step')} className="six-steps">
        {Array.from({length:Math.min(last+1,7)},(_,j)=>Math.round(j*last/Math.min(last,6))).map(n=>
          <button type="button" key={n} aria-current={step===n?'step':undefined}
            onClick={()=>{toggle(false);setStep(n)}}>{n===last ? L('揭曉','End') : n}</button>)}
      </nav>
      <Pace en={en} value={rate} change={speed}/>
    </div>
  )
}
