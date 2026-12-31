import React from 'react'
import { Network } from 'lucide-react'

const number = (x) => x.toLocaleString('en-US')
const ratio = (x, total) => {
  if (!total) return '—'
  const v = (100 * x) / total
  return v > 99.94 && x < total ? '<100%' : Number(v.toFixed(1)) + '%'
}
const modelLabel = (k, en) =>
  ({
    adaptive: 'Adaptive',
    hybrid: en ? 'Hybrid' : '混合推理',
    graph: 'GraphSAGE',
    search: en ? 'Mobile search' : '移動補測',
    unknown: en ? 'Awaiting data' : '等候量測',
  })[k]

export function selectionReason(s, en) {
  const L = (a, b) => (en ? b : a)
  const overrides = {
    supplement: L(
      '初查有缺口或波動較大，正向在線測站補取水力讀數。',
      'Checking hydraulic channels after gaps or high dispersion in the first scan.',
    ),
    fieldOnly: L(
      '只有水力量測，沿連通管段搜尋。',
      'Only hydraulic readings are available. Follow connected links.',
    ),
    empty: L('沒有有效讀數，保留未知。', 'No readings to support a diagnosis.'),
    interrupted: L('量測中斷，保留已有結果。', 'The feed stopped. Retaining the evidence received.'),
    buffered: L('延遲較高，重複時段只計一次。', 'High delay. Buffered readings count once.'),
    drift: L('跨時段波動較大，優先到場查證。', 'Large changes across epochs warrant a direct check.'),
  }
  if (overrides[s.reason]) return overrides[s.reason]
  if (s.reason === 'repeat' && s.method === 'search')
    return L('現場證據有分歧，改用獨立複查。', 'An inconclusive reading warrants a repeat visit.')
  if (s.reason === 'confirmed' && s.added > 0)
    return L(
      '已確認新位置，重新評估未解釋的訊號。',
      'A new site was confirmed. Reassessing the remaining signal.',
    )
  return {
    adaptive: L(
      '本區可直接量測，以雙管段讀數查證。',
      'Use paired measurements where local coverage is sufficient.',
    ),
    hybrid:
      s.reason === 'noise'
        ? L(
            '量測波動較高，結合管網關係安排複查。',
            'High dispersion. Use network context to prioritise repeats.',
          )
        : L(
            '覆蓋不均，結合量測與相鄰管段安排查證。',
            'Uneven coverage. Combine measurements and connected links to choose visits.',
          ),
    graph: L(
      '本區測站稀疏，沿管網搜尋後到場確認。',
      'Sparse readings. Search the network and confirm on site.',
    ),
    search: L(
      '鄰近訊號未能定位，調派隊伍補測。',
      'Nearby signals are ambiguous. Take a mobile reading.',
    ),
    unknown: L('暫無可用證據。', 'No usable evidence yet.'),
  }[s.method]
}

export function ModelEvidence({ selection: s, en, detail = false, compact = false, current = false }) {
  if (!s || !s.available) return null
  const L = (a, b) => (en ? b : a)
  const metric = [
    [L('測站回應', 'Responding'), ratio(s.available, s.stations)],
    [L('鄰域覆蓋', 'Network reach'), ratio(s.spatial, s.links)],
    [L('估算雜訊', 'Est. noise'), s.noise == null ? '—' : s.noise.toFixed(2) + '×'],
  ]
  if (s.generation===6 && compact && !detail)
    return <small className="six-meta" data-test="model-summary" data-method={s.method}>
      {metric[0][1]} {L('測站回應','responding')} · {metric[2][1]} {L('估算雜訊','est. noise')}
      {s.added>0 && <> · {L('補查確認','Mobile confirmations')} {s.added}</>}
    </small>
  const groups = Object.entries(s.experts).filter(([, n]) => n > 0)
  return (
    <div
      className={'model-evidence' + (compact ? ' model-compact' : '')}
      data-test={detail ? 'model-step' : 'model-summary'}
      data-method={s.method}
    >
      {!current && (
        <div className="model-title">
          <Network size={15} strokeWidth={1.9} aria-hidden="true" />
          <b>{modelLabel(s.method, en)} + ExactBelief</b>
          {s.extra > 0 && (
            <small>
              {L('補測', 'Mobile')} {s.extra}/{s.limit}
            </small>
          )}
        </div>
      )}
      {!current && (!compact || detail) && (
        <div className="model-metrics">
          {metric.map(([label, value]) => (
            <span key={label}>
              <b>{value}</b>
              <small>{label}</small>
            </span>
          ))}
        </div>
      )}
      {!current && !compact && <p>{selectionReason(s, en)}</p>}
      {compact && s.added > 0 && (
        <small>
          {en
            ? 'Confirmed on site after no station reply · ' + s.added
            : '初查未回應，另經到場確認 ' + s.added + ' 處'}
        </small>
      )}
      {detail && (
        <>
          <small>
            {number(s.available)} / {number(s.stations)}{' '}
            {L(
              '站回應。鄰域覆蓋包括直接回應和相連一段的範圍。',
              'stations replied. Reach includes responding links and their immediate neighbours.',
            )}
          </small>
          {s.generation===6 && <>
            <small>{L('延後採樣','Late sampling')} · {s.timed} {L('次','visits')} · {L('未直接量測或排除','Still unresolved')} {number(s.blindLinks)}</small>
            {s.belief && <small>{L('異常估計 · 90% 後驗區間','Estimated faults · 90% posterior interval')} {s.belief.low}–{s.belief.high}
              {s.belief.scope==='responding-plus-confirmed' && <><br/>{L('只計回應區及另經補查確認的異常。失聯區總數仍未知。','Includes responding areas and confirmed mobile findings. The total in unobserved areas remains unknown.')}</>}
            </small>}
            {s.channel==='pulse' && <small>
              {L('主動水力測試 · 只使用有回應的測站。','Active hydraulic test using responding stations only.')}
              {s.attentionUsed && <><br/>{L('選點依據','Visit ranking')} · {({
                mixture:L('多模型加權','Weighted models'), graph:L('管網關係','Graph'),
                temporal:L('時序與鄰站反應','Time series and neighbours'), physics:L('水力特徵','Hydraulic features'),
                frozen:L('綜合排序','Combined ranking'), hybrid:L('混合推理','Hybrid'), response:L('水力反應','Measured response')
              })[s.acquisition]}</>}
              {s.acquisition==='mixture' && s.weights?.length===3 && <><br/>
              {L('選點權重 · 水力 / 管網 / 時間','Ranking weights · physics / graph / time')} {s.weights.map(x=>Math.round(100*x)+'%').join(' / ')}</>}
            </small>}
            {s.queue?.length>0 && <small>{L('虛線圈為候選補查位置，尚未確認。','Dashed rings are proposed mobile checks only.')}</small>}
          </>}
          {s.region != null && (
            <small>
              {L('當前水力分區', 'Hydraulic group')} #{number(s.region + 1)} ·{' '}
              {L('已更改策略', 'Reassignments')} {s.reassigned}
            </small>
          )}
          <div className="expert-list">
            {groups.map(([name, n]) => (
              <div key={name}>
                <span>{name === 'unknown' ? L('無訊號', 'No coverage') : modelLabel(name, en)}</span>
                <b>{number(n)}</b>
              </div>
            ))}
          </div>
          <small>
            {number(s.groups)}{' '}
            {L('個水力分區，按管網連通性分配。', 'hydraulic groups assigned by connectivity.')}
          </small>
          {s.fusionUpdates > 0 && (
            <small>
              {L('水力與圖模型聯合排序', 'Hydraulic and graph reranking')} · {s.fusionUpdates}{' '}
              {L('次', 'passes')}
            </small>
          )}
          {s.repeatBatches > 0 && (
            <small>
              {L('額外脈衝批次', 'Extra pulse batches')} {s.repeatBatches} ·{' '}
              {L('測站複測', 'Station retests')} {number(s.repeatStations)}
            </small>
          )}
          {s.telemetry > 0 && (
            <>
              <small>
                {L('水力測點', 'Hydraulic sensors')} {number(s.telemetry)} ·{' '}
                {L('有效時段合計', 'Distinct epochs')} {number(s.epochs)}
              </small>
              <small>
                {L('平均延遲', 'Mean lag')} {s.lag.toFixed(2)} {L('個時段', 'epochs')} ·{' '}
                {L('變動幅度', 'Change proxy')} {s.drift == null ? '—' : s.drift.toFixed(2) + ' σ'}
              </small>
              <small>
                {L(
                  '圖模型只決定檢查順序。故障機率只由獨立量測更新。',
                  'Graph scores order visits. Only measurement evidence updates fault probabilities.',
                )}
              </small>
            </>
          )}
        </>
      )}
    </div>
  )
}
