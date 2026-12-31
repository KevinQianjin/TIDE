import React, { useState, useId } from 'react'
import { ChevronRight, Activity, LocateFixed, TimeChoice } from './glasskit'
import { planName } from './citypanels'
import { listNumber as num, pinName } from './citygeo'

export function FieldEvidence({ s, KeyVal }) {
  const { L, report: r } = s
  const v = r.workReview
  return (
    <>
      <KeyVal
        name={L('安裝站數 · 在線', 'Installed · online')}
        value={num(r.installed) + ' · ' + num(r.online)}
      />
      <KeyVal
        name={L('有效覆蓋率', 'Effective coverage')}
        value={num((100 * r.online) / r.links, 2) + '%'}
      />
      {r.scope.zones > 0 && (
        <>
          <KeyVal
            name={L('量測延遲 · 平均品質', 'Delayed · mean grade')}
            value={num(r.scope.delayed) + ' · ' + num(r.scope.grade * 100, 1) + '%'}
          />
          <KeyVal
            name={L('覆蓋水力分區', 'Zones with readings')}
            value={num(r.scope.activeZones) + ' / ' + num(r.scope.zones)}
          />
          <KeyVal
            name={L('覆蓋管段組', 'Groups with readings')}
            value={num(r.scope.activeGroups) + ' / ' + num(r.scope.groups)}
          />
          <KeyVal name={L('尚未到場', 'Not yet visited')} value={num(r.unvisited)} />
          <KeyVal
            name={L('到場未定 · 盲區抽查', 'Open visits · audits')}
            value={r.ambiguous + ' · ' + r.audits}
          />
          <KeyVal
            name={L('更新排序', 'Ranking passes')}
            value={
              'GraphSAGE' +
              (r.adjoint
                ? L(' + 多點反推', ' + inversion')
                : r.blend
                  ? L(' + 水力校準', ' + ratings')
                  : '') +
              ' × ' +
              r.rankUpdates
            }
          />
          <KeyVal
            name={L('已確認 · 仍待排查', 'Confirmed · unresolved')}
            value={num(r.points.length) + ' · ' + num(r.unknown)}
          />
          {r.solver && (
            <KeyVal
              name={L('遠端量測 · 連續性誤差', 'Telemetry · balance error')}
              value={
                r.solver.engine +
                ' · ' +
                (r.solver.maxError < 0.0001 ? '<0.0001' : num(r.solver.maxError, 4)) +
                '%'
              }
            />
          )}
          <p className="dialog-tip">
            {s.drain
              ? L(
                  '以 SWMM 蓄水池及水位流量曲線量測三個時段。測試雨強固定為 90 mm/h，另用雨量計估算場景降雨。',
                  'Three SWMM storage and outlet readings under a 90 mm/h test. Rain gauges separately estimate scenario rainfall.',
                )
              : L(
                  '以 EPANET 模擬三個用水時段的水壓和流量差，模型管徑帶有隨機誤差。',
                  'EPANET measures pressure and flow changes in three demand periods with uncertain pipe diameters.',
                )}{' '}
            {L(
              '初查每站三次，另計每次到場的三次流量量測和移動感測。',
              'Three epochs per station. Each visit adds a local flow test and mobile telemetry.',
            )}
          </p>
        </>
      )}
      {v && (
        <>
          <h4>{L('盲查後的施工點複查', 'Work orders after blind recheck')}</h4>
          <KeyVal
            name={L('施工點 · 額外到場', 'Sites · extra visits')}
            value={v.total + ' · ' + v.extraVisits}
          />
          <KeyVal
            name={L('仍有異常 · 未檢出', 'Residual · not detected')}
            value={v.positive + ' · ' + v.negative}
          />
          <KeyVal
            name={L('待定 · 未量測', 'Inconclusive · unmeasured')}
            value={v.ambiguous + ' · ' + v.unmeasured}
          />
        </>
      )}
    </>
  )
}
function nice(z) {
  if (z <= 0) return 1
  const base = 10 ** Math.floor(Math.log10(z))
  return [1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((x) => base * x >= z) * base
}
function Fan({ s, times, left, right, unit, index, onPick, maximum }) {
  const { L } = s
  const id = useId().replace(/[^a-z0-9]/gi, '')
  const height = 151,
    origin = 48,
    width = 388,
    pad = 16
  const x = (i) => origin + (width * times[i]) / 120
  const y = (value) => pad + (height - pad) * (1 - value / maximum)
  const trace = (data, k) => data.map((a, i) => [x(i), y(a[k])].join(','))
  const band = (data) =>
    'M' + trace(data, 2).join(' L') + ' L' + trace(data, 0).reverse().join(' L') + 'Z'
  const move = (e) => {
    const rect = e.currentTarget.getBoundingClientRect()
    const hit = (454 * (e.clientX - rect.left)) / Math.max(rect.width, 1)
    const next = times.reduce((v, _, i) => (Math.abs(hit - x(i)) < Math.abs(hit - x(v)) ? i : v), 0)
    onPick(next)
  }
  return (
    <svg
      viewBox="0 0 454 182"
      className="evo-plot"
      role="img"
      aria-label={L(
        '不處理和施工後的中位數及第 5 至 95 百分位',
        'No action and intervention. Medians with 5th to 95th percentiles.',
      )}
      onPointerDown={(e) => {
        e.currentTarget.setPointerCapture(e.pointerId)
        move(e)
      }}
      onPointerMove={(e) => {
        if (e.buttons) move(e)
      }}
    >
      <defs>
        <linearGradient id={id + 'b'} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--blue)" stopOpacity=".25" />
          <stop offset="100%" stopColor="var(--blue)" stopOpacity=".055" />
        </linearGradient>
      </defs>
      {[0, 0.5, 1].map((f) => (
        <g key={f}>
          <line
            x1={origin}
            x2={origin + width}
            y1={y(maximum * f)}
            y2={y(maximum * f)}
            stroke="var(--line)"
            strokeWidth="1.2"
          />
          <text x={origin - 9} y={y(maximum * f) + 4} textAnchor="end">
            {num(maximum * f, maximum < 2 ? 2 : maximum < 20 ? 1 : 0)}
          </text>
        </g>
      ))}
      {[0, 30, 60, 90, 120].map((t) => (
        <text key={t} x={origin + (width * t) / 120} y="174" textAnchor="middle">
          {t ? '+' + t : L('現在', 'Now')}
        </text>
      ))}
      <path d={band(left)} fill="var(--hot)" opacity=".105" />
      <path d={band(right)} fill={'url(#' + id + 'b)'} />
      {[left, right].map((d, k) => (
        <path
          key={k}
          d={'M' + trace(d, 1).join(' L')}
          stroke={k ? 'var(--blue)' : 'var(--hot)'}
          strokeWidth="2.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeDasharray={k ? 'none' : '5 5'}
          fill="none"
        />
      ))}
      <line
        x1={x(index)}
        x2={x(index)}
        y1={pad - 5}
        y2={height}
        stroke="var(--mid)"
        strokeWidth="1.1"
        opacity=".55"
      />
      {[left, right].map((d, k) => (
        <circle
          key={k}
          r="4.4"
          cx={x(index)}
          cy={y(d[index][1])}
          stroke="var(--surface)"
          strokeWidth="1.8"
          fill={k ? 'var(--blue)' : 'var(--hot)'}
        />
      ))}
    </svg>
  )
}
export function Evolution({ s, a }) {
  const { L, outlook: o, drain } = s
  const d = o.evolution
  const [site, setSite] = useState(Math.max(0, d.sites.indexOf(s.active)))
  const [scenario, setScenario] = useState(s.which && s.which !== 'wait' ? s.which : o.recommended)
  const [metric, setMetric] = useState('severity')
  const [at, setAt] = useState(d.times.length - 1)
  const times = d.times
  const choices = {
    severity: drain ? L('堵塞程度', 'Blockage') : L('漏水程度', 'Severity'),
    impact: drain ? L('積水深度', 'Depth') : L('漏水量', 'Leak rate'),
    volume: drain ? L('累計溢流', 'Spill') : L('累計失水', 'Loss'),
  }
  const unit = metric === 'severity' ? '%' : metric === 'impact' ? d.impactUnit : d.volumeUnit
  const ref = d.plans.wait[metric][site],
    arm = d.plans[scenario][metric][site]
  const max = metric === 'severity' ? 100 : nice(Math.max(...ref.flat(), ...arm.flat(), 0.01))
  const digits = max <= 1 ? 3 : max <= 10 ? 2 : 1
  const stats = (v) => num(v, digits)
  const title = (i) => {
    const e = s.net.links[i]
    const item = s.marked.find((v) => v.i === i)
    return (item ? pinName(s, item) + ' · ' : '') + e.id
  }
  return (
    <div className="evo" data-test="fan">
      <div className="evo-selection">
        <select
          value={site}
          aria-label={L('查證位置', 'Verified site')}
          data-test="evolution-site"
          onChange={(e) => setSite(Number(e.target.value))}
        >
          {d.sites.map((i, k) => (
            <option key={i} value={k}>
              {title(i)}
            </option>
          ))}
        </select>
        <button
          className="plain"
          type="button"
          aria-label={L('回到地圖查看', 'Show on map')}
          onClick={() => a.activeSite(d.sites[site], true)}
        >
          <LocateFixed size={17} />
        </button>
      </div>
      <div className="evo-tabs">
        {Object.entries(choices).map(([k, label]) => (
          <button
            key={k}
            type="button"
            aria-pressed={k === metric}
            onClick={() => setMetric(k)}
            data-metric={k}
          >
            {label}
          </button>
        ))}
      </div>
      <div className="evo-caption">
        <span>
          <Activity size={15} />
          {choices[metric]} · {unit}
        </span>
        <TimeChoice
          className="evo-time"
          label={L('局部推演時間', 'Local forecast time')}
          times={times}
          value={times[at]}
          now={L('現在', 'Now')}
          onChange={(t) => setAt(times.indexOf(t))}
        />
      </div>
      <Fan
        s={s}
        times={times}
        left={ref}
        right={arm}
        unit={unit}
        maximum={max}
        index={at}
        onPick={setAt}
      />

      <div className="evo-values">
        {[ref, arm].map((data, k) => (
          <div key={k}>
            {k ? (
              <select
                aria-label={L('對比方案', 'Compare intervention')}
                data-test="evolution-plan"
                value={scenario}
                onChange={(e) => setScenario(e.target.value)}
              >
                {o.choices.slice(1).map((c) => (
                  <option value={c.id} key={c.id}>
                    {planName(c.id, L)}
                  </option>
                ))}
              </select>
            ) : (
              <span>{planName('wait', L)}</span>
            )}
            <strong>
              {stats(data[at][1])} <small>{unit}</small>
            </strong>
            <small>
              {stats(data[at][0])}–{stats(data[at][2])} {unit}
            </small>
          </div>
        ))}
      </div>
      <p className="dialog-tip">
        {L(
          '曲線為中位數，色帶為第 5 至 95 百分位。根據到場量測推演 ',
          'Lines show medians. Bands span the 5th–95th percentiles of ',
        )}
        {d.particles}
        {L(
          ' 條模擬路徑。地圖維持全港 30 分鐘推演。',
          ' simulated paths based on field readings. The city map covers 30 min.',
        )}
      </p>
      <details>
        <summary>{L('模型與限制', 'Model and limits')}</summary>
        <p className="dialog-tip">
          {drain
            ? L(
                '以推斷的來水驅動局部蓄水模型，考慮淤積、沖刷、預報偏差、疏通殘留和泵組衰減。相鄰入口可能重疊，不能加總。',
                'A local storage model uses inferred incoming flows and simulates deposition, scour, rain uncertainty, residual debris and pump wear. Adjacent sites can overlap.',
              )
            : L(
                '使用供水模擬的局部壓力，考慮裂口擴張、需求誤差與維修殘留。',
                'Local simulated pressure drives leak growth, uncertain demand and imperfect repairs.',
              )}{' '}
          {L(
            '30 分鐘後以末段水力狀態為參考。此合成情境未以現場資料校準，與全港模型數值可有差異。',
            'After 30 min the last hydraulic boundary is the reference. These local scenarios can differ from the city model and have no field calibration.',
          )}
        </p>
      </details>
      <button type="button" className="plain evo-preview" onClick={() => a.preview(scenario)}>
        {L('在地圖預覽', 'Preview on map')} · {planName(scenario, L)}
        <ChevronRight size={15} />
      </button>
    </div>
  )
}
