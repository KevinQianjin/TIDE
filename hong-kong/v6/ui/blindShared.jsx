import { Advice } from './sixDesk'
import { limits, reasonText } from './stopReasons'
import { ModelEvidence } from './modelEvidence'
import { Waves as Flow, Wrench as Service } from 'lucide-react'
import React, { useState } from 'react'
import {
  Copy,
  Check,
  ShieldCheck,
  ShieldAlert,
  Sun,
  Moon,
  LockKeyhole,
  ArrowDownToLine,
  ChevronRight,
  WifiOff,
  Globe2,
  RotateCcw,
  Pause,
  Play,
} from 'lucide-react'
import { Glass, IconButton, Segment } from './glasskit'
import { siteName } from './blindMap'
import { hash } from './blindDevice'

export const fmt = (x) => (x == null ? '—' : x.toLocaleString('en-US', { maximumFractionDigits: 2 }))
export const pct = (p) =>
  p == null ? '—' : (p > 0 && p < 0.0001 ? '<0.01' : p < 1 && p > 0.9999 ? '>99.99' : fmt(p * 100)) + '%'
export const level = (p) => (p == null ? '—' : fmt(p) + '%')
export const dual = (en) => (zh, eng) => (en ? eng : zh)
export const modeName = (mode, en) =>
  mode === 'supply' ? dual(en)('供水', 'Water supply') : dual(en)('雨水渠', 'Storm drains')
export const experiment = (exp, en) =>
  ({
    normal: dual(en)('標準檢查', 'Standard inspection'),
    off: dual(en)('關閉感測器', 'Sensors off'),
    swap: dual(en)('交換世界', 'Swap worlds'),
    change: dual(en)('中途改變', 'Change mid-run'),
    stable: dual(en)('不變對照', 'Stable control'),
  })[exp]
export function verdict(s, en) {
  const L = dual(en)
  return (
    {
      located: L('已定位', 'Located'),
      clear: L('未發現異常', 'Clear'),
      partial: L('已定位異常', 'Faults located'),
      uncertain: L('證據不足', 'Inconclusive'),
    }[s] || L('檢查中', 'Inspecting')
  )
}
export function save(label, body) {
  const a = document.createElement('a')
  a.download = label + '.json'
  a.href = URL.createObjectURL(new Blob([JSON.stringify(body, null, 2)], { type: 'application/json' }))
  document.body.append(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(a.href), 2500)
}
export async function api(path, obj) {
  const r = await fetch(
    path,
    obj
      ? {
          method: 'POST',
          credentials: 'omit',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(obj),
          redirect: 'error',
        }
      : { credentials: 'omit', redirect: 'error' },
  )
  if (!r.ok) throw Error('HTTP' + r.status)
  return r.json()
}
export const post = (action, body) => api('/blind/' + action, body)
export const read = (room, since = 0) => api('/blind/state?room=' + room + '&since=' + since)
export function Brand({ en, night, flip, home, privateView = false, children }) {
  const L = dual(en)
  const Target = privateView ? 'div' : 'a'
  return (
    <header>
      {!home && (
        <Target
          className="brand"
          href={privateView ? undefined : '/'}
          aria-label={privateView ? 'TIDE' : L('返回首頁', 'Home')}
        >
          <img width="29" height="29" alt="" src="/mark.svg" />
          <b>TIDE <sup className="six-version">v6</sup></b>
          <span>{privateView ? L('評委端', 'Judge') : L('盲測挑戰', 'Blind Challenge')}</span>
        </Target>
      )}
      <div className="pref">
        {children}
        <IconButton
          label={night ? L('淺色', 'Light mode') : L('深色', 'Dark mode')}
          icon={night ? Sun : Moon}
          onClick={() => flip('night')}
        />
        <button aria-label={en ? '繁體中文' : 'English'} onClick={() => flip('lang')}>
          {en ? '中' : 'EN'}
        </button>
      </div>
    </header>
  )
}
export function Progress({ s, en }) {
  const idx =
    { waiting: 0, paired: 0, sealed: 1, running: 2, checkpoint: 2, locked: 3, received: 3, revealed: 4 }[
      s
    ] ?? 0
  const labels = en
    ? ['Set', 'Seal', 'Explore', 'Lock', 'Reveal']
    : ['出題', '封存', '探索', '鎖定', '揭曉']
  return (
    <ol className="stages" aria-label={en ? 'Progress' : '進度'}>
      {labels.map((v, i) => (
        <li key={i} aria-current={idx === i ? 'step' : undefined} className={idx > i ? 'done' : ''}>
          {v}
        </li>
      ))}
    </ol>
  )
}
export function ErrorBar({ msg, retry, en, close }) {
  return msg ? (
    <div role="alert" className="err">
      <ShieldAlert size={17} />
      <span>{msg}</span>
      {retry && <button onClick={retry}>{dual(en)('重試', 'Retry')}</button>}
      {close && <button onClick={close}>×</button>}
    </div>
  ) : null
}
export function KeyText({ name, value, en, short = false }) {
  const [done, set] = useState(false)
  const copy = async () => {
    if (!navigator.clipboard) return
    try {
      await navigator.clipboard.writeText(value)
      set(true)
      setTimeout(() => set(false), 1800)
    } catch {}
  }
  if (!value) return null
  return (
    <div className="keyline">
      <div>
        <span>{name}</span>
        <code title={value}>{short ? value.slice(0, 12) + '…' + value.slice(-8) : value}</code>
      </div>
      {navigator.clipboard && (
        <IconButton
          label={en ? 'Copy ' + name : '複製' + name}
          icon={done ? Check : Copy}
          size={15}
          onClick={copy}
        />
      )}
    </div>
  )
}
export function Proof({ s, en }) {
  const L = dual(en),
    p = s.runtime
  return (
    <details className="line">
      <summary>
        <ShieldCheck size={16} />
        {s.seal ? L('核對封存憑證', 'Check receipts') : L('公開資料指紋', 'Public fingerprints')}
      </summary>
      <div className="sub">
        {p && (
          <p>
            {p.profileRemoved
              ? L('推理程序已結束，臨時設定檔已刪除。', 'Observer ended. Temporary profile removed.')
              : L(
                  '推理程序在 Windows AppContainer 內執行。',
                  'Observer running in Windows AppContainer.',
                )}
            {p.outsideDenied &&
              p.writeDenied &&
              p.networkDenied &&
              ' ' + L('檔案讀寫限制與網絡攔截檢查通過。', 'File and socket guard checks passed.')}
          </p>
        )}
        {s.prediction && (
          <KeyText name={L('鎖定診斷', 'Locked diagnosis')} value={hash(s.prediction)} en={en} />
        )}
        {s.forecast?.body?.summary && (
          <KeyText
            name={L('30 分鐘預測', '30-minute forecast')}
            value={s.forecast.body.summary}
            en={en}
          />
        )}
        <KeyText name={L('初次封存', 'First seal')} value={s.seal} en={en} />
        <KeyText name={L('第二次封存', 'Second seal')} value={s.second} en={en} />
        <KeyText name={L('評委公鑰', 'Judge public key')} value={s.judge} en={en} />
        <KeyText name={L('展示端公鑰', 'Display public key')} value={s.common.server} en={en} />
        <KeyText name={L('公開管網', 'Public network')} value={s.common.network} en={en} />
        <KeyText name={L('推理檔案', 'Observer files')} value={s.common.observer} en={en} />
        <KeyText name={L('最新紀錄', 'Latest event')} value={s.head} en={en} />
      </div>
    </details>
  )
}
export function Counts({ p, s, en }) {
  const L = dual(en)
  return (
    <div className="stats">
      {[
        [fmt(p?.readings ?? s.valueCount), L('讀數', 'Readings')],
        [fmt(p?.batches ?? s.report?.sweeps ?? 0), L('批次', 'Batches')],
        [fmt(p?.visits ?? s.report?.visits ?? 0), L('到場檢查', 'Visits')],
      ].map(([val, txt]) => (
        <span key={txt}>
          <b>{val}</b>
          {txt}
        </span>
      ))}
    </div>
  )
}
export function Stability({ value, en }) {
  if (!value) return null
  const L = dual(en)
  return (
    <div className="muted call">
      {value.detected
        ? L('偵測到變化，已用新讀數重建推斷。', 'Change detected. Rebuilt from the new scan.')
        : L('未超出變化門檻，沿用首次推斷。', 'Below the change threshold. Kept the first scan.')}{' '}
      <b>
        {{ station: L('管網', 'Network'), weather: L('雨量', 'Rain'), demand: L('需求', 'Demand') }[
          value.channel
        ] || ''}{' '}
        {fmt(value.signal)}σ {value.detected ? '>' : '≤'} {value.threshold}σ
      </b>
    </div>
  )
}
export function ForecastLink({ s, en, show, water }) {
  const L = dual(en)
  const f = s.forecast?.body
  const drain = s.common.mode === 'drain'
  if (!f) {
    const p = s.computing
    return (
      <div className="outlook-wait" role="status">
        <span className="spin" />
        {drain ? L('正在預測積水', 'Forecasting flooding') : L('正在預測漏水', 'Forecasting leaks')}
        {p?.total > 0 ? ' · ' + p.ordinal + '/' + p.total : ''}
      </div>
    )
  }
  if (f.status !== 'ready')
    return (
      <p className="no-feed" data-test="no-feed">
        {f.status === 'no-data'
          ? L('沒有收到讀數，無法預測水流。', 'No readings. Flow forecast unavailable.')
          : L('本輪未能完成水力推演。', 'This forecast is unavailable.')}
      </p>
    )
  const value = drain
    ? fmt(f.wet) + ' m²'
    : (f.volumeMilli / 1000).toLocaleString('en-US', { maximumFractionDigits: 2 }) + ' m³'
  return (
    <button
      type="button"
      className="action forecast-open"
      data-test="forecast-before"
      aria-expanded={drain ? water : undefined}
      onClick={show}
    >
      {drain ? <Flow size={18} /> : <Service size={17} />}
      <span>
        {water
          ? L('收起積水預測', 'Hide flood forecast')
          : drain
            ? L('積水預測 · 30 分鐘峰值', 'Flood peak · 30 min')
            : L('漏水預測 · 30 分鐘', 'Leak forecast · 30 min')}
      </span>
      {!water && (
        <>
          <b>{value}</b>
          <ChevronRight size={16} />
        </>
      )}
    </button>
  )
}

// Only fields in the signed prediction are available here. The amount of
// undiagnosed network is a coverage statement, not a fault estimate.
function DispatchNote({ prediction: p, en }) {
  const r = p.selection
  const L = dual(en)
  if (r?.generation !== 6 || r.channel !== 'pulse' || !r.blindLinks ||
      r.extra >= r.limit || p.actions >= 204 || p.limitations?.some(x =>
        ['interrupted', 'budget', 'mobile-open', 'mobile-cap'].includes(x.kind))) return null
  const weak = r.decisionValue && r.decisionValue.value < r.threshold
  if (!weak && (r.queue?.length || r.shortlist)) return null
  return <small className="coverage-score" data-test="gap-explanation">
    {weak
      ? L('餘下線索不足以支持再派員，未查明位置仍標為未知。',
          'The remaining signal is too weak to justify another visit. Unresolved links stay unknown.')
      : L('鄰站讀數未能再縮小範圍，未查明位置仍標為未知。',
          'Nearby readings cannot narrow the search further. Unresolved links stay unknown.')}
  </small>
}

export function Prediction({ s, en, data, go, privateView = false, water, onOutlook }) {
  const L = dual(en)
  const p = JSON.parse(s.prediction)
  const limited = p.available != null && p.meters > 0 && p.available < p.meters
  const why = limits(p, s.report?.interrupted)
  const status = !p.readings
    ? L('沒有感測讀數', 'No readings')
    : limited && p.sites.length
      ? p.status === 'uncertain'
        ? L('疑似異常', 'Possible faults')
        : L('已定位異常', 'Faults located')
      : limited
        ? L('暫未定位異常', 'No faults located')
        : verdict(p.status, en)
  return (
    <div className="result">
      <div className="head">
        <LockKeyhole size={21} />
        <h2>{L('AI 診斷已鎖定', 'Diagnosis locked')}</h2>
      </div>
      {privateView ? (
        <div className="judge-progress">
          <b>
            {status} · {p.sites.length} {L('處', 'sites')}
          </b>
          <small>
            {fmt(p.readings)} {L('讀數', 'readings')} · {fmt(p.visits)} {L('到場', 'visits')}
          </small>
        </div>
      ) : (
        <>
          <Counts p={p} s={s} en={en} />
          <ModelEvidence selection={p.selection} en={en} compact />
          <b className="row spread">
            {status}
            <strong>
              {p.sites.length} {L('處', 'sites')}
            </strong>
          </b>
        </>
      )}
      {why.length > 0 && (
        <div data-test={limited ? 'coverage-before' : 'stop-before'} className="stop-facts">
          {why.map((row, i) => (
            <small className="coverage-score" key={row.kind + i} data-reason={row.kind}>
              {reasonText(row, en, data?.mesh?.links)}
            </small>
          ))}
          {limited && <DispatchNote prediction={p} en={en} />}
        </div>
      )}
      {!privateView && !water && <Advice packet={s.forecast?.body} en={en}/>}
      {s.state === 'received' && <ForecastLink s={s} en={en} show={onOutlook} water={water} />}
      <Stability value={p.stability} en={en} />
      <div className="list">
        {p.sites.map((r, j) => (
          <button key={r.i} onClick={() => go(r)}>
            <i>{j + 1}</i>
            <div>
              <b>{siteName(data, r.i, en)}</b>
              <small>
                {data?.mesh.links[r.i]?.id} · {L('機率', 'P')} {pct(r.p)}
              </small>
            </div>
            <b>{level(r.level)}</b>
            <ChevronRight size={15} />
          </button>
        ))}
      </div>
      <KeyText en={en} short name={L('診斷指紋', 'Diagnosis hash')} value={hash(s.prediction)} />
    </div>
  )
}
export function Comparison({ s, en, data, go, veil, setVeil, selected, water, onOutlook, onApply }) {
  const L = dual(en),
    v = s.verification
  const alt = veil === 'alternative'
  const secondary = v.sourceScore || v.originalScore
  const val = alt && secondary ? secondary : v
  const proposal = s.forecast?.body?.advice
  const offer = !alt && !water && v.verified && s.valueCount > 0 && proposal && !proposal.monitor && onApply
  const good = v.verified && val.exact
  const limited = v.available != null && v.available < 100
  const noData = !s.valueCount
  const matched = v.verified && !v.stopped && !noData && val.matched && val.truth > 0
  const title = !v.verified
    ? L('量測核對失敗', 'Reading mismatch')
    : noData
      ? L('沒有感測讀數', 'No readings')
      : v.stopped
        ? L('量測中斷', 'Readings stopped')
        : good
          ? L('完整定位成功', 'Exact match')
          : matched
            ? L('本題全部命中', 'All faults found')
            : val.missed && val.false
              ? L('有漏檢及誤報', 'Misses and false alarms')
              : val.missed
                ? L('有漏檢', 'Faults missed')
                : val.false
                  ? L('有誤報', 'False alarms')
                  : L('本題無異常', 'No faults in this case')
  const sparse = s.common.hardware === 'sparse'
  return (
    <div className="result">
      {alt && (
        <small className="warn">
          {L('對照結果，主評分維持不變。', 'Comparison only. The primary grade is unchanged.')}
        </small>
      )}
      <div className={'head ' + (good || matched ? 'ok' : 'warn')}>
        {good ? <ShieldCheck size={24} /> : matched ? <Check size={22} /> : <ShieldAlert size={22} />}
        <h2 data-test="outcome">{title}</h2>
        {v.available != null && (
          <small className="availability-mark" data-test="revealed-settings">
            {L('感測器 ', 'Sensors ')}
            {v.available}%{v.noisePct != null && ' · ' + L('雜訊 ', 'Noise ') + v.noisePct / 100 + '×'}
          </small>
        )}
      </div>
      {offer && <Advice packet={s.forecast.body} en={en} />}
      <div className={offer?'six-actions':'six-alone'}>
      {offer && <>
        <button className="action" data-test="use-advice" type="button" onClick={()=>onApply(proposal.method)}>
          <Service size={16}/>{L('執行建議並複查','Apply & recheck')}
        </button>
      </>}
      {v.verified &&
        onOutlook &&
        (s.valueCount > 0 && s.forecast?.body.status !== 'unavailable' ? (
          <button
            type="button"
            className={offer ? 'action secondary forecast-open' : 'action forecast-open'}
            data-test="outlook"
            aria-expanded={s.common.mode === 'drain' ? water : undefined}
            onClick={onOutlook}
          >
            {s.common.mode === 'drain' ? (
              <>
                {!offer && <Flow size={18} />}
                {offer ? L('預測詳情','Forecast') : water
                  ? L('收起積水預測', 'Hide flood forecast')
                  : L('積水模擬與疏通', 'Flooding & clearance')}
              </>
            ) : (
              <>
                {!offer && <Service size={17} />}
                {offer ? L('預測詳情','Forecast') : L('漏水預測與維修', 'Leak forecast & repairs')}
              </>
            )}
          </button>
        ) : (
          <p className="no-feed" data-test="no-feed">
            {s.valueCount
              ? L('本輪沒有可核對的水流預測。', 'No verified forecast available.')
              : L(
                  '全程沒有感測讀數，無法預測水流。',
                  'No readings were received. Flow forecast unavailable.',
                )}
          </p>
        ))}
      </div>
      {secondary && (
        <small>
          {experiment(v.experiment, en)} ·{' '}
          {v.sourceScore
            ? L('主評分按 A，感測器讀取 B。', 'Graded against A. Sensors observed B.')
            : L('按第二次封存評分。', 'Graded against the second seal.')}
        </small>
      )}
      <div className="stats compact">
        {[
          [val.hits + ' / ' + val.truth, L('命中', 'Hits')],
          [val.missed, L('漏檢', 'Missed')],
          [val.false, L('誤報', 'False alarms')],
        ].map(([x, k]) => (
          <span key={k}>
            <b>{x}</b>
            {k}
          </span>
        ))}
      </div>
      {secondary && !alt && (
        <p>
          {v.sourceScore
            ? L('按量測來源 B 對照', 'Compared with source B')
            : L('按初始答案對照', 'Compared with the original')}{' '}
          · {secondary.hits}/{secondary.truth} {L('命中', 'hits')} · {secondary.false}{' '}
          {L('誤報', 'false alarms')}
        </p>
      )}
      {s.report && !water && <ModelEvidence selection={s.report.selection} en={en} compact />}
      {sparse && (
        <p>{L('稀疏感測只支持局部結論。', 'Sparse sensing supports local conclusions only.')}</p>
      )}
      {limited && (
        <small data-test="coverage-after" className="coverage-score">
          {noData ? (
            L('全區仍待查證。', 'The whole network remains unverified.')
          ) : (
            <>
              {fmt(JSON.parse(s.prediction).unknown)}
              {L(
                ' 段初查缺測，未達全網確認標準。',
                ' links missed the first scan. Full coverage unconfirmed.',
              )}
              {v.verified && v.offlineMisses != null && val.missed > 0 && !alt && (
                <>
                  {' '}
                  {en
                    ? 'Missed at offline stations · ' + v.offlineMisses + ' / ' + val.missed
                    : '漏檢中有 ' + v.offlineMisses + ' 處對應離線測站。'}
                </>
              )}
            </>
          )}
        </small>
      )}
      {!limited && !good && v.verified && !v.stopped && val.matched && (
        <small className="coverage-score">
          {L('證據仍不足，未達全網確認標準。', 'Evidence was insufficient for full confirmation.')}
        </small>
      )}
      {v.stopped && v.available !== 0 && (
        <p className="warn">{L('評委已停止提供讀數。', 'The judge stopped the sensors.')}</p>
      )}
      <Stability value={JSON.parse(s.prediction).stability} en={en} />
      <Segment
        label={L('地圖對照', 'Map layers')}
        value={veil}
        options={[
          ['predicted', L('AI 預測', 'Prediction')],
          ['merged', L('重疊', 'Overlay')],
          ['truth', v.sourceScore ? L('答案 A', 'Truth A') : L('真相', 'Truth')],
          ...(v.experiment === 'change' || v.experiment === 'swap'
            ? [['alternative', v.sourceScore ? L('來源 B', 'Source B') : L('初始', 'Original')]]
            : []),
        ]}
        onChange={setVeil}
      />
      {val.rows.length > 0 && (
        <div className="gridTable">
          <div>
            <span>{L('位置', 'Location')}</span>
            <span>{L('預測', 'AI')}</span>
            <span>{L('答案', 'Truth')}</span>
            <span>{L('誤差', 'Error')}</span>
          </div>
          <div className="scores">
            {val.rows.map((r, j) => (
              <button
                key={r.i}
                className={r.status + (selected === r.i ? ' selected' : '')}
                onClick={() => go(r)}
              >
                <span>
                  <b>
                    {r.status === 'hit' ? '✓ ' : r.status === 'miss' ? '− ' : '+ '}
                    {siteName(data, r.i, en) || '#' + (j + 1)}
                  </b>
                  <small>{data?.mesh.links[r.i]?.id}</small>
                </span>
                <span>{level(r.predicted)}</span>
                <span>{level(r.truth)}</span>
                <span>
                  {r.distance == null ? (
                    r.status === 'miss' ? (
                      r.observed === false ? (
                        L('缺測', 'Offline')
                      ) : (
                        L('漏檢', 'Miss')
                      )
                    ) : (
                      L('誤報', 'False')
                    )
                  ) : (
                    <>
                      {fmt(r.distance)} m
                      <small>
                        {fmt(r.severityError)} {L('百分點', 'pp')}
                      </small>
                    </>
                  )}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}
      {v.verified && noData ? (
        <small className="muted" data-test="no-samples">
          {L('已核對封存，沒有讀數可重建。', 'Seal verified. No readings to replay.')}
        </small>
      ) : (
        <small className={v.verified ? 'ok' : 'warn'}>
          {v.verified ? L('封存與讀數一致', 'Readings reproduced') : L('讀數有差異', 'Reading mismatch')} ·{' '}
          {fmt(v.measurements.matching)} / {fmt(v.measurements.values)}
        </small>
      )}
      {v.measurements.hydraulicQualified === false && (
        <small className="warn">
          {L('水力求解器未達品質門檻。', 'Hydraulic quality check failed.')}
        </small>
      )}
    </div>
  )
}
export function Files({ s, en, prefix = '' }) {
  const link = (ext) => prefix + '/blind/' + ext + '?room=' + s.common.room
  return (
    <div className="row files">
      <a href={link('pdf')} download>
        <ArrowDownToLine size={15} />
        {dual(en)('報告', 'Report')} PDF
      </a>
      <a href={link('zip')} download>
        <ArrowDownToLine size={15} />
        {dual(en)('驗證包', 'Verify')} ZIP
      </a>
    </div>
  )
}
