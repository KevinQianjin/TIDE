import React, { useEffect, useState, useRef, useMemo } from 'react'
import { Pace } from './sixDesk'
import qr from 'qrcode-generator'
import { CityWorkspace } from './city'
import { MapHelp } from './mapGuide'
import {
  ArrowRight,
  ArrowUpRight,
  ChevronRight,
  CloudRain,
  Copy,
  Droplets,
  History,
  Link2,
  Monitor,
  Pause,
  Play,
  ScanLine,
  ShieldCheck,
  Smartphone,
  Wifi,
  WifiOff,
  X,
  RotateCcw,
} from 'lucide-react'
import { Glass, Segment, IconButton, Action, Sheet } from './glasskit'
import {
  post,
  api,
  read,
  dual,
  fmt,
  modeName,
  experiment,
  Brand,
  Progress,
  Proof,
  Prediction,
  Comparison,
  Files,
  ErrorBar,
  KeyText,
} from './blindShared'
import { Atlas, useAtlas, stagePt, Finder, siteName } from './blindMap'
import { Knowledge, KeyLegend, Evidence, Replay } from './blindEvidence'
const TOKEN = 'tide-display-active-v1'
const live = (r) => !['revealed', 'closed', 'failed'].includes(r)
const createCode = (url) => {
  const q = qr(0, 'M')
  q.addData(url)
  q.make()
  return q.createDataURL(6, 24)
}
function Lobby({ en, night, mode, setMode, busy, make, cases, revisit, existing, close, warning, ui }) {
  const L = dual(en)
  const [open, sheet] = useState(false)
  return (
    <main className="stage" data-state="lobby">
      <Atlas landing {...{ night, en }} />
      <Brand {...ui} />
      <Glass className="welcome start-card">
        <div className="head">
          <ScanLine size={24} />
          <h1>{L('全港管網出題', 'Hong Kong challenge')}</h1>
        </div>
        <p>
          {L(
            '評委掌握答案，AI 靠量測找出異常。',
            'The judge holds the answer. AI has to find it from measurements.',
          )}
        </p>
        {existing ? (
          <>
            <p>
              {L(
                '大屏已有一輪未結束的挑戰。結束後才能重新出題。',
                'A challenge is still active. End it before starting a new one.',
              )}
            </p>
            <button className="action secondary" onClick={close}>
              {L('結束上一輪', 'End previous run')}
            </button>
          </>
        ) : (
          <>
            <Segment
              value={mode}
              onChange={setMode}
              label={L('管網', 'Network')}
              options={[
                ['supply', modeName('supply', en), Droplets],
                ['drain', modeName('drain', en), CloudRain],
              ]}
            />
            <small>
              {mode === 'drain'
                ? L(
                    '渠務署公開管段，可選天文台雨量或自訂降雨。',
                    'Public drains with HKO rainfall or your own showers.',
                  )
                : L(
                    '按道路建立的供水代理網絡，漏水為模擬。',
                    'Road-based supply proxy with simulated leaks.',
                  )}
            </small>
            <Action
              icon={ArrowRight}
              busy={busy}
              label={L('建立挑戰', 'Create challenge')}
              onClick={make}
            />
          </>
        )}
        {warning}
        {cases.length > 0 && (
          <button className="link center" disabled={busy} onClick={() => sheet(true)}>
            <History size={16} />
            {L('往期紀錄', 'Past challenges')} · {cases.length}
          </button>
        )}
      </Glass>
      {open && (
        <Sheet label={L('往期紀錄', 'Past challenges')} close={() => sheet(false)}>
          <div className="list past">
            {cases.map((r) => (
              <button
                key={r.room}
                data-room={r.room}
                disabled={busy}
                onClick={() => {
                  sheet(false)
                  revisit(r.room)
                }}
              >
                <div>
                  <b>
                    {modeName(r.mode, en)} · {experiment(r.experiment, en)}
                  </b>
                  <small>{new Date(r.time).toLocaleString(en ? 'en-GB' : 'zh-HK')}</small>
                </div>
                <span
                  className={
                    r.exact || (r.verified && r.matched && !r.stopped && r.truth > 0) ? 'ok' : 'warn'
                  }
                >
                  {r.hits}/{r.truth} ·{' '}
                  {r.verified === false
                    ? L('核對失敗', 'Mismatch')
                    : r.exact
                      ? L('成功', 'Exact')
                      : r.available === 0
                        ? L('無讀數', 'No data')
                        : r.stopped
                          ? L('已中斷', 'Stopped')
                          : r.matched && r.truth > 0
                            ? L('全中', 'All found')
                            : r.false
                              ? L('有誤報', 'False alarm')
                              : r.truth > r.hits
                                ? L('有漏檢', 'Missed')
                                : L('待確認', 'Uncertain')}
                </span>
                <ChevronRight size={17} />
              </button>
            ))}
          </div>
        </Sheet>
      )}
    </main>
  )
}
function Pairing({ auth, s, en, act, info, busy }) {
  const L = dual(en)
  const url = auth.origin + '/judge#' + s.common.room + '.' + auth.invite + '.' + s.common.server
  const code = useMemo(() => createCode(url), [url])
  const solver = s.common.hardware === 'sparse'
  const [address, select] = useState(info.interfaces[0] || '')
  const [done, copy] = useState(false)
  const remote = !auth.origin.startsWith('http://127.0.0.1:')
  return (
    <div className="pairing">
      <div className="head">
        {remote ? <Smartphone size={21} /> : <Monitor size={21} />}
        <h2>{L('邀請評委', 'Invite the judge')}</h2>
      </div>
      <Segment
        label={L('配對方式', 'Pairing')}
        value={remote ? 'lan' : 'local'}
        options={[
          ['local', L('本機', 'This PC')],
          ['lan', L('同一 Wi-Fi', 'Local Wi-Fi')],
        ]}
        onChange={(kind) => {
          if ((kind === 'lan') !== remote) act(kind === 'lan' ? 'share' : 'local', address)
        }}
      />
      {remote && info.interfaces.length > 1 && (
        <select
          aria-label={L('網絡介面', 'Network interface')}
          value={address}
          onChange={(e) => {
            select(e.target.value)
            act('share', e.target.value)
          }}
        >
          {info.interfaces.map((ip) => (
            <option key={ip}>{ip}</option>
          ))}
        </select>
      )}
      {!remote && !solver && (
        <>
          <p>
            {L(
              '本機演示會另開評委視窗。正式盲測請選同一 Wi-Fi，讓評委使用自己的裝置。',
              'A local demo opens a second window. For judging, select Local Wi-Fi and use a separate device.',
            )}
          </p>
          <a className="action judge-link" href={url} rel="noopener noreferrer" target="_blank">
            {L('開啟評委視窗', 'Open judge window')}
            <ArrowUpRight size={18} />
          </a>
        </>
      )}
      {remote && !solver && (
        <>
          <img className="qr" src={code} alt={L('私人評委配對碼', 'Private pairing code')} />
          <p>
            {L(
              '評委用手機掃碼後，邀請立即失效。僅在可信任的內網使用。',
              'Scan on the judge phone. This one-use link is for a trusted local network.',
            )}
          </p>
        </>
      )}
      {(solver || remote) && (
        <>
          <small>
            {L(
              '獨立評委電腦可開啟 JUDGE.bat 並貼上此連結。',
              'On a separate judge PC open JUDGE.bat and paste this link.',
            )}
          </small>
          <div className="copybox">
            <input
              aria-label={L('私人連結', 'Private link')}
              readOnly
              value={url}
              onFocus={(e) => e.target.select()}
            />
            <button
              onClick={async (e) => {
                const i = e.currentTarget.previousElementSibling
                i.select()
                try {
                  await navigator.clipboard.writeText(url)
                  copy(true)
                  setTimeout(() => copy(false), 1500)
                } catch {
                  i.focus()
                }
              }}
            >
              {done ? L('已複製', 'Copied') : L('複製', 'Copy')}
            </button>
          </div>
        </>
      )}
      {!remote && (
        <small>
          {info.interfaces.length
            ? L(
                '選同一 Wi-Fi 會在私人網絡開啟臨時 HTTP 配對。',
                'Local Wi-Fi opens a temporary HTTP port on your private network.',
              )
            : L('目前找不到可用的內網位址。', 'No private network address available.')}
        </small>
      )}
      {remote && (
        <small>
          {L(
            '若評委無法連線，請檢查兩端網絡與防火牆設定。',
            'If unreachable, check the local network and firewall.',
          )}
        </small>
      )}
    </div>
  )
}
function preview(s, step) {
  if (step == null || step > s.trail.length) return s
  const trail = s.trail.slice(0, step)
  const report = trail.at(-1)?.result || s.initial
  return {
    ...s,
    trail,
    report,
    state: step === 0 ? 'sealed' : report?.pending?.site === -5 ? 'checkpoint' : 'running',
    valueCount: trail.reduce((n, r) => n + r.inputs, 0),
    count: step,
    forecast: null,
    computing: null,
    prediction: null,
    verification: null,
    truth: null,
    paused: false,
    second: step > 1 ? s.second : null,
  }
}
export function Display({ info, ui }) {
  const { en, night } = ui,
    L = dual(en)
  const [mode, setMode] = useState(() =>
    new URL(location.href).searchParams.get('mode') === 'supply' ? 'supply' : 'drain',
  )
  const [forecast, openForecast] = useState(false)
  const [requestPlan, apply] = useState(null)
  function closeOutlook(){ openForecast(false); apply(null) }
  const [evidence, waterSlot] = useState(null)
  const [s, show] = useState(null),
    [busy, wait] = useState(true),
    [msg, fail] = useState('')
  const [cases, history] = useState([]),
    [existing, orphan] = useState(null),
    [archive, past] = useState(false),
    [ask, confirm] = useState(false)
  const [selected, select] = useState(null),
    [veil, setVeil] = useState('merged'),
    [focus, locate] = useState(null),
    [step, setStep] = useState(null)
  const auth = useRef(),
    current = useRef(),
    stamp = useRef(0),
    started = useRef(null),
    offered = useRef(null),
    guard = useRef(false)
  const [data, bad] = useAtlas(s?.common.mode)
  const run = s?.common.room
  const [online, tries] = useState(0)
  const state = s?.state
  useEffect(() => {
    document.querySelector('.panel')?.scrollTo(0, 0)
  }, [state])
  const locked = ['locked', 'received'].includes(state)
  function update(next) {
    const prev = current.current
    if (prev && prev.common.room === next.common.room) {
      if (next.tip.header.n < prev.tip.header.n) return
      const from = next.cursor - next.trail.length
      if (from > prev.trail.length) return
      if (
        from === next.cursor &&
        prev.trail.length === next.cursor &&
        prev.head === next.head &&
        prev.paused === next.paused &&
        prev.pace === next.pace &&
        prev.computing?.minute === next.computing?.minute &&
        prev.computing?.ordinal === next.computing?.ordinal
      )
        return
      next.trail = prev.trail.slice(0, from).concat(next.trail)
    }
    current.current = next
    show(next)
    if (next.judge && auth.current?.invite) {
      delete auth.current.invite
      cache(auth.current)
    }
  }
  function cache(a) {
    auth.current = a
    if (a) localStorage.setItem(TOKEN, JSON.stringify(a))
    else localStorage.removeItem(TOKEN)
  }
  async function initialize() {
    wait(true)
    fail('')
    try {
      const [live, list] = await Promise.all([post('current'), post('history')])
      history(list)
      const a = JSON.parse(localStorage.getItem(TOKEN) || 'null')
      if (live.room && a?.room === live.room) {
        auth.current = a
        update(await read(a.room))
      } else {
        orphan(live.room)
        if (!live.room && a?.room && list.some((r) => r.room === a.room)) {
          cache(null)
          past(true)
          update(await post('review?room=' + a.room))
        }
      }
    } catch {
      fail('CONNECT')
    } finally {
      wait(false)
    }
  }
  useEffect(() => {
    initialize()
  }, [])
  useEffect(() => {
    if (!run || !live(state) || archive) return
    let dead = false,
      alarm
    const tick = async () => {
      const id = stamp.current
      if (!guard.current) {
        try {
          const r = await read(run, current.current?.trail.length || 0)
          if (!dead && id === stamp.current) {
            update(r)
            tries(0)
          }
        } catch {
          if (!dead && id === stamp.current) tries((n) => n + 1)
        }
      }
      if (!dead) {
        const v = current.current
        const fast = v && v.state === 'running' && !v.paused && (v.pace === 0 || v.pace > 2)
        alarm = setTimeout(tick, fast ? 100 : 400)
      }
    }
    alarm = setTimeout(tick, 300)
    return () => {
      dead = true
      clearTimeout(alarm)
    }
  }, [run, state, archive])
  async function call(fn) {
    if (guard.current) return
    guard.current = true
    wait(true)
    stamp.current++
    fail('')
    try {
      await fn()
    } catch (e) {
      fail(e.message === 'HTTP409' ? 'STALE' : e.message === 'NOIP' ? 'NOIP' : 'CONNECT')
    } finally {
      guard.current = false
      wait(false)
    }
  }
  function make() {
    call(async () => {
      const result = await post('create', { mode, hardware: 'adaptive' })
      const { state: next, operator, invite, origin } = result
      cache({ room: next.common.room, operator, invite, origin })
      past(false)
      update(next)
    })
  }
  function go(r) {
    if (!data) return
    select(r.i)
    locate({ point: stagePt(data.mesh, r.i, r.expectedPoint || r.point), zoom: 15.8 })
  }
  function act(verb, address) {
    call(async () => {
      const a = auth.current
      if (verb === 'share' && !address) throw Error('NOIP')
      const res = await post('control', { room: run, token: a.operator, verb, address })
      if (res.origin) cache({ ...a, origin: res.origin })
      else update(res)
    })
  }
  function revisit(room) {
    call(async () => {
      past(true)
      update(await post('review?room=' + room))
    })
  }
  function leave() {
    if (existing || (s && live(state))) confirm(true)
    else discard()
  }
  function discard() {
    confirm(false)
    call(async () => {
      if (existing) await post('cancel', { room: existing })
      else if (s && live(state) && auth.current)
        await post('control', { room: run, token: auth.current.operator, verb: 'close' })
      else if (!archive && s && auth.current)
        await post('control', { room: run, token: auth.current.operator, verb: 'close' })
      current.current = null
      closeOutlook()
      show(null)
      cache(null)
      orphan(null)
      past(false)
      select(null)
      locate(null)
      setStep(null)
      setVeil('merged')
      tries(0)
      await initialize()
    })
  }
  const warning = (
    <ErrorBar
      en={en}
      msg={
        bad
          ? L('離線圖層載入失敗，請重新整理。', 'Unable to load the map. Reload.')
          : online > 3
            ? L('與本機服務失去連線。正在重試。', 'Connection lost. Retrying.')
            : msg === 'NOIP'
              ? L(
                  '沒有內網位址，請連接可信任的 Wi-Fi。',
                  'No private address. Join a trusted Wi-Fi network.',
                )
              : msg === 'STALE'
                ? L('挑戰狀態已更新，請重新整理。', 'Room changed. Reload to sync.')
                : msg
                  ? L(
                      '本機服務沒有完成操作，請重新整理再試。',
                      'Local service unavailable. Reload and retry.',
                    )
                  : ''
      }
      close={msg ? () => fail('') : null}
    />
  )
  const dialog = ask && (
    <Sheet
      label={L('退出這輪挑戰？', 'Exit this challenge?')}
      aria={L('關閉', 'Close')}
      close={() => confirm(false)}
    >
      <p>
        {L(
          '本輪將停止，未揭曉的答案仍留在評委裝置。',
          'Stops this run. Unopened answers stay on the judge device.',
        )}
      </p>
      <div className="exit-options">
        <button type="button" className="action secondary" onClick={() => confirm(false)}>
          {L('取消', 'Cancel')}
        </button>
        <button type="button" className="action danger" onClick={discard}>
          {L('退出挑戰', 'Exit challenge')}
        </button>
      </div>
    </Sheet>
  )
  // Only the operator may start. A failed attempt leaves a manual retry.
  useEffect(() => {
    if (state !== 'sealed' || !data || ask || busy || archive || !auth.current?.operator ||
        guard.current || auth.current.room !== run || started.current === run) return
    started.current = run
    act('start')
  }, [state, data, ask, busy, archive, run])
  useEffect(() => {
    if (s?.common.mode === 'drain' && state === 'received' &&
        s?.forecast?.body?.advice && s.forecast.body.available !== false &&
        !ask && !archive && step === null && offered.current !== run) {
      offered.current = run
      openForecast('received')
    }
  }, [state, s?.forecast, ask, archive, step, run])
  const view = useMemo(() => (s ? preview(s, step) : null), [s, step])
  useEffect(() => {
    if (!s) return
    if (step != null) closeOutlook()
    const i = view.report?.pending?.site
    if (i >= 0 && data && step != null) select(i)
  }, [view?.report?.pending?.site, step])
  if (!s)
    return (
      <>
        <Lobby
          {...{
            ui,
            en,
            night,
            mode,
            setMode,
            busy,
            make,
            cases,
            revisit,
            existing,
            warning,
          }}
          close={leave}
        />
        {dialog}
      </>
    )
  const drain = s.common.mode === 'drain'
  const water =
    drain &&
    !!forecast &&
    step === null &&
    (state === 'received' || (state === 'revealed' && s.verification?.verified))
  const showOutlook = () => {apply(null); openForecast(water ? false : state)}
  function commitPlan(method) {
    const a=s.forecast?.body?.advice
    if (!s.verification?.verified || state!=='revealed' || !a || a.monitor || a.method!==method) return
    apply(method)
    openForecast('revealed')
  }
  if (!drain && forecast === state && (state === 'received' || state === 'revealed'))
    return (
      <CityWorkspace
        packet={s.forecast?.body}
        state={state}
        atlas={data}
        bad={bad}
        room={s.common.room}
        ui={ui}
        onBack={closeOutlook}
        requestPlan={requestPlan}
        pace={s.pace}
      />
    )
  const shown = view.state === 'revealed'
  const active = state === 'running'
  const terminal = ['closed', 'failed'].includes(state)
  const replay = state === 'revealed'
  const pickedMap = (i) => {
    const row = shown
      ? (veil === 'alternative'
          ? s.verification.sourceScore || s.verification.originalScore
          : s.verification
        ).rows.find((r) => r.i === i)
      : view.report?.evidence.find((r) => r.i === i)
    go(row || { i })
  }
  return (
    <main className="stage live" data-state={state} data-water={water ? 'open' : undefined}>
      <Brand {...ui}>
        <button
          type="button"
          className="exit-run"
          data-test="exit"
          onClick={leave}
          title={L('退出挑戰', 'Exit challenge')}
          aria-label={L('退出挑戰', 'Exit challenge')}
        >
          <X size={17} strokeWidth={2.4} />
          <span>{L('退出', 'Exit')}</span>
        </button>
      </Brand>
      <section className="field">
        <Atlas
          en={en}
          night={night}
          data={data}
          water={
            water
              ? {
                  room: s.common.room,
                  packet: s.forecast?.body,
                  evidence,
                  state,
                  ui,
                  onBack: closeOutlook, requestPlan, pace: s.pace,
                }
              : null
          }
          report={view.report}
          confirmed={
            view.prediction
              ? JSON.parse(view.prediction).sites.map((q) => ({ ...q, mu: q.level, positive: true }))
              : null
          }
          trail={view.trail}
          center={focus}
          layer="public"
          phase={view.state}
          paused={view.paused || step!=null}
          truth={view.verification}
          selected={selected}
          veil={veil}
          pickHit={pickedMap}
          noMotion={archive && step === null}
        />
        <div className="map-name">
          {modeName(s.common.mode, en)}
          <span>
            {s.common.mode === 'supply'
              ? L('道路代理網絡', 'Road proxy')
              : L('公開渠段', 'Public drains')}
          </span>
          <span>
            {s.common.hardware === 'sparse'
              ? s.common.mode === 'supply'
                ? 'EPANET'
                : 'SWMM'
              : L('模擬讀數', 'Synthetic readings')}
          </span>
        </div>
        {!water && (view.valueCount > 0 || shown) && <KeyLegend en={en} closed={shown} />}
      </section>
      <Glass className="dock">
        <div className="panel">
          <Progress en={en} s={view.state} />
          {warning}
          {replay && <Replay {...{ s, en, step, setStep }} />}
          {state === 'waiting' ? (
            <Pairing {...{ s, en, info, act, busy }} auth={auth.current} />
          ) : terminal ? (
            <>
              <h2>
                {state === 'failed'
                  ? L('本輪中止', 'Challenge stopped')
                  : L('挑戰已結束', 'Challenge ended')}
              </h2>
              <p>
                {L(
                  '沒有產生成績。請確認 Windows 可建立臨時 AppContainer，再重新開始。',
                  'No grade issued. Check Windows AppContainer support and start a fresh run.',
                )}
              </p>
              <button className="action" onClick={discard}>
                {L('返回', 'Back')}
              </button>
            </>
          ) : shown ? (
            <Comparison
              {...{ s, en, data, go, selected, veil, setVeil }}
              water={water}
              onOutlook={showOutlook}
              onApply={step === null ? commitPlan : null}
            />
          ) : locked ? (
            <>
              <Prediction {...{ s, en, data, go }} water={water} onOutlook={showOutlook} />
              <p className="call">
                {state === 'received'
                  ? L('診斷已送達，等待評委揭曉。', 'Diagnosis saved. Waiting for the judge.')
                  : L(
                      '推理程序已退出，等候評委裝置確認收件。',
                      'Observer exited. Awaiting the judge receipt.',
                    )}
              </p>
            </>
          ) : (
            <>
              <Knowledge s={view} {...{ data, en, go }} />
              {state === 'paired' ? (
                <p>
                  {L(
                    '此畫面只會收到封存憑證及感測讀數。',
                    'The display receives a seal and sensor readings before reveal.',
                  )}
                </p>
              ) : !replay && state === 'sealed' ? (
                <>
                  <KeyText short name={L('封存指紋', 'Seal hash')} value={s.seal} en={en} />
                  <Action
                    busy={busy}
                    disabled={busy || !data}
                    icon={Play}
                    label={busy ? L('正在啟動檢查', 'Starting inspection') : L('標準檢查', 'Standard inspection')}
                    onClick={() => act('start')}
                  />
                </>
              ) : (
                active && (
                  <>
                  <Pace value={s.pace} en={en} disabled={busy} change={(k)=>act('pace-'+k)}/>
                  <Action
                    busy={busy}
                    disabled={busy}
                    alt={!s.paused}
                    icon={s.paused ? Play : Pause}
                    label={s.paused ? L('繼續檢查', 'Resume') : L('暫停檢查', 'Pause')}
                    onClick={() => act(s.paused ? 'resume' : 'pause')}
                  />
                  </>
                )
              )}
            </>
          )}
          {shown && <Files s={s} en={en} />}
          <MapHelp en={en} />
          {!terminal && state !== 'waiting' && (
            <>
              <Evidence s={view} {...{ en, data, go }} waterSlot={water ? waterSlot : null} />
              {step === null && <Proof s={s} en={en} />}
            </>
          )}
          {shown && (
            <button className="action secondary" onClick={discard}>
              <RotateCcw size={16} />
              {L('再次挑戰', 'New challenge')}
            </button>
          )}
        </div>
      </Glass>
      {dialog}
    </main>
  )
}
