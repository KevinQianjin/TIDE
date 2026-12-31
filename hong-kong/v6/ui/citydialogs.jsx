import React, { useEffect, useState, useRef, useMemo } from 'react'
import { MapHelp } from './mapGuide'
import {
  Sheet,
  IconButton,
  Search,
  ChevronRight,
  Check,
  ArrowUpRight,
  MapPin,
  Plus,
  X,
  Trash2,
  Info,
  SlidersHorizontal,
  CloudRain,
  LocateFixed,
  RefreshCw,
  Sun,
  Moon,
  FileText,
  Clock,
  ShieldCheck,
  Waves,
  LoaderCircle,
  ArrowRight,
  Activity,
  Focus,
  Action,
  Segment,
  ExternalLink,
  Droplet,
  CircleAlert,
} from './glasskit'
import { Evolution, FieldEvidence } from './evolution'
import { planName, purpose } from './citypanels'
import {
  nameOf,
  pinName,
  districtOf,
  probability,
  listNumber as num,
  stamp,
  routeById,
  inside,
  keyboardMatch,
} from './citygeo'

function KeyVal({ name, value }) {
  return (
    <div className="line2 fact">
      <span>{name}</span>
      <b>{value}</b>
    </div>
  )
}
function Line({ title, note, active = false, onClick, icon: Icon = MapPin, extra, tag }) {
  return (
    <div className={'finder-result ' + (active ? 'active' : '')}>
      <button className="finder-main" onClick={onClick} type="button">
        <Icon size={17} />
        <span className="stack">
          <strong>{title}</strong>
          {note && <small>{note}</small>}
        </span>
        {tag && <b>{tag}</b>}
        {active ? <Check size={15} /> : <ChevronRight size={14} />}
      </button>
      {extra}
    </div>
  )
}
function Find({ s, a }) {
  const { L, net, en, edit } = s
  const [q, setQ] = useState('')
  const ref = useRef()
  useEffect(() => {
    const t = setTimeout(() => ref.current?.focus(), 80)
    return () => clearTimeout(t)
  }, [])
  const results = useMemo(() => {
    const key = keyboardMatch(q)
    const res = [],
      seen = new Set()
    const places = [
      [114.1582, 22.2819, '中環', 'Central', 15, 'DIS'],
      [114.1724, 22.3004, '尖沙咀', 'Tsim Sha Tsui', 15, 'DIS'],
      [114.1894, 22.382, '沙田', 'Sha Tin', 15, 'DIS'],
      [113.941, 22.289, '東涌', 'Tung Chung', 15, 'DIS'],
      [114.0287, 22.4448, '元朗市中心', 'Yuen Long', 15, 'DIS'],
      [114.2731, 22.382, '西貢市中心', 'Sai Kung Town', 15, 'DIS'],
      ...(key
        ? [
            [113.97523, 22.39381, '屯門', 'Tuen Mun', 15, 'DIS'],
            [114.1732, 22.2774, '灣仔', 'Wan Chai', 15, 'DIS'],
            [114.1545, 22.254, '香港島', 'Hong Kong Island', 12, 'admin'],
            [114.1821, 22.323, '九龍', 'Kowloon', 12, 'admin'],
            [113.938, 22.256, '大嶼山', 'Lantau Island', 12, 'admin'],
            [114.0436, 22.4522, '東成里', 'Tung Shing Lei', 15, 'VIL'],
            [114.0289585, 22.4456015, '福德街', 'Fook Tak Street', 16, 'rd'],
            ...s.data.focus,
          ]
        : []),
    ]
    function add(title, note, point, zoom = 17.5, i, rank = 2, worksite) {
      const k =
        worksite?.code ??
        (i != null ? 'id' + i : title + Math.round(point[0] * 1000) + '.' + Math.round(point[1] * 1000))
      if (seen.has(k)) return
      seen.add(k)
      res.push({ name: title, note, point, zoom, i, key: k, rank, worksite })
    }
    if (key) {
      const digits = q
        .trim()
        .split(/[,，\s]+/)
        .map(Number)
      if (digits.length === 2 && digits.every(Number.isFinite)) {
        const pt = digits[0] < 50 ? digits.reverse() : digits
        if (inside(pt, net.q)) {
          add(
            pt[1].toFixed(6) + '° N · ' + pt[0].toFixed(6) + '° E',
            L('香港境內座標', 'Hong Kong coordinate'),
            pt,
            17.7,
            null,
            -5,
          )
          // An accepted coordinate is unambiguous. Avoid scanning 135,248 link IDs.
          return res
        }
      }
      if (!s.drain)
        for (const item of s.data.reservoirs) {
          const match =
            item.name.some((n) => keyboardMatch(n).includes(key)) ||
            item.code.toLowerCase().startsWith(key)
          if (match)
            add(
              nameOf(item.name, en),
              item.code + ' · ' + L('水務署淡水配水庫', 'WSD service reservoir'),
              item.point,
              16,
              item.i,
              item.code.toLowerCase() === key ? -3 : 0,
            )
        }
      if (!s.drain)
        for (const item of s.data.waterworks) {
          if (item.reservoir) continue
          const names = item.name.map(keyboardMatch)
          const code = keyboardMatch(item.code)
          if (names.some((n) => n.includes(key)) || code === key)
            add(
              nameOf(item.name, en),
              item.code + ' · ' + L('水務署位置參考', 'WSD · location only'),
              item.point,
              item.kind === 'RV'
                ? item.capacity > 45
                  ? 12.3
                  : item.capacity > 3
                    ? 13.25
                    : 14.35
                : item.kind === 'TW'
                  ? 16.1
                  : 16.9,
              null,
              code === key || names.includes(key) ? -3 : 0,
              item,
            )
        }
      const exact = net.byID.get(q.trim().toUpperCase())
      if (/^[a-z0-9]+$/.test(key))
        for (const e of exact != null ? [net.links[exact]] : net.links) {
          const id = e.id.toLowerCase()
          if (id.includes(key)) {
            const route = routeById(net, e.i)
            if (route)
              add(
                e.id,
                nameOf(e.name, en) + ' · ' + e.d + ' mm',
                route.point,
                18,
                e.i,
                id === key ? -3 : id.startsWith(key) ? 1 : 4,
              )
          }
          if (res.length >= 80 && net.byID.get(q.toUpperCase()) == null) break
        }
    }
    for (const p of key ? places.concat(s.data.places) : places) {
      const t = p[en ? 3 : 2] || p[2],
        n = p[en ? 2 : 3]
      const z = keyboardMatch(p[2]),
        eng = keyboardMatch(p[3])
      if (key && !z.includes(key) && !eng.includes(key)) continue
      if (!inside([p[0], p[1]], net.q)) continue
      add(
        t,
        n,
        [p[0], p[1]],
        p[5] === 'admin' ? 12.8 : p[5] === 'rd' ? 17.75 : ['DIS', 'TOW'].includes(p[5]) ? 14.9 : 16.75,
        null,
        key === z || key === eng ? -2 : eng.startsWith(key) || z.startsWith(key) ? 0 : 2,
      )
    }
    return res.sort((a, b) => a.rank - b.rank).slice(0, 24)
  }, [q, net, en])
  function pick(r) {
    const reservoir = !s.drain && r.i != null && s.data.reservoirs.find((item) => item.i === r.i)
    a.openView(reservoir ? { ...r, reservoir } : r)
  }
  function add(r) {
    const pin = routeById(net, r.i)
    if (!pin) return
    if (s.sites.some((e) => e.i === r.i)) return a.activeSite(r.i, true)
    a.add(pin)
    a.zoomTo(pin.point, 17.5)
  }
  return (
    <>
      <div className="city-search">
        <Search size={18} />
        <input
          ref={ref}
          value={q}
          placeholder={L('地名、管段編號或經緯度', 'Place, link ID or coordinates')}
          aria-label={L('搜尋地圖', 'Search map')}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.nativeEvent.isComposing && results[0]) pick(results[0])
          }}
          onChange={(e) => setQ(e.target.value)}
        />
        {q && (
          <IconButton
            label={L('清除搜尋', 'Clear search')}
            icon={X}
            size={15}
            onClick={() => setQ('')}
          />
        )}
      </div>
      <p className="dialog-tip">
        {edit && s.sites.length >= 96
          ? L(
              '已達 96 點上限。仍可搜尋，移除一點後可再新增。',
              'All 96 pins are in use. You can still search or remove a pin before adding another.',
            )
          : edit
            ? L(
                '地名和座標只供定位。搜尋管段編號後按 ＋ 標記。',
                'Places and coordinates locate the map. Use + on a pipe ID to mark a fault.',
              )
            : L('搜尋不會中斷目前的診斷。', 'Search keeps the current case open.')}
      </p>
      <div className="dialog-scroll">
        {results.map((r) => (
          <Line
            key={r.key}
            title={r.name}
            note={r.note}
            onClick={() => pick(r)}
            icon={r.i != null ? Activity : MapPin}
            extra={
              edit &&
              r.i != null &&
              net.links[r.i]?.id === r.name &&
              s.sites.length < 96 && (
                <IconButton
                  label={L('加異常點', 'Add fault') + ' · ' + r.name}
                  icon={Plus}
                  onClick={() => add(r)}
                />
              )
            }
          />
        ))}
        {!results.length && (
          <p>
            {L(
              '找不到相符地點。可輸入 22.445, 114.029。',
              'No match in Hong Kong. Try 22.445, 114.029.',
            )}
          </p>
        )}
      </div>
    </>
  )
}
function Points({ s, a }) {
  const { L, en, edit, net } = s
  const all = edit ? s.sites : s.marked
  const group = s.pointGroup
  const sites = group ? all.filter((o) => group.includes(o.i)) : all
  return (
    <>
      <div className="line2 dialog-bar">
        <button
          type="button"
          className="plain"
          onClick={() => {
            a.open('')
            a.locateAll()
          }}
        >
          <Focus size={15} />
          {L('顯示全部', 'Fit all')}
        </button>
        <span>
          {group ? (
            <button className="plain" type="button" onClick={() => a.open('points')}>
              {L('查看全部', 'All pins')} · {all.length}
            </button>
          ) : (
            <>
              {sites.length}
              {edit ? ' / 96' : ''}
            </>
          )}
        </span>
      </div>
      {group && (
        <p className="dialog-tip">
          {L(
            '這組有 ' + sites.length + ' 個點，點選可查看個別位置。',
            sites.length + ' pins at this location. Select one to see details.',
          )}
        </p>
      )}
      {!sites.length && (
        <p className="dialog-tip">
          {L('點選圖上管段，或搜尋管段編號後按 ＋。', 'Tap a mapped line or use + on a pipe ID.')}
        </p>
      )}
      <div className="dialog-scroll">
        {sites.map((r, j) => {
          const e = net.links[r.i]
          const note = (districtOf(s, r) ? districtOf(s, r) + ' · ' : '') + e.id
          return (
            <Line
              key={r.i}
              title={(r.displayNo ?? (group ? all.indexOf(r) : j) + 1) + ' · ' + pinName(s, r)}
              note={note}
              tag={
                r.uncertain
                  ? L('未查證', 'Open')
                  : r.retested
                    ? L('未檢出', 'Not detected')
                    : r.fixed
                      ? '✓'
                      : (edit ? r.level : '≈' + Math.round(r.mu)) + '%'
              }
              onClick={() => a.activeSite(r.i, true)}
              extra={
                edit && (
                  <IconButton
                    label={L('移除', 'Remove') + ' ' + e.id}
                    icon={Trash2}
                    onClick={() => a.remove(r.i)}
                    size={16}
                  />
                )
              }
            />
          )
        })}
      </div>
      {edit && (
        <Action
          alt
          icon={Search}
          onClick={() => a.open('search')}
          label={L('搜尋位置', 'Find a location')}
        />
      )}
    </>
  )
}
function Layers({ s, a }) {
  const L = s.L
  const toggles = [
    ['pipes', L('水務網絡', 'Water network')],
    ['names', L('地名與路名', 'Place and street names')],
    ['relief', L('地形與等高線', 'Relief and contours')],
    [
      'infrastructure',
      s.drain
        ? L('井口及渠務設施', 'Inlets and structures')
        : L('水務設施及消防栓', 'Waterworks and hydrants'),
    ],
  ]
  return (
    <>
      <Segment
        className="loads"
        label={L('地圖外觀', 'Map appearance')}
        value={s.night ? 'dark' : 'light'}
        options={[
          ['light', L('淺色', 'Light'), Sun],
          ['dark', L('深色', 'Dark'), Moon],
        ]}
        onChange={(v) => {
          if ((v === 'dark') !== s.night) a.toggle('night')
        }}
      />
      {toggles.map(([k, t]) => (
        <button
          type="button"
          key={k}
          className="toggle"
          role="switch"
          aria-checked={s[k]}
          onClick={() => a.toggle(k)}
        >
          {t}
          <i />
        </button>
      ))}
      <div className="map-guide">
        <KeyVal
          name={
            <>
              <i className="line-key" />
              {s.drain ? L('已收錄渠段', 'Mapped drainage') : L('模型供水管', 'Assumed water mains')}
            </>
          }
          value={num(s.net.links.length)}
        />
        {!s.drain && (
          <KeyVal
            name={L('淡水配水庫 · 綠點', 'Service reservoirs · green')}
            value={num(s.data.reservoirs.length)}
          />
        )}
        {!s.drain && (
          <KeyVal
            name={L('水務設施參考 · 方框', 'Other WSD sites · squares')}
            value={num(s.data.waterworks.length - s.data.reservoirs.length)}
          />
        )}
        {!s.drain && (
          <KeyVal
            name={L('元朗詳圖 · H / S', 'Yuen Long detail · H / S')}
            value={L('淡水 / 海水', 'Fresh / sea water')}
          />
        )}
        {s.drain && (
          <KeyVal
            name={
              <>
                <i className="depth-key" />
                {L('水深', 'Depth')}
              </>
            }
            value="1 – 50+ cm"
          />
        )}
        {!s.drain && (
          <KeyVal
            name={
              <>
                <i className="pressure-key" />
                {L('壓力水頭', 'Pressure head')}
              </>
            }
            value="&lt;15 – 40+ m"
          />
        )}
        <p className="dialog-tip">
          {L('放大後可查看更多設施和水流方向。', 'Zoom in for infrastructure and flow direction.')}
        </p>
      </div>
      <Action
        alt
        icon={Focus}
        label={L('查看全港', 'Fit Hong Kong')}
        onClick={() => {
          a.open('')
          a.home()
        }}
      />
    </>
  )
}
function Weather({ s, a }) {
  const { L, profile } = s
  return (
    <>
      <Line
        title={L('自訂降雨', 'Custom rainfall')}
        note={L('全港雨強及局部雨區', 'Base intensity and local showers')}
        active={!profile}
        onClick={() => a.selectProfile(null)}
        icon={SlidersHorizontal}
      />
      <p className="dialog-tip">
        {L(
          '下列資料按香港時間顯示。網格預報取首 30 分鐘，雨量站採用過去一小時觀測。',
          'Hong Kong time. Grids use the first 30 forecast minutes. Gauges use the past hour.',
        )}
      </p>
      {s.snapshots
        .slice()
        .sort((a, b) => b.issued.localeCompare(a.issued))
        .map((q) => {
          const peak = Math.max(...q.samples.map((v) => v[2])) * (q.observed ? 1 : 2)
          return (
            <Line
              key={q.name + q.issued}
              icon={q.observed ? Droplet : CloudRain}
              title={
                q.observed
                  ? L('天文台雨量站', 'HKO gauges')
                  : q.name === 'archive4'
                    ? L('歷史雨帶 · 天文台', 'HKO · archived rain band')
                    : q.name.startsWith('archive')
                      ? L('歷史網格預報', 'Archived nowcast')
                      : L('天文台網格快照', 'HKO grid snapshot')
              }
              note={stamp(q.issued) + ' HKT · ' + num(peak, 1) + ' mm/h ' + L('最高', 'max')}
              active={q.name === profile?.name && q.issued === profile?.issued}
              onClick={() => a.selectProfile(q)}
            />
          )
        })}
      <Action
        label={L('從天文台更新', 'Refresh from HKO')}
        alt
        icon={RefreshCw}
        busy={s.updating}
        onClick={a.refresh}
      />
    </>
  )
}

export function Evidence({ s, a }) {
  const { report: r, L, net } = s
  if (!r) return null
  const info = r.evidence.filter((q) => q.positive)
  const at = (i) => net.links[i]
  return (
    <>
      <p className="dialog-tip">
        {r.profile === 'sparse'
          ? L(
              '圖模型只排列檢查順序。每個確認點都須通過獨立到場量測。缺失訊號無法排除故障。',
              'Graph scores set visit order. Each confirmation requires independent field readings. Missing data cannot exclude faults.',
            )
          : r.profile
            ? L(
                '收集在線測站讀數後，按訊號及累積漏檢風險複掃。每次脈衝及到場查證均計入成本。',
                'After polling online stations, signals and cumulative risk determine rescans. Every pulse and site visit is charged.',
              )
            : L(
                '診斷程序只接收帶雜訊的虛擬量測。兩次初查各涵蓋全部管段，到場查證另計。',
                'The observer receives only noisy virtual readings. Each of the two sweeps covers every link. Visits are counted separately.',
              )}
      </p>
      {r.profile === 'sparse' ? (
        <FieldEvidence s={s} KeyVal={KeyVal} />
      ) : (
        <KeyVal
          name={r.profile ? L('初查站數', 'Initial survey') : L('全港掃描', 'Network sweeps')}
          value={
            r.profile
              ? r.available != null
                ? num(r.available) + ' / ' + num(r.meters)
                : num(r.sweeps ? r.meters : 0)
              : r.sweeps + ' × ' + num(r.meters) + ' ' + L('組', 'pairs')
          }
        />
      )}
      {!!r.profile && r.profile !== 'sparse' && (
        <>
          {r.scope?.zones > 0 && (
            <KeyVal
              name={L('水力分區 · 管段組', 'Zones · groups')}
              value={num(r.scope.zones) + ' · ' + num(r.scope.groups)}
            />
          )}
          <KeyVal
            name={L('第二輪複掃', 'Reverse sweep')}
            value={num(r.reverse) + ' · ' + num((100 * r.reverse) / (r.available || r.meters), 1) + '%'}
          />
          {r.gates > 0 && (
            <KeyVal
              name={L('局部脈衝 · 免到場', 'Pulses · visits avoided')}
              value={num(r.gates) + ' · ' + num(r.protected)}
            />
          )}
          {r.sweeps >= 2 && (
            <KeyVal
              name={L('相對原版站次', 'Reads vs. baseline')}
              value={num((50 * r.channels) / r.meters, 2) + '%'}
            />
          )}
        </>
      )}
      {r.available != null && r.unknown > 0 && (
        <KeyVal name={L('未觀測管段', 'Unobserved links')} value={num(r.unknown)} />
      )}
      <KeyVal name={L('量測站讀數組數', 'Station packets')} value={num(r.channels)} />
      <KeyVal name={L('到場查證', 'On-site checks')} value={r.visits} />
      <KeyVal name={L('模擬成本', 'Simulated cost')} value={num(r.cost, 1)} />
      <KeyVal name={L('量測時間，未計交通', 'Sensing, excludes travel')} value={r.seconds + ' s'} />
      {r.fleet && r.visits > 0 && (
        <>
          <h4>{L('五隊滾動調度', 'Five-crew dispatch')}</h4>
          <KeyVal
            name={L('預計行程 · 完成時間', 'Est. travel · elapsed')}
            value={num(r.fleet.km, 1) + ' km · ' + num(r.fleet.elapsed, 1) + ' min'}
          />
          <KeyVal
            name={L('各隊到場次數', 'Visits by crew')}
            value={r.fleet.units
              .map((q) => String.fromCharCode(64 + q.team) + ' ' + q.visits)
              .join('  ')}
          />
          <p className="dialog-tip">
            {L(
              '以直線距離乘 1.28、時速 28 公里推算。未納入道路、渡輪及實時交通。',
              'Straight-line distance × 1.28 at 28 km/h. Roads, ferries and live traffic are not modelled.',
            )}
          </p>
        </>
      )}
      {r.sweeps > 1 && r.pending?.site !== -3 && r.confidence != null && r.omitted != null && (
        <>
          <KeyVal name={L('整組定位信心', 'Joint confidence')} value={probability(r.confidence, 4)} />
          <KeyVal
            name={L('未納入異常的風險上界', 'Omission risk bound')}
            value={r.omitted < 0.000001 ? '< 0.0001%' : num(r.omitted * 100, 4) + '%'}
          />
          <KeyVal name={L('精算候選組', 'Exact posterior pairs')} value={num(r.evaluated)} />
        </>
      )}
      {info.length > 0 && (
        <>
          <h4>{L('程度估計與 90% 後驗區間', 'Estimated severity and 90% posterior interval')}</h4>
          {info.map((q) => (
            <Line
              key={q.i}
              title={at(q.i).id}
              note={num(q.mu, 1) + '% · ' + q.lo + '–' + q.hi + '%'}
              onClick={() => a.activeSite(q.i, true)}
              tag={'P ' + probability(q.p, 2)}
            />
          ))}
        </>
      )}
      <h4>
        {r.profile === 'sparse'
          ? s.drain
            ? L('到場排量，3 / 6 / 10 秒 · L/s', 'Field discharge at 3 / 6 / 10 s · L/s')
            : L('到場流量，16 / 25 / 36 米水頭 · L/s', 'Field flow at 16 / 25 / 36 m head · L/s')
          : L('量筒水位，3 / 6 / 10 秒 · mm', 'Column levels at 3 / 6 / 10 s · mm')}
      </h4>
      {r.history
        .slice()
        .reverse()
        .map((v, i) => (
          <div className="check-row" key={r.steps - i}>
            <b>{r.steps - i}</b>
            <span className="stack">
              <b>
                {v.site >= 0
                  ? (v.team ? String.fromCharCode(64 + v.team) + ' · ' : '') + at(v.site).id
                  : v.stations
                    ? num(v.stations) +
                      ' ' +
                      (v.site === -4
                        ? L('站 · 標準化中位', 'stations · norm. median')
                        : L('站平均', 'stations'))
                    : L('全港平均', 'Territory mean')}
              </b>
              <small>{purpose(v.purpose, L)}</small>
            </span>
            <span>{v.reading.map((x) => num(x, r.profile === 'sparse' ? 2 : 1)).join(' · ')}</span>
          </div>
        ))}
    </>
  )
}
export function Plans({ s, a }) {
  const { L, outlook: o, drain } = s
  return (
    <>
      <p className="dialog-tip">
        {drain
          ? L(
              '顯示至 +30 分鐘的入口累計溢流，含開始前 3 分鐘的模擬暖機，另列道路積水面積峰值。',
              'Site spill through +30 min includes a 3-minute model warm-up. Road area is the simulated peak.',
            )
          : L(
              '顯示全港 30 分鐘失水量和期末低壓管段數。',
              '30-minute water loss and low-pressure links at the end of the forecast.',
            )}
      </p>
      <div className="city-table">
        <div className="plan-grid head-row">
          <span>{L('方案', 'Plan')}</span>
          <span>m³</span>
          <span>{drain ? 'm²' : L('低壓', 'Low')}</span>
          <span>{L('成本', 'Cost')}</span>
        </div>
        {o.choices.map((c) => (
          <button
            key={c.id}
            className="plan-grid"
            type="button"
            aria-pressed={c.id === s.which}
            data-plan={c.id}
            onClick={() => a.preview(c.id)}
          >
            <span className="stack">
              <strong>{planName(c.id, L)}</strong>
              <small>
                {c.id === (o.decision?.monitor ? 'wait' : o.recommended) ? L('建議 · ', 'Best · ') : ''}
                {c.delay ? '+' + c.delay + ' min' : '—'}
              </small>
              {c.work.length > 0 && (
                <small>
                  {L('預計殘留 ', 'Remaining ')}
                  {c.residual.filter((q) => q.level > 0).length}
                  {L(' 處', '')}
                </small>
              )}
            </span>
            <span>{num(drain ? c.metrics.local : c.metrics.volume, 1)}</span>
            <span>{num(drain ? c.metrics.road : c.metrics.low)}</span>
            <span>{c.cost}</span>
          </button>
        ))}
      </div>
      {o.decision && <div className="city-risk">
        <h3>{L('先處理哪些位置','Site priority')}</h3>
        <div className="city-priority">{o.decision.priority.slice(0,6).map((i,j)=>
          <span key={i}>{j+1} · {s.net.links[i]?.id}</span>)}
          {o.decision.priority.length>6 && <span>+{o.decision.priority.length-6}</span>}
        </div>
        <p className="dialog-tip">{L('各方案相對不處理的 30 分鐘減量，以及各位置第 95 百分位預測的最大值。','30-minute savings vs no action and the largest site P95 estimate.')}</p>
        {o.decision.alternatives.map(x=><div key={x.id} className="city-risk-row">
          <b>{planName(x.id,L)}</b>
          <span>{num(x.marginal,2)} m³</span>
          <span>{num(x.upper,2)} {drain?'cm':'L/s'}</span>
        </div>)}
      </div>}
      <p className="dialog-tip">
        {L(
          '點選方案只會更新預覽。成本為模擬單位，建議同時考慮成效、工期和剩餘風險。',
          'Select a plan to preview it. The recommendation weighs impact, simulated cost, time and remaining risk.',
        )}
      </p>
      <p className="dialog-tip">
        {drain
          ? L(
              '高壓沖洗最多減輕 56 個百分點。機械疏通清除堵塞。加抽水方案會在第 3 分鐘啟動最多三台泵。',
              'Jetting removes up to 56 percentage points. Mechanical clearing removes the blockage. The pump option activates up to three pumps after 3 minutes.',
            )
          : L(
              '止漏夾最多減輕 60 個百分點。分段維修會在較嚴重的位置換管。',
              'Clamps remove up to 60 percentage points. Targeted repair replaces the most affected pipes.',
            )}
      </p>
    </>
  )
}
export function Metrics({ s, a }) {
  const { L, reading: f, choice: c, drain, verified, done, limits, audit } = s
  if (!c || !f) return null
  const m = c.metrics
  return (
    <>
      <p className="dialog-tip">
        {L('研究用合成推演', 'Synthetic scenario')} · {s.outlook.engine} · {num(s.net.links.length)}{' '}
        {L('段', 'links')}
      </p>
      {done && (
        <>
          <h4>{L('執行後驗證', 'Post-action verification')}</h4>
          <KeyVal
            name={L('原診斷完整定位', 'Original exact match')}
            value={verified.match ? L('是', 'Yes') : L('否', 'No')}
          />
          <KeyVal
            name={L('漏檢 / 誤報', 'Missed / extra')}
            value={verified.missed + ' / ' + verified.extra}
          />
          <KeyVal
            name={
              drain
                ? L('預計異常點溢流', 'Expected site spill')
                : L('預計期末漏量', 'Expected end leakage')
            }
            value={num(verified.expected, 3) + (drain ? ' m³' : ' L/s')}
          />
          <KeyVal
            name={L('執行後重算', 'Recomputed')}
            value={num(verified.observed, 3) + (drain ? ' m³' : ' L/s')}
          />
          <KeyVal
            name={L('全港累計體積差', 'Overall volume difference')}
            value={num(verified.volumeError, 3) + ' m³'}
          />
        </>
      )}
      <h4>
        {L('全港', 'Hong Kong')} · {f.t ? '+' + f.t + ' min' : L('現在', 'Now')}
      </h4>
      {drain ? (
        <>
          {[
            ['incoming', '累計入流', 'Runoff'],
            ['outlet', '邊界排出', 'Outlet discharge'],
            ['stored', '管網蓄水', 'Network storage'],
            ['volume', '累計溢流', 'Overflow'],
            ['held', '地表蓄水', 'Surface storage'],
            ['infiltration', '入滲及薄水膜', 'Infiltration / film'],
            ['boundary', '水面及邊界流失', 'Surface export'],
            ['pumped', '抽走', 'Pumped'],
          ].map(([k, z, e]) => (
            <KeyVal key={k} name={L(z, e)} value={num(f[k], 2) + ' m³'} />
          ))}
          <KeyVal name={L('異常入口最深積水', 'Max site depth')} value={num(f.siteDepth, 2) + ' cm'} />
          <KeyVal name={L('全港單格最高水深', 'Highest single cell')} value={num(f.depth, 2) + ' cm'} />
          <KeyVal name={L('道路積水 ≥ 5 cm', 'Road surface ≥ 5 cm')} value={num(f.road) + ' m²'} />
          <KeyVal name={L('新增集水範圍', 'Newly served area')} value={num(m.areaAdded) + ' m²'} />
          <KeyVal name={L('達到 1 cm 的地面', 'Surface ≥ 1 cm')} value={num(f.wet) + ' m²'} />
          <KeyVal
            name={L('水深峰值 · 全時段', 'Peak depth · all times')}
            value={num(m.maxDepth, 2) + ' cm'}
          />
        </>
      ) : (
        <>
          <KeyVal name={L('進水', 'Supply inflow')} value={num(f.inlet, 2) + ' L/s'} />
          <KeyVal name={L('用水', 'Delivered')} value={num(f.delivered, 2) + ' L/s'} />
          <KeyVal name={L('漏量', 'Leakage')} value={num(f.loss, 3) + ' L/s'} />
          <KeyVal name={L('累計失水', 'Lost volume')} value={num(f.lost, 3) + ' m³'} />
          <KeyVal name={L('低於 15 m 管段', 'Links below 15 m')} value={num(f.low)} />
        </>
      )}
      <KeyVal
        name={L('數值水量誤差', 'Mass balance error')}
        value={m.error < 1e-7 ? '< 0.00001%' : num(100 * m.error, 6) + '%'}
      />
      {drain && (
        <p className="dialog-tip">
          {L(
            '入口水深取異常所在管段的 5 米網格。累計水量包含開始前 3 分鐘的模擬暖機。全港極值可能來自遠處單格。水量守恆只衡量收支平衡。',
            'Site depth uses the 5 m cell at the affected inlet. Volumes include a 3-minute warm-up. One low cell can set the overall maximum. Balance checks only account for water volume.',
          )}
        </p>
      )}
      {!done && (
        <>
          <h4>{L('原況敏感度', 'Baseline sensitivity')}</h4>
          {!limits || limits === 'busy' ? (
            <Action
              label={L('試算上下界', 'Run low and high scenarios')}
              alt
              icon={Activity}
              busy={limits === 'busy'}
              onClick={() => a.analyse('limits')}
            />
          ) : limits.unavailable ? (
            <p>{L('未能計算', 'Not available')}</p>
          ) : (
            <>
              <KeyVal
                name={drain ? L('全港溢流', 'Total overflow') : L('全港失水', 'Total loss')}
                value={limits.map((m) => num(m.volume, 1)).join(' / ') + ' m³'}
              />
              <p className="dialog-tip">
                {L(
                  '合併量測區間及環境擾動的兩個情境，不是機率保證。',
                  'Two scenarios varying severity and environment. These values are not confidence limits.',
                )}
              </p>
            </>
          )}
          {drain && (
            <>
              <h4>{L('全港 SWMM 核對', 'Hong Kong SWMM check')}</h4>
              {!audit || audit === 'busy' ? (
                <Action
                  label={L('以 SWMM 核對原況', 'Check baseline with SWMM')}
                  alt
                  busy={audit === 'busy'}
                  icon={Waves}
                  onClick={() => a.analyse('audit')}
                />
              ) : audit.status === 'running' ? (
                <div className="wave-progress" role="status">
                  <div className="line2">
                    <b>{L('背景核對中', 'Checking in background')}</b>
                    <span>
                      {audit.done} / {audit.total}
                    </span>
                  </div>
                  <progress value={audit.done} max={audit.total} />
                  <p className="dialog-tip">
                    {L('可以關閉詳情，繼續操作地圖。', 'Close these details to keep exploring the map.')}
                  </p>
                </div>
              ) : audit.unavailable ? (
                <p>{L('這組管網未能完成核對。', 'The solver could not complete this audit.')}</p>
              ) : (
                <>
                  <KeyVal
                    name={L('同一範圍', 'Matching coverage')}
                    value={num(audit.segments) + ' ' + L('段', 'links')}
                  />
                  <KeyVal
                    name={L('快速模型溢流', 'Quick model spill')}
                    value={num(audit.approximate, 2) + ' m³'}
                  />
                  <KeyVal name={L('動力波溢流', 'SWMM spill')} value={num(audit.wave, 2) + ' m³'} />
                  <KeyVal
                    name={L('入流加權絕對誤差', 'Inflow-weighted absolute error')}
                    value={num(audit.error, 4) + '%'}
                  />
                  <KeyVal
                    name={L('超出 0.1% 的批次', 'Batches outside 0.1%')}
                    value={audit.failed + ' / ' + audit.batches}
                  />
                  <KeyVal name={L('SWMM 警告', 'SWMM warnings')} value={audit.warnings} />
                  {(!audit.ok || audit.divergent || audit.warnings > 0) && (
                    <p className="warning-text">
                      {L(
                        '部分結果未通過核對。差異門檻為 20% 且超過 5 m³，或連續性誤差達 0.1%，另列求解警告。數值只供研究。',
                        'Substantial model disagreement, solver warnings or continuity error over 0.1%. Research use only.',
                      )}
                    </p>
                  )}
                </>
              )}
            </>
          )}
        </>
      )}
    </>
  )
}

function Pipe({ s, a }) {
  const { drain, net, L, en } = s,
    i = s.inspection?.i ?? s.active
  const e = net.links[i]
  if (!e) return null
  const kind = drain
    ? {
        pipe: L('雨水管', 'Storm drain'),
        mpipe: L('多管', 'Multiple pipes'),
        ch: L('明渠', 'Channel'),
        tube: L('暗渠', 'Culvert'),
      }
    : {
        reservoir: L('配水庫模擬接駁', 'Modelled reservoir feed'),
        street: L('沿街推定', 'Street proxy'),
        primary: L('沿主路推定', 'Road proxy'),
        tie: L('假設接駁', 'Modelled tie'),
        figure3: L('公開圖則配準', 'Registered plan'),
        retire: L('圖則擬棄用', 'Proposed retirement'),
      }
  const k = s.report?.evidence.find((r) => r.i === i)
  return (
    <>
      <h3>
        {e.id} · {nameOf(e.name, en)}
      </h3>
      <p className="dialog-tip">
        {drain
          ? L('渠務署記錄，水力參數可能經估算。', 'DSD record with some estimated hydraulic parameters.')
          : L(
              '研究用供水模型，未經水務署確認。',
              'Research model. The WSD has not verified this alignment.',
            )}
      </p>
      <KeyVal
        name={L('所在區域', 'District')}
        value={nameOf(net.summary.districts[e.region].name, en)}
      />
      {e.wet > 0 && (
        <p className="warning-text">
          {L('接駁跨越水域，僅為模型假設。', 'This water crossing is an assumed connection.')}
        </p>
      )}
      <KeyVal name={L('類別', 'Type')} value={kind[e.k]} />
      <KeyVal name={L('長度', 'Length')} value={num(e.l, 2) + ' m'} />
      <KeyVal name={L('寬度或管徑', 'Width or diameter')} value={e.d + ' mm'} />
      {drain ? (
        <>
          <KeyVal name={L('管高 / 孔數', 'Height / barrels')} value={e.h + ' mm · ' + e.w} />
          <KeyVal
            name={L('起點 / 終點', 'From / to')}
            value={(net.nodes[e.a][2] || '—') + ' / ' + (net.nodes[e.b][2] || '—')}
          />
          <KeyVal
            name={L('原記錄管底高程', 'Recorded inverts')}
            value={(e.u ?? '—') + ' / ' + (e.v ?? '—') + ' m'}
          />
          <KeyVal name={L('估算容量', 'Rated capacity')} value={num(e.o, 4) + ' m³/s'} />
          {e.f > 0 && (
            <p className="warning-text">
              {[
                e.f & 3 ? L('部分截面尺寸為估算。', 'Some dimensions are assumed.') : null,
                e.f & 12 ? L('管底高程有缺漏。', 'Missing invert levels were estimated.') : null,
                e.f & 48 ? L('部分連接編號缺失。', 'Missing endpoint reference.') : null,
                e.f & 64
                  ? L(
                      '同一編號對應多個位置，已分開。',
                      'Conflicting endpoint positions were kept separate.',
                    )
                  : null,
                e.f & 128 ? L('原始管底高程逆坡。', 'The recorded invert rises downstream.') : null,
                e.f & 512 ? L('原始記錄為閉合回路。', 'Closed return in source record.') : null,
                e.f & 1024
                  ? L(
                      '兩端座標重合，採用記錄長度或最短計算長度。',
                      'Coincident endpoints. Recorded length or solver minimum used.',
                    )
                  : null,
                e.f & 256
                  ? L('高程異常，模型使用估值。', 'An anomalous level was estimated for routing.')
                  : null,
              ]
                .filter(Boolean)
                .join(' ')}
            </p>
          )}
        </>
      ) : (
        <>
          {e.fire && (
            <KeyVal
              name={L('附近淡水消防栓', 'Nearby fresh water hydrant')}
              value={e.fire + ' · ' + e.distance + ' m'}
            />
          )}
          {e.k !== 'tie' && <KeyVal name={L('參考編號', 'Reference')} value={e.ref} />}
          <p className="dialog-tip">
            {L(
              '附近消防栓只作地理參照，接駁尚未證實。',
              'Nearby hydrants are spatial references only. Actual connections are unknown.',
            )}
          </p>
          {e.id.startsWith('WT') && (
            <a
              className="source-item"
              href="/reference/water.pdf#page=14"
              target="_blank"
              rel="noreferrer"
            >
              <FileText size={16} />
              {L('東成里圖 3', 'Tung Shing Lei · Figure 3')}
            </a>
          )}
        </>
      )}
      {k && (
        <>
          <KeyVal name={L('異常機率', 'Fault probability')} value={probability(k.p, 3)} />
          <KeyVal name={L('到場', 'Site visits')} value={k.visits} />
        </>
      )}
      <Action
        alt
        icon={LocateFixed}
        label={L('前往管段', 'Find link')}
        onClick={() => {
          a.open('')
          a.zoomTo([e.x, e.y], 18.2)
        }}
      />
    </>
  )
}
function About({ s }) {
  const { L, en } = s
  return (
    <>
      <h3>{L('全港 18 區 · 同一張地圖', 'Hong Kong · all 18 districts')}</h3>
      <MapHelp en={en} />
      <p className="dialog-tip">
        {L(
          '全港同輪推演和診斷。可在已有管段上標記最多 96 個異常點，每段限一點。地名和座標只供定位。',
          'Place up to 96 faults on mapped links across Hong Kong, one per link. Places and coordinates are for navigation.',
        )}
      </p>
      <KeyVal name={L('渠務署管段', 'DSD links')} value={num(135248) + ' · 2641.71 km'} />
      <p className="dialog-tip">
        {L(
          '按端點和公開記錄連接。16,918 個獨立連通部分同時計算，共用地表網格。保留各自出口。模型只收集入口附近約 156.7 平方公里的逕流。水浸範圍是模擬值，未經實地校準。',
          'All 16,918 connected components run together over a common terrain grid. Independent outlets are preserved. About 156.7 km² near inlets contributes runoff. Simulated flooding is uncalibrated.',
        )}
      </p>
      <KeyVal name={L('供水模型', 'Water proxy')} value={num(62709) + ' · 4714.32 km'} />
      <p className="dialog-tip">
        {L(
          '以水務署 179 個淡水配水庫位置、街道及東成里圖 3 建立。另有 397 個設施只供地圖查閱。787 條接駁管為模型假設，包括部分跨水域接駁。實際走線、供水分區和水壓未經核實。',
          'A connected scenario using 179 WSD fresh water service reservoir locations, streets and Figure 3. Another 397 WSD sites are map references only. The 787 assumed ties include water crossings. Alignments, service zones and pressures remain unverified.',
        )}
      </p>
      <p className="warning-text">
        {L(
          '故障、感測器及處理成效為合成設定。研究展示用途，不可作挖掘、搶修、防洪或出行依據。',
          'Synthetic faults, sensors and intervention effects. For research only. Do not use for excavation, repairs, flood warnings or travel decisions.',
        )}
      </p>
      <h4>{L('資料出處', 'Sources')}</h4>
      {[
        [
          L('香港地政總署 · 數碼地圖', 'Lands Department · base map'),
          'https://data.gov.hk/tc-data/dataset/hk-landsd-openmap-development-hkms-digital-b5k',
        ],
        [
          L('渠務署 · 渠圖記錄', 'DSD · drainage records'),
          'https://data.gov.hk/tc-data/dataset/hk-dsd-dsd_psi_1-drainage-record',
        ],
        [
          L('水務署 · 水務設施', 'WSD · waterworks installations'),
          'https://data.gov.hk/en-data/dataset/hk-wsd-wsd7-list-of-waterworks-installations',
        ],
        [
          L('地政總署 · 5 米地形', 'Lands Department · 5 m terrain'),
          'https://data.gov.hk/en-data/dataset/hk-landsd-openmap-5m-grid-dtm',
        ],
        [
          L(
            '地政總署 · 建築物輪廓與高度（CSDI）',
            'Lands Department · Building footprints and heights (CSDI)',
          ),
          'https://portal.csdi.gov.hk/csdi-webpage/dataset/landsd_rcd_1637211194312_35158',
        ],
        [L('東成里供水評估 · 圖 3', 'Tung Shing Lei · Figure 3'), '/reference/water.pdf#page=14'],
        [
          L('香港天文台 · 網格降雨預報', 'HKO · rainfall nowcast'),
          'https://data.gov.hk/en-data/dataset/hk-hko-rss-gridded-rainfall-nowcast-in-hong-kong',
        ],
      ].map(([text, href]) => (
        <a className="source-item" key={text} href={href} target="_blank" rel="noreferrer">
          {text}
          <ExternalLink size={14} />
        </a>
      ))}
      <p className="dialog-tip">
        © The Government of the Hong Kong SAR · Lands Department · DSD · WSD · HAD · HKO · DATA.GOV.HK
      </p>
    </>
  )
}
export function Dialogs({ s, a }) {
  const { L, dialog: d } = s
  const labels = {
    search: L('搜尋全港', 'Search Hong Kong'),
    layers: L('地圖圖層', 'Map layers'),
    about: L('資料與限制', 'Data and limitations'),
    pipe: L('管段資料', 'Link details'),
    points:
      s.done && s.report?.workReview ? L('複查位置', 'Rechecked sites') : L('異常點', 'Fault locations'),
    weather: L('降雨來源', 'Rainfall source'),
    evidence: L('檢查證據', 'Evidence'),
    plans: L('比較方案', 'Compare plans'),
    metrics: L('推演詳情', 'Simulation details'),
    evolution: L('局部推演 · 兩小時', 'Local outlook · 2 hours'),
    switch: L('切換系統？', 'Switch network?'),
    reset: L('返回評分？', 'Return to results?'),
  }
  const Content = {
    search: Find,
    layers: Layers,
    about: About,
    pipe: Pipe,
    points: Points,
    weather: Weather,
    evidence: Evidence,
    plans: Plans,
    metrics: Metrics,
    evolution: Evolution,
  }[d]
  const close = () => a.open('')
  return (
    <Sheet
      key={d}
      label={labels[d]}
      close={close}
      aria={L('關閉', 'Close')}
      wide={['metrics', 'about', 'plans', 'evidence', 'evolution'].includes(d)}
    >
      {Content ? (
        <Content s={s} a={a} />
      ) : (
        <>
          <p>
            {L(
              '離開會結束這次推演。已封存的診斷和評分不變。',
              'This forecast will close. The signed diagnosis and score will stay unchanged.',
            )}
          </p>
          <div className="run-actions dialog-confirm">
            <Action alt label={L('取消', 'Cancel')} onClick={close} />
            <Action
              data-test="confirm"
              label={d === 'switch' ? L('切換', 'Switch') : L('返回評分', 'Back to results')}
              onClick={() => a.reset(d === 'switch' ? s.next : s.mode)}
            />
          </div>
        </>
      )}
    </Sheet>
  )
}
