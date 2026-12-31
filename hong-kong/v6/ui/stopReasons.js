// Only facts in the locked diagnosis (or the public transcript for older runs).
// No world, answer, hidden noise tier or judge controls are accepted here.
export function limits(p, interrupted = false) {
  if (!['partial', 'uncertain'].includes(p.status)) return []
  if (Array.isArray(p.limitations) && p.limitations.length) return p.limitations
  if (!p.readings) return [{ kind: 'no-data' }]
  const reasons = []
  if (interrupted) reasons.push({ kind: 'interrupted' })
  if (p.unknown > 0 && p.available != null && p.meters > p.available)
    reasons.push({ kind: 'coverage', stations: p.meters - p.available, links: p.unknown })
  else if (p.unknown > 0) reasons.push({ kind: 'sparse', links: p.unknown })
  if (p.actions >= 204) reasons.push({ kind: 'budget', limit: 204 })
  if (p.omitted != null && p.omitted > 0.005)
    reasons.push({ kind: 'risk', estimate: p.omitted, limit: 0.005 })
  if (p.confidence != null && p.confidence < 0.95)
    reasons.push({ kind: 'confidence', estimate: p.confidence, limit: 0.95 })
  if (!reasons.length) reasons.push({ kind: 'legacy' })
  return reasons
}

const fmt = (n) => n.toLocaleString('en-US')
const percent = (v, target) => {
  let places = 2
  while (places < 6 && (v * 100).toFixed(places) === (target * 100).toFixed(places)) places++
  return Number((v * 100).toFixed(places)) + '%'
}
export function reasonText(row, en, links = []) {
  const L = (a, b) => (en ? b : a)
  const { kind, estimate, limit, count } = row
  switch (kind) {
    case 'no-data':
      return L(
        '初查未收到任何讀數，無法判斷是否有異常。',
        'No initial readings arrived. Faults cannot be assessed.',
      )
    case 'interrupted':
      return L(
        '讀數在檢查完成前中斷，剩餘位置未能查證。',
        'The sensor feed stopped before the remaining checks could finish.',
      )
    case 'coverage':
      return L(
        fmt(row.stations) + ' 個測站未回應，' + fmt(row.links) + ' 段初查缺測，無法排除其他異常。',
        fmt(row.stations) +
          ' stations did not respond. ' +
          fmt(row.links) +
          ' links lacked first-scan readings.',
      )
    case 'mobile-cap':
      return L(
        '已用盡 ' + limit + ' 次補測，覆蓋 ' + count + ' 處，其他缺測段仍待確認。',
        'All ' + limit + ' mobile readings were used across ' + count + ' locations. Gaps remain.',
      )
    case 'mobile-open':
      return L(
        '仍有 ' + count + ' 處到場讀數未能排除微弱異常。',
        'Inconclusive mobile readings at ' + count + ' locations cannot exclude a weak fault.',
      )
    case 'sparse':
      return L(
        fmt(row.links) + ' 段沒有直接觀測，無法確認全網狀況。',
        fmt(row.links) + ' links lack direct measurements. Other faults remain possible.',
      )
    case 'repeat': {
      const id = links[row.site]?.id || '#' + (row.site + 1)
      const name = count > 1 ? L(id + ' 等 ' + count + ' 處', id + ' and ' + (count - 1) + ' more') : id
      return L(
        name + ' 已檢查 ' + row.visits + ' 次，讀數仍偏高，無法排除微弱異常。',
        name +
          ' still showed elevated readings after ' +
          row.visits +
          ' checks. A weak fault remains possible.',
      )
    }
    case 'risk':
      return L(
        '估計漏檢風險 ' + percent(estimate, limit) + '，高於 ' + fmt(limit * 100) + '% 上限。',
        'Estimated miss risk is ' +
          percent(estimate, limit) +
          ', above the ' +
          fmt(limit * 100) +
          '% limit.',
      )
    case 'confidence':
      return L(
        '整組定位信心 ' + percent(estimate, limit) + '，未達 ' + fmt(limit * 100) + '% 門檻。',
        'Confidence in the entire set is ' +
          percent(estimate, limit) +
          ', below the ' +
          fmt(limit * 100) +
          '% threshold.',
      )
    case 'unconfirmed':
      return L(
        '尚有 ' + count + ' 處疑點缺少到場讀數。',
        count + (count === 1 ? ' suspect site lacks' : ' suspect sites lack') + ' an on-site reading.',
      )
    case 'control':
      return L(
        '尚未取得正常管段的獨立對照讀數。',
        'No independent normal reading was available for comparison.',
      )
    case 'too-many':
      return L(
        '疑似異常有 ' + count + ' 處，超過每輪 ' + limit + ' 處上限。',
        count + ' possible faults exceed the ' + limit + '-site limit.',
      )
    case 'budget':
      return L(
        '已用完本輪 ' + limit + ' 步檢查額度。',
        'The ' + limit + '-step inspection budget was exhausted.',
      )
    case 'screen':
      return L(
        '初查後仍有過多可疑管段，無法逐一查證。',
        'Too many candidates remained after the survey to verify individually.',
      )
    case 'consistency':
      return L(
        '實測與模型預期未通過一致性檢查，暫不能確認整組位置。',
        'Readings did not pass the model consistency check. The complete set remains uncertain.',
      )
    default:
      return L(
        '本輪未能排除其他異常，舊紀錄沒有更詳細的停止原因。',
        'Other faults remain possible. This older record has no detailed stop reason.',
      )
  }
}
