import { DepthButton } from './depthButton'
import { createPortal } from 'react-dom'
import { SensorSetting } from './glasskit'
import { LockKeyhole, ChevronLeft } from 'lucide-react'
import React, { useEffect, useRef, useState } from 'react'
import {
  Glass,
  IconButton,
  Sheet,
  Action,
  Quantity,
  TimeChoice,
  Segment,
  Search,
  CloudRain,
  Droplet,
  Layers,
  Info,
  Plus,
  Minus,
  ArrowRight,
  ChevronRight,
  ChevronDown,
  ChevronUp,
  Crosshair,
  Scan,
  X,
  Check,
  Trash2,
  RotateCcw,
  PanelLeftClose,
  PanelLeftOpen,
  LocateFixed,
  Play,
  Pause,
  Activity,
  Waves,
  ChartNoAxesCombined,
  MapPin,
  LoaderCircle,
  Sparkles,
  MousePointer2,
  Gauge,
  List,
  Eye,
  RefreshCw,
  ScanLine,
  MoveUpRight,
  CircleAlert,
  Sun,
  Moon,
  CloudRainWind,
  Undo2,
  FileText,
  Focus,
  CircleCheck,
  Radar,
  MapPinned,
  SlidersHorizontal,
  ArrowUpRight,
  Ellipsis,
} from './glasskit'
import {
  pinName,
  nearbyLabel,
  districtOf,
  nameOf,
  listNumber as num,
  shortDistance,
  stamp,
  clamp,
  routeById,
  faultRoute,
  probability,
} from './citygeo'
import { Dialogs } from './citydialogs'

export function planName(id, L) {
  return {
    wait: L('不處理', 'No action'),
    jet: L('高壓沖洗', 'Water jetting'),
    rod: L('機械疏通', 'Mechanical clearing'),
    pump: L('疏通加抽水', 'Clear & pump'),
    renew: L('更換管段', 'Replace pipes'),
    clamp: L('止漏夾', 'Repair clamps'),
    mixed: L('分段維修', 'Targeted repairs'),
    priority: L('優先處理高影響管段','Priority sites first'),
    tailored: L('分段沖洗與疏通','Jet or clear by site'),
  }[id]
}
function topName(s) {
  const { L, drain, report, phase, done } = s
  if (s.edit) return drain ? L('出題 · 雨水渠', 'Set up drainage') : L('出題 · 供水', 'Set up supply')
  if (phase === 'starting') return L('核對本輪紀錄', 'Verifying this run')
  if (phase === 'solve') return L('推演 30 分鐘', '30 min simulation')
  if (s.checking)
    return phase === 'review'
      ? L('獨立複查', 'Independent recheck')
      : report.pending?.site < 0
        ? L('全港初查', 'Network survey')
        : L('逐點查證', 'On-site checks')
  if (report?.status === 'partial')
    return phase === 'preview' ? planName(s.which, L) : report.points.length + L(' 處已定位', ' located')
  if (
    done &&
    report?.workReview &&
    !report.points.length &&
    report.workReview.negative === report.workReview.total
  )
    return L('施工點未檢出異常', 'No fault detected at work sites')
  if (report?.status === 'uncertain') return L('證據不足', 'Inconclusive')
  if (report?.status === 'clear')
    return done ? L('複查未見異常', 'Recheck clear') : L('未發現異常', 'No faults detected')
  if (done) return L('仍有異常', 'Residual faults')
  if (phase === 'preview') return planName(s.which, L)
  return drain ? L('已定位堵塞', 'Blockages located') : L('已定位漏水', 'Leaks located')
}
export function purpose(name, L) {
  return {
    survey: L('雙管量測', 'Paired survey'),
    reverse: L('反向量測', 'Reversed gates'),
    gate: L('局部脈衝覆核', 'Targeted pulse'),
    hydraulic: L('稀疏水力量測', 'Sparse telemetry'),
    audit: L('盲區抽查', 'Coverage audit'),
    postcheck: L('施工點複查', 'Work site recheck'),
    confirm: L('定位查證', 'Confirmation'),
    control: L('對照檢查', 'Control'),
    resolve: L('排除疑點', 'Resolution'),
    repeat: L('重複量測', 'Repeat'),
  }[name]
}
// Optional controls on the judge's existing label. They change the source
// of measurements, never the inspection algorithm or the primary grade.
function PrivateQuestion({ s }) {
  const [open, setOpen] = useState(false)
  const { L, question: q } = s
  const names = [
    [
      'normal',
      L('私人出題', 'Private setup'),
      L(
        '按設定提供讀數。可用率設為 0% 即可關閉感測器。',
        'Use the answer as the source. Set availability to 0% to turn off the sensors.',
      ),
    ],
    [
      'swap',
      L('交換讀數來源', 'Swap readings'),
      L(
        '分別設定 A 和 B。按 A 評分，感測器只量度 B。',
        'Set A and B separately. Grade against A while sensors measure B.',
      ),
    ],
    [
      'change',
      L('初查後改題', 'Change after scan'),
      L(
        '初查後暫停，修改並再次封存。按新設定評分。',
        'Pause after the first survey, change the setup and seal again. The new answer is scored.',
      ),
    ],
    [
      'stable',
      L('原題複測', 'Repeat unchanged'),
      L(
        '保留原題再測一次，檢查 AI 會否誤判情況有變。',
        'Repeat the same setup to check for a false change alert.',
      ),
    ],
  ]
  const title = names.find((r) => r[0] === q?.exp)?.[1] || names[0][1]
  if (!q?.choose)
    return (
      <span>
        <LockKeyhole size={15} />
        {q?.checkpoint ? L('修改後再次封存', 'Change and reseal') : title}
      </span>
    )
  return (
    <>
      <button
        data-test="private-setup"
        aria-haspopup="dialog"
        type="button"
        disabled={s.loading || s.updating}
        onClick={() => setOpen(true)}
      >
        <LockKeyhole size={15} />
        {title}
        <ChevronDown size={14} />
      </button>
      {open &&
        createPortal(
          <Sheet
            label={L('評委核對', 'Judge controls')}
            aria={L('關閉', 'Close')}
            close={() => setOpen(false)}
          >
            <div className="judge-options">
              {names.map(([id, name, hint]) => (
                <button
                  key={id}
                  type="button"
                  data-test={'source-' + id}
                  aria-pressed={id === q.exp}
                  disabled={id !== 'normal' && s.availability !== 100}
                  onClick={() => {
                    setOpen(false)
                    q.choose(id)
                  }}
                >
                  <span>
                    <b>{name}</b>
                    <small>{hint}</small>
                  </span>
                  {id === q.exp && <Check size={18} />}
                </button>
              ))}
            </div>
            <p className="small-note">
              {L(
                '交換及複測固定使用 100% 可用率和標準雜訊。',
                'Swaps and repeat surveys use 100% availability and 1× noise.',
              )}
            </p>
          </Sheet>,
          document.querySelector('main.district'),
        )}
    </>
  )
}

function Head({ s, a }) {
  const { L, en } = s
  return (
    <header>
      <Glass className="brand">
        <div className="identity">
          <img alt="" src="mark.svg" />
          <b>TIDE</b>
        </div>
        <i className="vr" />
        <button
          type="button"
          className="where"
          onClick={() => a.open('search')}
          aria-label={L('搜尋全港地點及管段', 'Search Hong Kong or a pipe ID')}
        >
          <Search size={16} strokeWidth={2.4} />
          <span>{L('搜尋全港', 'Search map')}</span>
        </button>
      </Glass>
      <Glass className="switch-net stage-label">
        {s.edit ? (
          <PrivateQuestion s={s} />
        ) : (
          <button
            type="button"
            data-test="back-score"
            onClick={() => (s.busy || s.checking ? a.open('reset') : a.reset())}
          >
            <ChevronLeft size={16} />
            {s.pre ? L('返回診斷', 'Diagnosis') : L('返回評分', 'Results')}
          </button>
        )}
      </Glass>
      <Glass className="prefs">
        <button
          type="button"
          className="locale"
          onClick={() => a.toggle('en')}
          aria-label={en ? '繁體中文' : 'English'}
        >
          {en ? '中' : 'EN'}
        </button>
        <i className="vr" />
        <IconButton
          label={s.night ? L('淺色', 'Light mode') : L('深色', 'Dark mode')}
          icon={s.night ? Sun : Moon}
          onClick={() => a.toggle('night')}
        />
        <IconButton label={L('地圖圖層', 'Map layers')} icon={Layers} onClick={() => a.open('layers')} />
        <IconButton
          label={L('資料與限制', 'Data and limitations')}
          icon={Info}
          onClick={() => a.open('about')}
        />
      </Glass>
    </header>
  )
}
function Percent({ s, a, item }) {
  const L = s.L,
    e = s.net.links[item.i]
  return (
    <section className="site-edit">
      <div className="line2">
        <button
          type="button"
          className="to-pin"
          onClick={() => a.activeSite(item.i, true)}
          title={L('移至異常點', 'Zoom to site')}
        >
          <MapPin size={16} />
          <b>{pinName(s, item)}</b>
          <MoveUpRight size={11} />
        </button>
        <span className="mini-tools">
          <IconButton
            label={L('移除此點', 'Delete site')}
            icon={Trash2}
            size={16}
            onClick={() => a.remove(item.i)}
          />
          <IconButton
            label={L('完成編輯', 'Done editing')}
            icon={Check}
            size={16}
            onClick={() => a.closeInfo()}
          />
        </span>
      </div>
      <button type="button" className="hint code-link" onClick={() => a.open('pipe')}>
        {districtOf(s, item)} · {e.id}
        {' · ' + L('管段資料', 'Pipe details')}
        <ChevronRight size={13} />
      </button>
      <div className="sliderline">
        <Quantity
          id="focus-level"
          key={item.i}
          label={L('異常程度', 'Fault severity')}
          value={item.level}
          onChange={(val) => a.changeSite(item.i, val)}
          caption={L('程度', 'Severity')}
          unit="%"
        />
      </div>
    </section>
  )
}
function Chips({ s, a }) {
  const { L, sites, marked, edit, net } = s
  const list = edit ? sites : marked
  const label =
    s.done && s.report?.workReview
      ? L('複查位置', 'Rechecked sites')
      : s.drain
        ? L('堵塞點', 'Blockages')
        : L('漏水點', 'Leaks')
  const candidates = list.slice(0, 3).map((o) => nearbyLabel(s, o))
  const inline =
    !s.en &&
    list.length === 3 &&
    candidates.every((n) => n.length <= 3) &&
    new Set(candidates).size === 3
  const show = list.slice(0, inline ? 3 : 2)
  const names = candidates.slice(0, show.length)
  const brief = names.map((n) =>
    n
      .trim()
      .toLowerCase()
      .slice(0, s.en ? 6 : 4),
  )
  const same = show.length === 2 && brief[0] === brief[1]
  const active = list.find((item) => item.i === s.active)
  return (
    <div className="points">
      <div className="line2">
        <button type="button" className="point-count" onClick={() => a.open('points')}>
          {label} <b>{list.length}</b> <ChevronRight size={14} />
        </button>
        {edit && (
          <button
            type="button"
            className="plain"
            onClick={() =>
              list.length
                ? a.config({ sites: [] }, { active: null, inspection: null, highlight: null })
                : a.setupExample()
            }
          >
            {list.length ? L('清除', 'Clear') : L('載入示例', 'Load example')}
          </button>
        )}
        {!edit && list.length > 0 && (
          <button type="button" className="plain" onClick={a.locateAll}>
            <Scan size={14} />
            {L('查看全部', 'Fit all')}
          </button>
        )}
      </div>
      {edit && active && <Percent s={s} a={a} item={active} />}
      {(!active || !edit) && !!list.length && (
        <div className={inline ? 'pills three-sites' : 'pills'}>
          {show.map((o, j) => (
            <button
              type="button"
              className={
                'point-pill ' +
                (o.retested ? 'retested' : o.uncertain ? 'unverified' : o.fixed ? 'solved' : '')
              }
              key={o.i}
              title={pinName(s, o) + ' · ' + net.links[o.i].id}
              onClick={() => a.activeSite(o.i, !edit)}
            >
              <i className="pin-id">{o.displayNo ?? j + 1}</i>
              <span>{same ? net.links[o.i].id.replace(/^SWD/, '') : names[j]}</span>
              <b>
                {o.uncertain
                  ? '?'
                  : o.retested
                    ? L('未檢出', 'No signal')
                    : o.fixed
                      ? '✓'
                      : (edit ? o.level : '≈' + Math.round(o.mu)) + '%'}
              </b>
            </button>
          ))}
          {list.length > show.length && (
            <button type="button" className="plain more" onClick={() => a.open('points')}>
              +{list.length - show.length}
            </button>
          )}
        </div>
      )}
    </div>
  )
}
function Environment({ s, a }) {
  const { L, weather, drain, profile, rain, cloud, cells } = s
  const cell = cells[cloud]
  const local = rain === 'cloud'
  if (!drain)
    return (
      <div className="env">
        <div className="line2">
          <b>{L('用水量', 'Demand')}</b>
          <button
            type="button"
            className="plain"
            data-test="reference"
            onClick={() => a.refSheet(!s.sheet)}
          >
            <FileText size={14} />
            {s.sheet ? L('收起圖則', 'Hide plan') : L('東成里圖則', 'Tung Shing Lei plan')}
          </button>
        </div>
        <Segment
          className="loads"
          label={L('用水量', 'Demand')}
          value={s.config.load}
          options={[
            [88, L('低峰', 'Low')],
            [100, L('一般', 'Normal')],
            [112, L('高峰', 'Peak')],
          ]}
          onChange={(load) => a.config({ load })}
        />
        {s.sheet && (
          <div className="sliderline">
            <Quantity
              min={0}
              max={100}
              value={s.opacity}
              label={L('圖則透明度', 'Plan opacity')}
              onChange={(opacity) => a.patch({ opacity })}
              caption={L('透明度', 'Opacity')}
              unit="%"
            />
          </div>
        )}
      </div>
    )
  return (
    <div className="env">
      <div className="line2">
        <button type="button" className="chooseSource" onClick={() => a.open('weather')}>
          <CloudRain size={16} />
          {profile
            ? profile.observed
              ? L('雨量站', 'Rain gauges')
              : L('天文台網格', 'HKO grid')
            : L('自訂或天文台雨量', 'Manual or HKO rain')}
          <ChevronDown size={13} />
        </button>
        {profile ? (
          <button type="button" className="plain" onClick={() => a.selectProfile(null)}>
            {L('自訂雨量', 'Manual rain')}
          </button>
        ) : (
          <button
            type="button"
            className={'rain-btn ' + (local ? 'on' : '')}
            onClick={() =>
              a.patch({ rain: local ? 'site' : 'cloud', cloud: null, active: null, inspection: null })
            }
          >
            {local ? <Check size={14} /> : <Plus size={15} />}
            {local ? L('完成雨區', 'Done') : L('局部降雨', 'Local rain')}
            {!!cells.length ? ' · ' + cells.length : ''}
          </button>
        )}
      </div>
      {profile ? (
        <>
          <div className="bulletin">{stamp(profile.issued)} HKT</div>
          <button
            type="button"
            className="plain compact-link"
            onClick={() => a.patch({ rain: rain === 'read' ? 'site' : 'read', inspection: null })}
          >
            {rain === 'read'
              ? L('返回設定堵塞點', 'Place blockages')
              : L('點圖讀取雨量', 'Read rain on map')}
            <ArrowRight size={14} />
          </button>
        </>
      ) : (
        <div className="sliderline">
          <Quantity
            min={0}
            max={220}
            id="rain-rate"
            value={weather.intensity}
            label={L('全港雨強', 'Hong Kong rainfall intensity')}
            onChange={(intensity) => a.setWeather({ intensity })}
            caption={L('雨量', 'Intensity')}
            unit="mm/h"
          />
        </div>
      )}
      {local &&
        (cell ? (
          <div className="local-edit">
            <div className="line2">
              <b>
                {L('雨區', 'Rain cell')} {cloud + 1}
              </b>
              <span className="mini-tools">
                <IconButton
                  label={L('移至雨區', 'Locate shower')}
                  icon={LocateFixed}
                  size={16}
                  onClick={() => a.zoomTo(cell.point, clamp(19 - Math.log2(cell.radius / 28), 11, 17))}
                />
                <IconButton
                  label={L('刪除雨區', 'Remove shower')}
                  icon={Trash2}
                  size={16}
                  onClick={() => a.deleteCloud(cloud)}
                />
              </span>
            </div>
            <div className="sliderline">
              <Quantity
                min={0}
                max={220}
                value={cell.intensity}
                label={L('局部雨強', 'Local rain intensity')}
                onChange={(intensity) => a.changeCloud(cloud, { intensity })}
                caption={L('雨量', 'Intensity')}
                unit="mm/h"
              />
            </div>
            <div className="sliderline">
              <Quantity
                min={25}
                max={8000}
                step={25}
                value={cell.radius}
                label={L('降雨半徑', 'Rain radius')}
                onChange={(radius) => a.changeCloud(cloud, { radius })}
                caption={L('半徑', 'Radius')}
                unit="m"
              />
            </div>
          </div>
        ) : (
          <p className="small-note">
            {L('在圖上點選雨區中心，可建立多個雨區。', 'Tap the map to place one or more showers.')}
          </p>
        ))}
    </div>
  )
}
function Setup({ s, a }) {
  const { L, drain, net, rain } = s
  return (
    <>
      <div className="map-meta">
        <button type="button" onClick={() => a.open('about')}>
          {drain ? L('渠務署記錄', 'DSD records') : L('模擬供水網', 'Modelled supply')} ·{' '}
          {num(net.links.length)} {L('段', 'links')} <Info size={12} />
        </button>
      </div>
      <p className="tip">
        {rain === 'cloud'
          ? L('點圖新增雨區，完成後繼續設定堵塞。', 'Place showers, then return to blockages.')
          : rain === 'read'
            ? L('點圖查看雨量，或切回設定堵塞點。', 'Read rain on the map or return to blockages.')
            : drain
              ? L(
                  '點選已有渠段設定堵塞，可多選、拖動。',
                  'Tap a drain to block it. Drag to another drain.',
                )
              : L(
                  '點選已有管段設定漏水，可多選、拖動。',
                  'Tap a water main to add a leak. Drag to move.',
                )}
      </p>
      {s.question?.exp === 'swap' && (
        <Segment
          value={s.question.side}
          className="source-side"
          label={L('題目及量測來源', 'Answer and sensor source')}
          options={[
            ['a', L('A · 評分答案', 'A · Answer')],
            ['b', L('B · 讀數來源', 'B · Readings')],
          ]}
          onChange={s.question.select}
        />
      )}
      <Chips s={s} a={a} />
      <Environment s={s} a={a} />
      {s.hardware === 'adaptive' && !s.locked && (
        <SensorSetting
          en={s.en}
          value={s.availability}
          count={Math.ceil(net.links.length / 2)}
          onChange={(availability) => a.patch({ availability })}
        />
      )}
      {s.hardware === 'adaptive' && !s.locked && s.question?.noiseChoices && s.availability > 0 && (
        <section className="private-noise" data-test="noise">
          <span>
            {L('量測雜訊', 'Sensor noise')}
            <small aria-live="polite">
              {s.noisePct === 100
                ? L('標準', 'Standard')
                : s.noisePct === 150
                  ? L('較高', 'Elevated')
                  : L('強干擾', 'High interference')}
            </small>
          </span>
          <div className="segment" role="group" aria-label={L('量測雜訊', 'Sensor noise')}>
            {[
              [100, L('標準', 'Standard')],
              [150, L('較高', 'Elevated')],
              [200, L('強干擾', 'High interference')],
            ].map(([value, title]) => (
              <button
                key={value}
                type="button"
                data-test={'noise-' + value}
                title={title}
                aria-label={title + ' ' + value / 100 + '×'}
                aria-pressed={s.noisePct === value}
                onClick={() => a.patch({ noisePct: value })}
              >
                {value / 100}×
              </button>
            ))}
          </div>
        </section>
      )}
      {s.problem && (
        <button type="button" className="setup-error" onClick={s.sync}>
          {s.problem} · {L('重試', 'Retry')}
        </button>
      )}
      <Action
        data-test="start"
        label={s.label || L('封存真相', 'Seal answer')}
        busy={!s.ready || s.loading || s.updating}
        icon={LockKeyhole}
        onClick={a.start}
      />
    </>
  )
}

function SimulationProgress({ s }) {
  const { L, progress: p } = s
  if (!p || !p.total)
    return (
      <div className="solver-wait">
        <LoaderCircle className="spin" size={18} />
        {L('準備全港模型', 'Preparing network')}
      </div>
    )
  const label = {
    network: s.drain ? L('計算管道流量', 'Routing flows') : L('建立供水模型', 'Preparing network'),
    surface: L('計算地表積水', 'Surface water'),
    pressure: L('計算水壓', 'Water pressure'),
    reference: L('核對其他區域', 'Checking remaining areas'),
    combine: L('整合水浸範圍', 'Combining flood extents'),
    evolution: L('推演局部兩小時變化', 'Forecasting the next 2 hours'),
    ready: L('整理結果', 'Preparing results'),
  }[p.stage]
  return (
    <div className="solver-state" data-stage={p.stage}>
      <div className="line2" role="status">
        <b>{p.job === 'execute' ? L('重新計算', 'Recomputing') : planName(p.plan, L)}</b>
        {p.total > 1 ? (
          <small>
            {p.ordinal} / {p.total}
          </small>
        ) : (
          <LoaderCircle className="spin" size={16} />
        )}
      </div>
      <div className="solver-steps" aria-hidden="true">
        {Array.from({ length: p.total }, (_, i) => (
          <span
            key={i}
            className={
              i + 1 < p.ordinal || (i + 1 === p.ordinal && p.stage === 'ready')
                ? 'complete'
                : i + 1 === p.ordinal
                  ? 'current'
                  : ''
            }
          />
        ))}
      </div>
      <div className="line2">
        <span>{label}</span>
        {Number.isInteger(p.minute) && <span>{p.minute} / 30 min</span>}
      </div>
    </div>
  )
}
function Inspecting({ s, a }) {
  const { L, phase, report: r, paused } = s
  if (phase === 'unobserved')
    return (
      <div className="no-data">
        <p>
          {L(
            '沒有感測器回傳讀數。無法判定異常或預測水流。',
            'No sensor readings. Diagnosis and flow forecasts are unavailable.',
          )}
        </p>
        <Action
          icon={RotateCcw}
          label={L('調整可用率', 'Adjust availability')}
          onClick={() => a.reset()}
        />
      </div>
    )
  if (!s.checking) {
    if (s.busy && phase === 'solve') return <SimulationProgress s={s} />
    return (
      <div className="working">
        {s.busy ? <LoaderCircle className="spin" size={26} /> : <CircleAlert size={26} />}
        <p>
          {phase === 'solve'
            ? L('正在比較全港水流與不同處理方案。', 'Comparing flows and interventions.')
            : s.busy
              ? L('正在核對簽章與感測讀數。', 'Checking signatures and readings.')
              : L('無法核對這一輪的量測。', 'Could not verify this run.')}
        </p>
        {!s.busy && <Action label={L('重試', 'Retry')} onClick={a.predict} />}
      </div>
    )
  }
  const site = r.pending?.site ?? -1
  const e = site < 0 ? null : s.net.links[site]
  const place = e ? nameOf(e.name, s.en) : null
  return (
    <>
      <button type="button" className="event-card" onClick={() => (e ? a.zoomTo([e.x, e.y]) : a.home())}>
        <span className={'beacon ' + (paused ? 'paused' : '')}>
          <Radar size={23} />
        </span>
        <span className="stack">
          <b>
            {e
              ? place || e.id
              : r.profile && site === -2
                ? L('選擇性複掃', 'Selective rescan')
                : purpose(r.pending.purpose, L)}
          </b>
          <small>
            {e
              ? (r.pending.team
                  ? L('隊伍 ', 'Crew ') + String.fromCharCode(64 + r.pending.team) + ' · '
                  : '') +
                e.id +
                ' · ' +
                purpose(r.pending.purpose, L)
              : num(r.pending.stations ?? r.meters) + ' ' + L('組虛擬量測站', 'virtual stations')}
          </small>
        </span>
        <LocateFixed size={16} />
      </button>
      <div className="line2 evidence-link">
        <button type="button" className="plain" onClick={() => a.open('evidence')}>
          {r.profile
            ? L('站次 ', 'Reads ') + num(r.channels)
            : L('全港掃描', 'Sweeps') + ' ' + r.sweeps + '/2'}{' '}
          · {L('到場', 'Visits')} {r.visits}
          <ChevronRight size={14} />
        </button>
        <button
          type="button"
          className="tempo"
          onClick={() => a.patch({ speed: ({1:2,2:5,5:10,10:0,0:1})[s.speed] ?? 1 })}
          aria-label={L('檢查速度', 'Inspection speed')}
        >
          {s.speed ? s.speed+'×' : L('即時','Max')}
        </button>
      </div>
      <div className="statline">
        {r.profile === 'sparse' ? (
          site === -4 ? (
            <p className="field-wait">
              <LoaderCircle className="spin" size={14} />
              {s.drain
                ? L('SWMM 水位及排放量', 'SWMM depth & discharge')
                : L('EPANET 水壓及流量', 'EPANET pressure & flow')}
            </p>
          ) : (
            <p>
              {r.workReview ? L('施工點複查', 'Work site recheck') : L('局部查證', 'Local checks')} ·{' '}
              {L('已確認', 'Confirmed')} <b>{r.points.length}</b> · {L('待定', 'Open')} {r.ambiguous}
            </p>
          )
        ) : site === -3 ? (
          <p>{L('加測相鄰管段，排查微弱訊號。', 'Checking for a weak adjacent fault.')}</p>
        ) : r.profile && site === -2 ? (
          <p>
            {L('複掃站點佔比', 'Stations revisited')}{' '}
            <b>{num((100 * r.pending.stations) / (r.available ?? r.meters), 1)}%</b> ·{' '}
            {L('抽樣對照', 'Controls')} {num(r.scope.controls)}
          </p>
        ) : r.sweeps < 2 ? (
          <p>
            {r.sweeps === 0
              ? L('向全港測站請求讀數，篩查異常訊號。', 'Requesting readings from all stations.')
              : L('交換兩側量測條件，區分相鄰異常。', 'Reversing the gates to separate nearby faults.')}
          </p>
        ) : (
          <p>
            {L('需查證', 'To verify')} <b>{r.evidence.filter((o) => o.positive && !o.visits).length}</b>{' '}
            · {L('已查證異常', 'Confirmed')}{' '}
            <b>{r.evidence.filter((o) => o.positive && o.visits).length}</b>
          </p>
        )}
      </div>
      <div className="run-actions">
        <Action
          data-test="pause"
          alt
          icon={paused ? Play : Pause}
          label={paused ? L('繼續', 'Resume') : L('暫停', 'Pause')}
          onClick={() => a.toggle('paused')}
        />
        <Action icon={Activity} label={L('查看讀數', 'Readings')} onClick={() => a.open('evidence')} />
      </div>
    </>
  )
}
export function Metric({ value, unit, name }) {
  return (
    <div className="metric">
      <small>{name}</small>
      <strong>
        {value} <em>{unit}</em>
      </strong>
    </div>
  )
}
function Result({ s, a }) {
  const { report: r, L, phase, drain, outlook, choice, reading: now, done } = s
  const base = outlook.choices[0]
  const m = choice.metrics
  const proposed = outlook.recommended
  const preview = phase === 'preview'
  const here = drain ? m.local : m.volume
  const field = drain ? 'local' : 'volume'
  const delta = base.metrics[field] - m[field]
  const improved = delta > 0.002
  return (
    <>
      <div className="line2 adaptive-evidence">
        <button type="button" className="plain evidence-link" onClick={() => a.open('evidence')}>
          {L('到場', 'Visits')} {r.visits} ·{' '}
          {r.profile === 'sparse' || r.unknown > 0
            ? L('查證', 'Found') + ' ' + r.points.length
            : L('整組信心', 'Joint') + ' ' + probability(r.confidence)}{' '}
          <ChevronRight size={14} />
        </button>
        {outlook.evolution && !done && (
          <button
            type="button"
            className="horizon-button"
            data-test="evolution"
            onClick={() => a.open('evolution')}
          >
            <ChartNoAxesCombined size={15} />
            {L('兩小時', '2 hours')}
          </button>
        )}
      </div>
      {s.pre && !preview && (
        <p className="before-note">
          <LockKeyhole size={13} />
          {L('預測已封存 · 揭曉後可執行', 'Forecast sealed · Apply after reveal')}
        </p>
      )}
      {(r.profile === 'sparse' || r.unknown > 0) && (
        <p className="field-warning">
          {r.unknown > 0 && r.available != null && r.profile !== 'sparse'
            ? L('在線 ', 'Online ') +
              num(r.available) +
              ' / ' +
              num(r.meters) +
              L(' 站。未觀測區域仍可能有異常。', ' stations. Unobserved links may have faults.')
            : done && r.workReview
              ? L('施工點未檢出異常 ', 'No fault detected at ') +
                r.workReview.negative +
                '/' +
                r.workReview.total +
                L(' 處，其他位置仍待查證。', ' work sites. Other areas remain unverified.')
              : L(
                  '僅按已查證點推演，其他位置仍可能有異常。',
                  'Only confirmed sites modelled. Other faults may remain.',
                )}
        </p>
      )}
      {s.marked.length > 0 && <Chips s={s} a={a} />}
      <button type="button" className="summary-read" onClick={() => a.open('metrics')}>
        <span className="metric-open">
          <ArrowUpRight size={15} />
        </span>
        <Metric
          value={num(here, 2)}
          name={
            drain
              ? L('異常點累計溢流 · 至 +30 分鐘', 'Site spill through +30 min')
              : r.profile === 'sparse' && !done
                ? L('已查證點失水 · 30 分鐘', 'Confirmed loss · 30 min')
                : L('全港失水 · 30 分鐘', 'Water lost · 30 min')
          }
          unit="m³"
        />
        {preview && (
          <span className={improved ? 'positive' : 'neutral'}>
            {Math.abs(delta) < 0.002
              ? L('與不處理相同', 'Same as no action')
              : L('較不處理', 'vs no action') +
                ' ' +
                (improved ? '−' : '+') +
                num(Math.abs(delta), 2) +
                ' m³'}
          </span>
        )}
        <span className="line2 metric-extra">
          <span>{drain ? L('模擬積水面積', 'Modelled wet area') : L('最低水壓', 'Min pressure')}</span>
          <b>{drain ? num(now.wet) + ' m²' : num(now.minimum, 2) + ' m'}</b>
        </span>
        <span className="line2 metric-extra">
          <span>
            {drain ? L('異常入口最深積水', 'Site depth · max') : L('總漏水流量', 'Total leakage')}
          </span>
          <b>{drain ? num(now.siteDepth, 1) + ' cm' : num(now.loss, 2) + ' L/s'}</b>
        </span>
      </button>
      {done ? (
        <div className="post-note">
          <button type="button" className="plain" onClick={() => a.open('metrics')}>
            {planName(s.verified.id, L)} · {L('驗證結果', 'Verification')}
            <ChevronRight size={14} />
          </button>
          <p>
            {L('總量誤差', 'Volume difference')} {s.verified.volumeError > 0 ? '+' : ''}
            {num(s.verified.volumeError, 2)} m³
          </p>
        </div>
      ) : proposed ? (
        <div className="line2 suggest">
          <span className="stack">
            <small>
              {preview ? L('生效時間', 'Effective after') : outlook.decision?.monitor ? L('AI 建議','Recommendation') : L('AI 建議', 'AI recommendation')}
            </small>
            <b>{preview ? '+' + choice.delay + ' min' : outlook.decision?.monitor ? L('持續監測','Keep monitoring') : planName(proposed, L)}</b>
          </span>
          <button
            type="button"
            data-test="compare"
            disabled={s.busy}
            className="plain"
            onClick={() => a.open('plans')}
          >
            {L('比較', 'Compare')}
            <ChevronRight size={14} />
          </button>
        </div>
      ) : (
        <p className="small-note">
          {r.status === 'uncertain'
            ? r.profile === 'sparse'
              ? L('現有量測不足以定位，可增加覆蓋率再查。', 'No site confirmed. Try greater coverage.')
              : L('無法排除微弱異常，暫不建議施工。', 'Weak faults remain possible. Work is on hold.')
            : L('未定位到異常，仍可查看全港推演。', 'No fault found. The forecast remains available.')}
        </p>
      )}
      {preview && s.busy ? (
        <SimulationProgress s={s} />
      ) : preview ? (
        <div className="run-actions preview-acts">
          <IconButton
            label={L('返回原況', 'Back to baseline')}
            icon={Undo2}
            onClick={() => a.preview('wait')}
          />
          {s.pre ? (
            <span className="before-note" data-test="locked-preview">
              <LockKeyhole size={13} />
              {L('揭曉後可執行', 'Apply after reveal')}
            </span>
          ) : (
            <Action
              data-test="execute"
              busy={s.busy}
              label={s.busy ? L('重新計算', 'Recomputing') : L('執行並複查', 'Apply & recheck')}
              icon={CircleCheck}
              onClick={a.execute}
            />
          )}
        </div>
      ) : done && ['located', 'partial'].includes(r.status) ? (
        <Action
          data-test="follow"
          icon={RotateCcw}
          label={L('處理剩餘異常', 'Resolve remaining faults')}
          busy={s.busy}
          onClick={a.follow}
        />
      ) : !done && proposed ? (
        <Action
          data-test={s.pre || outlook.decision?.monitor ? 'preview' : 'use-advice'}
          icon={ChartNoAxesCombined}
          label={s.pre || outlook.decision?.monitor ? L('預覽方案','Preview plan') : L('執行建議並複查','Apply & recheck')}
          onClick={s.pre || outlook.decision?.monitor ? () => a.preview() : a.applyNow}
        />
      ) : null}
    </>
  )
}
function Inspector({ s, a }) {
  const { L, inspection: t, en, edit, frame, net } = s
  const i = t?.i,
    e = net.links[i],
    p = t?.point,
    series = frame?.series
  if (!t) return null
  const inspected = !edit && e && s.marked.find((r) => r.i === i && r.point)
  const facility = t.worksite || t.reservoir?.waterworks
  const title =
    facility || t.reservoir
      ? nameOf((facility || t.reservoir).name, en)
      : t.fire
        ? L('消防栓', 'Hydrant')
        : t.gauge
          ? nameOf(t.gauge.name, en)
          : t.mm != null
            ? L('當地雨強', 'Local rainfall')
            : e
              ? inspected && s.active === i && t.offset == null
                ? pinName(s, inspected)
                : nameOf(e.name, en)
              : t.name || L('地圖位置', 'Map location')
  const val = series && e
  const depth = frame && s.drain ? a.depth(p) : null
  const reading = (n, v, u) => (
    <div className="line2" key={n}>
      <span>{n}</span>
      <b>
        {num(v, 3)} {u}
      </b>
    </div>
  )
  const current = s.sites.find((v) => v.i === i)
  return (
    <div className="pininfo">
      <div className="line2">
        <button className="to-pin" onClick={() => a.zoomTo(p)} type="button">
          <MapPin size={15} />
          <strong>{title || e?.id}</strong>
        </button>
        <IconButton
          label={L('關閉位置資料', 'Close details')}
          icon={X}
          size={16}
          onClick={a.closeInfo}
        />
      </div>
      {e && (
        <button className="plain" type="button" onClick={() => a.open('pipe')}>
          {e.id}
          <ChevronRight size={13} />
        </button>
      )}
      <div className="props">
        {t.reservoir && (
          <p>{L('水務署淡水配水庫 · 接駁為推算', 'WSD fresh water reservoir · modelled connection')}</p>
        )}
        {t.worksite && (
          <p>
            {L(
              '水務署位置參考 · 請在圖上點選管段',
              'WSD location only. Tap a mapped main to add a leak.',
            )}
          </p>
        )}
        {facility?.capacity > 0 && (
          <div className="line2">
            <span>{L('公布容量', 'Listed capacity')}</span>
            <b>
              {facility.unit === 'MCM'
                ? num(facility.capacity * 1e6) + ' m³'
                : num(facility.capacity, 4) +
                  ' ' +
                  (facility.unit === 'm3' ? 'm³' : L('百萬公升／日', 'ML/day'))}
            </b>
          </div>
        )}
        {facility?.labelSource === 'alias' && (
          <small>
            {L('中文地名按地政總署地圖補字', 'Place name restored from the Lands Department map')}
          </small>
        )}
        {t.fire && (
          <p>
            {t.fire[2]} · {t.fire[3] === 'FWH' ? L('淡水', 'Fresh water') : L('海水', 'Sea water')}
          </p>
        )}
        {t.gauge &&
          (t.gauge.mm == null ? (
            <p>{L('該站缺測', 'Station unavailable')}</p>
          ) : (
            reading(L('一小時雨量', 'Past hour'), t.gauge.mm, 'mm')
          ))}
        {t.mm != null && reading(L('估算強度', 'Estimated'), t.mm, 'mm/h')}
        {val &&
          (s.drain ? (
            <>
              {reading(L('管段負荷', 'Link load'), series[0][i] * 100, '%')}
              {reading(L('流量', 'Flow'), series[1][i], 'm³/s')}
              {reading(L('入口溢流', 'Inlet spill'), series[2][i] * 1000, 'L/s')}
            </>
          ) : (
            <>
              {reading(L('壓力水頭', 'Pressure head'), series[0][i], 'm')}
              {reading(L('供水流量', 'Flow'), series[1][i], 'L/s')}
              {reading(L('漏水量', 'Leakage'), series[2][i], 'L/s')}
            </>
          ))}
        {depth != null && (
          <div className="line2">
            <span>{L('落點水深', 'Surface depth')}</span>
            <b>{depth ? num(depth, 1) : '< 1'} cm</b>
          </div>
        )}
        {p && (
          <small>
            {p[1].toFixed(5)}° N · {p[0].toFixed(5)}° E
          </small>
        )}
      </div>
      {edit && faultRoute(e) && !facility && !t.reservoir && (
        <button
          type="button"
          className="pin-add"
          onClick={() => (current ? a.activeSite(i) : a.add(routeById(net, i)))}
        >
          {current ? <SlidersHorizontal size={15} /> : <Plus size={15} />}
          {current
            ? L('編輯異常', 'Edit fault')
            : s.drain
              ? L('在這裏設堵塞', 'Set blockage here')
              : L('在這裏設漏水', 'Set leak here')}
        </button>
      )}
    </div>
  )
}
function Timeline({ s, a }) {
  const { L, minute, choice, frame, drain, playing } = s
  const values = choice.frames.map((f) => (drain ? f.wet : f.loss))
  const top = Math.max(...values, 1)
  const path = values
    .map((v, t) => (t ? 'L' : 'M') + t * 10 + ',' + (24 - (22 * v) / top).toFixed(2))
    .join(' ')
  const show = frame?.t ?? minute
  return (
    <div className="time-wrap">
      <Glass className="city-time">
        <div className="line2 time-label">
          <span>
            {drain ? L('模擬積水', 'Modelled wet area') : L('全港漏量', 'Hong Kong leaks')} ·{' '}
            {num(values[show], drain ? 0 : 2)} {drain ? 'm²' : 'L/s'}
          </span>
          <strong>
            <TimeChoice
              id="timeline"
              label={L('預測分鐘', 'Forecast minute')}
              times={Array.from({ length: 31 }, (_, i) => i)}
              value={minute}
              onChange={a.setTime}
              now={L('現在', 'Now')}
            />
            {frame?.t !== minute && <LoaderCircle size={12} className="spin" />}
          </strong>
        </div>
        <div className="time-inner">
          <IconButton
            label={playing ? L('暫停時間軸', 'Pause timeline') : L('播放時間軸', 'Play timeline')}
            icon={playing ? Pause : Play}
            onClick={() => a.patch({ minute: minute === 30 ? 0 : minute, playing: !playing })}
          />
          <div className="track-area">
            <svg
              viewBox="0 0 300 26"
              preserveAspectRatio="none"
              aria-hidden="true"
              onPointerDown={(e) => {
                e.currentTarget.setPointerCapture(e.pointerId)
                tapForecast(e, a.setTime)
              }}
              onPointerMove={(e) => {
                if (e.buttons && e.currentTarget.hasPointerCapture(e.pointerId))
                  tapForecast(e, a.setTime)
              }}
            >
              <path d={path + ' L300 26 L0 26 Z'} fill="currentColor" opacity=".10" />
              <path
                d={path}
                stroke="currentColor"
                strokeWidth="1.65"
                vectorEffect="non-scaling-stroke"
                fill="none"
              />
              <path
                d={'M' + minute * 10 + ',0 v26'}
                stroke="currentColor"
                strokeDasharray="3 2"
                vectorEffect="non-scaling-stroke"
              />
            </svg>

            <div className="ticks">
              {[0, 5, 10, 15, 20, 25, 30].map((t) => (
                <button
                  type="button"
                  onClick={() => a.setTime(t)}
                  className={t === minute ? 'active' : ''}
                  key={t}
                >
                  {t ? '+' + t : L('現在', 'Now')}
                </button>
              ))}
            </div>
          </div>
        </div>
      </Glass>
    </div>
  )
}

function tapForecast(e, setTime) {
  const rect = e.currentTarget.getBoundingClientRect()
  setTime(Math.max(0, Math.min(30, Math.round(((e.clientX - rect.left) * 30) / rect.width))))
}
function Controls({ s, a }) {
  const { L, edit, show, drain, compact, viewport: p, phase } = s
  const title = topName(s)
  return (
    <>
      <aside className={'controls ' + (compact ? 'collapsed' : '') + (show ? ' during' : '')}>
        {compact ? (
          <Glass className="mini-bar">
            <button type="button" onClick={() => a.toggle('compact')}>
              <PanelLeftOpen size={17} />
              {title}
            </button>
          </Glass>
        ) : (
          <Glass className="main-glass">
            <div className="line2 heading">
              <h1>{title}</h1>
              <div className="mini-tools">
                <IconButton
                  label={L('收起操作', 'Hide controls')}
                  icon={PanelLeftClose}
                  size={17}
                  onClick={() => a.toggle('compact')}
                />
              </div>
            </div>
            {edit ? <Setup s={s} a={a} /> : show ? <Result s={s} a={a} /> : <Inspecting s={s} a={a} />}
          </Glass>
        )}
      </aside>
      <div className="map-buttons">
        <Glass className="map-group">
          <DepthButton en={s.en} depth={s.depth} ready={s.ready} onToggle={() => a.toggle('depth')} />
          <IconButton label={L('放大', 'Zoom in')} icon={Plus} onClick={() => a.zoom(1)} />
          <IconButton label={L('縮小', 'Zoom out')} icon={Minus} onClick={() => a.zoom(-1)} />
        </Glass>
        <Glass className="map-group">
          <IconButton label={L('查看全港', 'Fit Hong Kong')} icon={Scan} onClick={a.home} />
          {(edit ? s.sites : s.marked).length > 0 && (
            <IconButton
              label={L('顯示所有異常點', 'Fit all sites')}
              icon={Focus}
              onClick={a.locateAll}
            />
          )}
        </Glass>
      </div>
      {s.inspection && (
        <Glass className="info-glass">
          <Inspector s={s} a={a} />
        </Glass>
      )}
      {show && <Timeline s={s} a={a} />}
      <div className="map-foot">
        <div className="map-scale" style={{ width: p.width }}>
          {shortDistance(p.meters)}
        </div>
        <Glass className="key-card">
          <button type="button" onClick={() => a.open('layers')}>
            {show ? (
              drain ? (
                <>
                  <i className="depth-key" />
                  1–50+ cm
                </>
              ) : (
                <>
                  <i className="pressure-key" />
                  &lt;15–40+ m
                </>
              )
            ) : edit && s.profile && !s.profile.observed ? (
              <>
                <i className="rain-key" />
                0–90+ mm/h
              </>
            ) : (
              <>
                <i className="line-key" />
                {drain ? L('雨水渠', 'Drain') : L('推定供水', 'Supply proxy')}
              </>
            )}
            <i className="dot-key" />
            {L('異常點', 'Fault')}
          </button>
        </Glass>
      </div>
      <button type="button" className="attrib" onClick={() => a.open('about')}>
        {L('合成模擬', 'Simulation')} · © {L('香港特區政府', 'HKSAR Government')} · DATA.GOV.HK · CSDI
      </button>
      {s.toast && (
        <div role="status" className={'city-toast ' + (s.toast.error ? 'warn' : '')}>
          {s.toast.txt}
        </div>
      )}
      <span className="sr-only" aria-live="polite">
        {title} {s.report?.steps ?? ''}
      </span>
    </>
  )
}
export function Dashboard({ s, a }) {
  useEffect(() => {
    const hud = document.querySelector('.district-hud')
    const panel = hud.querySelector('.info-glass') || hud.querySelector('.controls')
    const observer = new ResizeObserver(() =>
      hud.style.setProperty('--ctrl-height', panel.offsetHeight + 'px'),
    )
    observer.observe(panel)
    return () => observer.disconnect()
  }, [!!s.inspection])
  return (
    <>
      <Head s={s} a={a} />
      <div
        className={'district-hud ' + (s.compact ? 'mini' : '') + (s.show ? ' result' : '')}
        data-phase={s.phase}
        data-mode={s.mode}
        data-ready={s.ready}
      >
        <Controls s={s} a={a} />
      </div>
      {s.dialog && <Dialogs s={s} a={a} />}
    </>
  )
}
