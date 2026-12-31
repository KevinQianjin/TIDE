import React from 'react'
import { Activity, Check, CircleHelp, Gauge, MapPin, ScanLine, ShieldCheck } from 'lucide-react'

const num = (n) => Number(n || 0).toLocaleString('en-US', { maximumFractionDigits: 2 })

export function Pace({ value = 1, change, en, disabled = false }) {
  return (
    <div role="group" className="six-pace" aria-label={en ? 'Inspection speed' : '檢查速度'}>
      <Gauge size={15} aria-hidden="true" />
      {[1, 2, 5, 10, 0].map((k) => (
        <button type="button" key={k} disabled={disabled}
          aria-pressed={value === k} data-pace={k}
          title={k ? (en ? 'Speed ' : '速度 ') + k + '×' : en ? 'No added delay' : '不加等候時間'}
          onClick={() => change(k)}>
          {k ? k + '×' : en ? 'Max' : '最快'}
        </button>
      ))}
    </div>
  )
}

function reason(s, en) {
  const L = (a, b) => (en ? b : a)
  const p = s.report?.pending
  const sel = s.report?.selection
  if (!p) return L('等候量測。', 'Waiting for readings.')
  if (p.site === -7)
    return L('在有回應的鄰站改變水力工況，尋找失聯區的異常反應。','Varying the hydraulic test at responding stations to probe gaps.')
  if (p.purpose === 'mobile') return L('鄰站反應提示異常，需到場獨立查證。','Neighbouring readings suggest a fault. A direct test must confirm it.')
  if (p.clock === 4)
    return p.purpose === 'repeat'
      ? L('證據未一致，重測以區分微弱異常與雜訊。','Conflicting evidence. Retesting for a weak fault.')
      : L('在第 8、9、10 秒取樣，檢查微弱異常。','Sampling at 8, 9 and 10 seconds to check for a weak fault.')
  if (p.purpose === 'control') return L('檢查相鄰管段，排除共用感測器造成的誤判。','Testing a neighbour to separate a shared signal.')
  if (p.purpose === 'confirm') return L('直接量測候選管段，核對位置與異常程度。','Checking location and severity with an independent measurement.')
  if (p.purpose === 'reverse') return L('反向量測，分辨訊號來自哪一段。','Reversing the test to separate the two branches.')
  if (p.purpose === 'gate') return L('改變閘門開度，核對相鄰管段的訊號。','Changing gate settings to check neighbouring signals.')
  if (sel?.available) return L('交叉核對水位和流量的變化。','Cross-checking changes in head and flow.')
  return L('先找出有回應的測站，再決定檢查哪一段。','Locating responding stations before choosing a site.')
}

export function Investigation({ s, en, data, go, title, name }) {
  const r = s.report
  const sel = r.selection
  const L = (a,b) => en ? b : a
  const p = r.pending, site = p?.site
  const dist = sel.belief
  const known = (r.evidence || []).filter(x => x.visits && x.positive && x.point)
  const recent = s.trail?.at(-1)
  const outcome = recent?.result?.evidence?.find(x=>x.i===recent?.site)
  const selected = data?.mesh?.links?.[site]
  const estimate = !dist ? '—' : dist.low === dist.high ? dist.low : dist.low + '–' + dist.high
  const coverageNote = dist?.scope === 'responding-plus-confirmed'
    ? L('90% 後驗區間，只計回應區及另經補查確認的異常。','90% posterior interval for responding areas and confirmed mobile findings.')
    : L('根據已收讀數計算的 90% 後驗區間。','90% posterior interval based on readings received.')
  const active = !s.paused && !!p
  const v = sel.available, missing = sel.blindLinks
  return <section className="six-live" data-test="model-summary" data-method={sel.method}>
    <div className="head">
      {active ? <span className="spin" /> : <Activity size={20} />}
      <h2 aria-live="polite">{s.paused ? L('已暫停','Paused') : title}</h2>
      <span className="six-step">{L('步驟','Step')} {s.count + (p ? 1 : 0)}</span>
    </div>
    <div className="six-numbers">
      <div><b>{v ? num(sel.confirmed) : '—'}</b><small>{L('已查證異常','Confirmed')}</small></div>
      <div title={dist ? coverageNote : undefined}><b>{estimate}</b><small>{missing ? L('可觀測區估計','Observed · est.') : L('估計異常','Est. faults')}</small></div>
      <div><b>{num(r.visits)}</b><small>{L('到場次數','Visits')}</small></div>
    </div>
    <div className="six-focus" key={s.count}>
      {selected && <button className="six-target" type="button" onClick={() => go({i:site})}>
        <MapPin size={15}/><span>{name}</span><b>{selected.id}</b>
      </button>}
      <p>{reason(s,en)}</p>
      {recent?.site >= 0 && recent.valid && (
        <div className="six-trend">
          <span>{data?.mesh?.links[recent.site]?.id}</span>
          {outcome?.positive && outcome?.point && outcome?.visits
            ? <b>{L('已查證','Confirmed')} · {num(outcome.mu)}%</b>
            : !outcome?.mobile && recent.before != null && recent.after != null && Math.abs(recent.before-recent.after)>.001
              ? <b>{num(recent.before * 100)}% → {num(recent.after * 100)}%</b>
              : <b>{outcome?.pendingProof || recent.after>.001 ? L('待核對','Review') : L('未見異常','No anomaly')} · {num(recent.inputs)} {L('讀數','readings')}</b>}
        </div>
      )}
    </div>
    <div className="six-status">
      <span><ScanLine size={14}/>{v ? num(100 * v / sel.stations) + '% ' + L('測站回應','responding') : L('等待回應','Awaiting replies')}</span>
      {missing > 0 && <b><CircleHelp size={13}/>{num(missing)} {L('段未明','unresolved')}</b>}
    </div>
    {!!known.length && <div className="six-locations">
      {known.slice(0,3).map(e=><button type="button" key={e.i} onClick={()=>go(e)}>
        <Check size={13}/>{data?.mesh?.links[e.i]?.id || e.i}<b>{num(e.mu)}%</b>
      </button>)}
      {known.length>3 && <select value="" aria-label={L('所有已查證位置','All confirmed sites')} onChange={e=>go(known[+e.target.value])}>
        <option value="" disabled>+{known.length-3}</option>
        {known.map((e,i)=><option key={e.i} value={i}>{data?.mesh?.links[e.i]?.id} · {num(e.mu)}%</option>)}
      </select>}
    </div>}
    <small className="six-tally">{num(s.valueCount)} {L('讀數','readings')} · {L('模擬成本','Cost')} {num(r.cost)}</small>
  </section>
}

export function actionName(id,L) {
  return ({
    wait:L('維持現狀','No action'), clamp:L('止漏夾','Repair clamps'),
    renew:L('更換管段','Replace pipes'), mixed:L('分段維修','Targeted repairs'),
    jet:L('高壓沖洗','Water jetting'), rod:L('機械疏通','Mechanical clearing'),
    pump:L('疏通加抽水','Clear and pump'), priority:L('優先處理高影響管段','Priority sites first'),
    tailored:L('分段沖洗與疏通','Jet or clear by site')
  })[id] || id
}

export function Advice({ packet, en }) {
  const L=(a,b)=>en?b:a
  const a=packet?.advice
  if (!a) return null
  const amount=a.savedMilli/1000
  const drain=packet.kind==='flood'
  return <div className="six-advice" data-test="plan-advice">
    <div><ShieldCheck size={16}/><small>{a.conditional ? L('僅按已查證範圍','Confirmed sites only') : L('AI 建議','Recommendation')}</small>
    <small>{a.compared} {L('個方案','scenarios')}</small></div>
    <b>{a.monitor ? L('持續監測','Keep monitoring') : actionName(a.method,L)}</b>
    {!a.monitor && <small>
      {a.work} {L('處','sites')} · {a.minutes} min · {L('成本','Cost')} {a.units}
      {Math.abs(amount) >= .01 && <><br/>{drain? L('30 分鐘溢流量','30-min overflow'): L('30 分鐘漏水量','30-min water loss')} {amount>0?'−':'+'}{num(Math.abs(amount))} m³</>}
    </small>}
  </div>
}
