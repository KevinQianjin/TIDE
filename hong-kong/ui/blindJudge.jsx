import React, { useEffect, useState, useRef } from 'react'
import { LockKeyhole, Eye, Trash2, Power, Check, Link2, KeyRound, ArrowDownToLine } from 'lucide-react'
import { Glass, Action } from './glasskit'
import {
  read,
  dual,
  fmt,
  experiment,
  Brand,
  Progress,
  Proof,
  Prediction,
  Comparison,
  Files,
  ErrorBar,
  KeyText,
  save,
} from './blindShared'
import { Atlas, useAtlas, stagePt, pinPt } from './blindMap'
import {
  check,
  commit,
  acknowledge,
  connect,
  openSeal,
  invite,
  draft,
  store,
  forget,
  sample,
  device,
} from './blindCustody'

function notice(code, L) {
  const messages = {
    ROUTE: L(
      '請先移動或刪除不在管段上的標記，並檢查兩組題目。',
      'Move or remove any off-route pins in both sets.',
    ),
    OTHER: L(
      '本輪已由另一個評委配對。請使用原裝置。',
      'Another judge is paired. Use the original device.',
    ),
    LINK: L('請貼上大屏提供的完整配對連結。', 'Paste the complete link from the display.'),
    HTTP400: L('本輪已關閉或過期。請重新配對。', 'Room closed or expired. Pair again.'),
    HTTP409: L(
      '狀態已更新或連線中斷。請同步後重試。',
      'State changed or disconnected. Sync to continue.',
    ),
    SOLVER: L(
      '物理求解模式需要在評委電腦上開啟 JUDGE.bat，再貼上配對連結。',
      'Physical mode requires JUDGE.bat on the judge computer. Paste the link there.',
    ),
    METER: L('評委端感測器未能完成量測，請重新載入。', 'Private instrument failed. Reload and retry.'),
    SIGNATURE: L(
      '憑證或次序不符，已停止傳送。請核對原始配對連結。',
      'Receipt or sequence mismatch. Transmission stopped. Check the original link.',
    ),
    STORAGE: L(
      '評委端無法保存憑證。請允許此頁儲存資料。',
      'Cannot save the receipt. Enable local storage before continuing.',
    ),
    SAME: L('設定尚未改變。請調整一個位置或程度。', 'Change at least one location or severity.'),
  }
  return (
    messages[code] ||
    L('暫時無法連線。保持大屏開啟並重試。', 'Unable to connect. Keep the display running and retry.')
  )
}
import { CityWorkspace } from './city'
import { sign } from './blindDevice'

export function Judge({ info, ui }) {
  const { en, night } = ui,
    L = dual(en)
  const [s, set] = useState(null),
    [msg, fail] = useState(''),
    [busy, wait] = useState(false)
  const [link, setLink] = useState(() => invite(info)),
    [d, display] = useState(null)
  const vault = useRef(),
    ready = useRef(false),
    inFlight = useRef(false),
    instrument = useRef(),
    cut = useRef(false)
  const [mute, shut] = useState(false),
    [pin, select] = useState(null),
    [forecast, openForecast] = useState(false)
  const [focus, setFocus] = useState(null),
    [veil, setVeil] = useState('merged')
  const [data, bad] = useAtlas(s?.common.mode, s?.common?.hardware === 'adaptive')
  const v = vault.current
  const [evidence, waterSlot] = useState(null)
  const state = s?.state,
    mode = s?.common.mode
  useEffect(() => {
    document.querySelector('.panel')?.scrollTo(0, 0)
  }, [state])
  const review = state === 'revealed'
  const editMode = state === 'paired' || state === 'checkpoint'
  const privateMap = editMode || !s?.prediction
  const stable = state === 'checkpoint' && d?.exp === 'stable'
  const which = state === 'checkpoint' ? 'after' : d?.side || 'a'
  const world = d && (d[which] || d.a)
  function update(next) {
    const v = vault.current
    if (next.state === 'checkpoint' && !v.draft?.after) {
      v.draft = { ...v.draft, after: v.first.a }
      store(v)
      display(v.draft)
      select(null)
    }
    if (next.prediction && !v.receipt && next.state !== 'locked') throw Error('STORAGE')
    set(next)
  }
  async function perform(action, quiet = false) {
    if (inFlight.current) return
    inFlight.current = true
    if (!quiet) wait(true)
    fail('')
    try {
      const next = await action()
      if (next) update(next)
    } catch (e) {
      if (e.message === 'HTTP409' && vault.current && quiet) {
        try {
          const v = vault.current,
            r = check(v, await read(v.room))
          if (r.head !== s?.head || r.paused) {
            update(r)
            return
          }
        } catch {}
      }
      fail(e.message || 'CONNECT')
    } finally {
      inFlight.current = false
      if (!quiet) wait(false)
    }
  }
  function join(value) {
    perform(async () => {
      const { v, s } = await connect(info, value)
      vault.current = v
      v.draft ??= draft(s.common.mode)
      store(v)
      display(v.draft)
      return s
    })
  }
  useEffect(() => {
    if (!ready.current && link) {
      ready.current = true
      join(link)
    }
  }, [])
  useEffect(() => {
    if (!data || s.common.hardware === 'sparse' || s.prediction) return
    const rig = device(data)
    instrument.current = rig
    return () => {
      instrument.current = null
      rig.close()
    }
  }, [data, !!s?.prediction])
  useEffect(() => {
    if (!s || msg || busy || review || ['failed', 'closed'].includes(state)) return
    const active = state === 'running' && !s.paused && data
    const delay =
      state === 'locked'
        ? 70
        : active
          ? mute
            ? 30
            : s.common.hardware === 'sparse'
              ? 560
              : s.pace === 0 ? 0 : Math.round(970 / (s.pace || 1))
          : state === 'paired' || state === 'checkpoint'
            ? 2500
            : 650
    // A passive refresh must never consume the judge's seal or reveal tap.
    // Only signed writes own the action guard. Ignore any GET overtaken by
    // a click, a different state, or a refresh of the same screen.
    let stale = false
    const timer = setTimeout(async () => {
      if (active || state === 'locked') {
        await perform(
          () => (active ? sample(v, s, instrument.current, () => cut.current) : acknowledge(v, s)),
          true,
        )
        return
      }
      try {
        const fresh = await read(v.room)
        if (!stale && !inFlight.current) update(check(v, fresh))
      } catch (e) {
        if (!stale && !inFlight.current) fail(e.message || 'CONNECT')
      }
    }, delay)
    return () => {
      stale = true
      clearTimeout(timer)
    }
  }, [s, msg, busy, data, mute])
  function sync() {
    if (!s) {
      join(link)
      return
    }
    if (['OUTSIDE', 'LIMIT', 'SAME', 'DUPLICATE', 'ROUTE'].includes(msg)) {
      fail('')
      return
    }
    perform(async () => check(v, await read(v.room)))
  }
  function edit(newData) {
    if (!editMode || busy) return
    try {
      v.draft = newData
      store(v)
      display(newData)
      fail('')
    } catch {
      fail('STORAGE')
    }
  }
  function go(r) {
    const point = stagePt(data.mesh, r.i, r.expectedPoint || r.point)
    select(r.i)
    setFocus({ point, zoom: 15.5 })
  }
  function reset() {
    forget(v)
    location.replace(info.solver ? '/pair' : '/judge')
  }
  const error = bad
    ? L('離線地圖未能載入。請重新整理。', 'Offline map unavailable. Reload.')
    : msg === 'OUTSIDE'
      ? L('請在香港範圍內選點。', 'Choose a location in Hong Kong.')
      : msg === 'LIMIT'
        ? L('已達本輪上限。', 'Reached the limit for this run.')
        : msg
          ? notice(msg, L)
          : ''
  const settings = s && <Proof s={s} en={en} />
  const bar = <ErrorBar en={en} msg={error} retry={bad ? () => location.reload() : sync} />
  const initial = !s || state === 'closed' || state === 'failed'
  if (initial)
    return (
      <main className="stage" data-state={state || 'pair'}>
        <Atlas landing en={en} night={night} />
        <Brand {...ui} privateView />
        <Glass className="welcome start-card">
          <div className="head">
            <KeyRound size={23} />
            <h1>{L('私人評委端', 'Private judge')}</h1>
          </div>
          {s ? (
            <>
              <p>{L('這輪挑戰已關閉。', 'This challenge has ended.')}</p>
              <button className="action" onClick={reset}>
                {L('清除本機副本', 'Clear local copy')}
              </button>
            </>
          ) : busy ? (
            <p className="row">
              <span className="spin" />
              {L('正在驗證邀請', 'Verifying invitation')}
            </p>
          ) : (
            <>
              {info.solver ? (
                <>
                  <p>
                    {L(
                      '請確認連結來自可信任的大屏，貼上後在這台電腦出題。',
                      'Verify the display, then paste its pairing link to set up a private world here.',
                    )}
                  </p>
                  <input
                    aria-label={L('配對連結', 'Pairing link')}
                    type="url"
                    autoComplete="off"
                    value={link}
                    onChange={(e) => setLink(e.target.value)}
                    placeholder="http://…/judge#…"
                  />
                  <Action
                    label={L('配對', 'Pair')}
                    onClick={() => join(link)}
                    disabled={!link.trim()}
                    icon={Link2}
                  />
                </>
              ) : (
                !link && <p>{L('請掃描大屏的新邀請碼。', 'Scan a new code on the display.')}</p>
              )}
              {bar}
            </>
          )}
        </Glass>
      </main>
    )
  if (editMode && !stable) {
    const draftWith = (w, available, noisePct) => ({
      ...d,
      [which]: stable ? v.first.a : w,
      available,
      noisePct,
    })
    return (
      <CityWorkspace
        editKey={which}
        question={
          s.common.hardware === 'adaptive'
            ? {
                exp: d.exp,
                noiseChoices: s.common.noiseChoices,
                side: which,
                checkpoint: state === 'checkpoint',
                choose:
                  state === 'paired'
                    ? (exp) => edit({ ...d, exp, side: exp === 'swap' ? d.side : 'a' })
                    : null,
                select: (side) => edit({ ...d, side }),
              }
            : null
        }
        atlas={data}
        bad={bad}
        ui={ui}
        scenario={world}
        state={state}
        draftAvailability={d.available}
        draftNoise={d.noisePct}
        loading={busy}
        hardware={s.common.hardware}
        problem={error}
        sync={sync}
        locked={d.exp !== 'normal'}
        label={state === 'checkpoint' ? L('第二次封存並繼續', 'Seal again and continue') : L('封存並啟動檢查', 'Seal & start inspection')}
        onDraft={(w, n, f) => edit(draftWith(w, n, f))}
        onSeal={(w, n, f) => perform(() => commit(v, s, draftWith(w, n, f), data.mesh))}
      />
    )
  }
  const drain = s.common.mode === 'drain'
  const water = drain && !!forecast && (state === 'received' || (review && s.verification?.verified))
  const showOutlook = () => openForecast(water ? false : state)
  if (!drain && (review || state === 'received') && forecast === state)
    return (
      <CityWorkspace
        atlas={data}
        bad={bad}
        room={s.common.room}
        packet={s.forecast?.body}
        ui={ui}
        state={state}
        onBack={() => openForecast(false)}
        signature={sign(v.room, 'outlook', s.forecast.head, { room: v.room }, v.key)}
      />
    )
  const pred = s.prediction && JSON.parse(s.prediction)
  const source = s.second ? v.second?.world : v.first?.a
  const shown = source
  const at = privateMap ? shown?.sites : undefined
  return (
    <main className="stage live private" data-state={state} data-water={water ? 'open' : undefined}>
      <Brand {...ui} privateView />
      <section className="field">
        <Atlas
          en={en}
          night={night}
          data={data}
          stationReplies={s.stationReplies}
          layer={privateMap ? 'judge' : 'display'}
          water={
            water
              ? {
                  room: s.common.room,
                  packet: s.forecast?.body,
                  evidence,
                  state,
                  ui,
                  onBack: () => openForecast(false),
                  signature: sign(v.room, 'outlook', s.forecast.head, { room: v.room }, v.key),
                }
              : null
          }
          sites={at}
          cells={privateMap ? shown?.cells : []}
          active={pin}
          report={
            pred ? { evidence: pred.sites.map((r) => ({ ...r, mu: r.level, positive: true })) } : null
          }
          pickHit={pred ? (i) => go(pred.sites.find((q) => q.i === i) || { i }) : null}
          center={focus}
          phase={state}
          truth={s.verification}
          selected={pin}
          veil={veil}
        />
      </section>
      <Glass className="dock">
        <div className="panel">
          <Progress en={en} s={state} />
          {bar}
          {stable ? (
            <>
              <div className="head">
                <LockKeyhole size={21} />
                <h2>{L('原題複測', 'Repeat unchanged')}</h2>
              </div>
              <p>
                {L(
                  '已完成初查。用同一份設定再量度一次，確認兩次觀測是否一致。',
                  'Initial survey complete. Repeat with the same setup to check for a false change alert.',
                )}
              </p>
              <Action
                busy={busy}
                label={L('第二次封存並繼續', 'Seal again and continue')}
                icon={LockKeyhole}
                onClick={() => perform(() => commit(v, s, d, data.mesh))}
              />
              {settings}
            </>
          ) : review ? (
            <>
              <Comparison
                {...{ s, en, data, go, veil, setVeil }}
                selected={pin}
                water={water}
                onOutlook={showOutlook}
              />
              <Files s={s} en={en} prefix={info.solver ? new URL(v.link).origin : ''} />
              <div className="receipt-tools">
                {settings}
                <button
                  className="link"
                  aria-label={L('清除此裝置的本輪資料', 'Clear this run on this device')}
                  onClick={reset}
                >
                  <Trash2 size={15} />
                  {L('清除本輪', 'Clear this run')}
                </button>
              </div>
            </>
          ) : pred ? (
            <>
              <Prediction privateView {...{ s, en, data, go }} water={water} onOutlook={showOutlook} />
              {state === 'received' && !s.forecast ? (
                <small className="outlook-status">
                  {L('預測封存後可揭曉。', 'Reveal is available once the forecast is sealed.')}
                </small>
              ) : state === 'received' ? (
                <>
                  <div className="sticky">
                    <Action
                      alt
                      label={L('揭曉真相', 'Reveal answer')}
                      onClick={() => perform(() => openSeal(v, s))}
                      busy={busy}
                      icon={Eye}
                    />
                    <small>
                      {L(
                        '揭曉後將公開答案，並寫入驗證包。',
                        'Revealing publishes your answer in the report.',
                      )}
                    </small>
                  </div>
                  <div className="receipt-tools">
                    <small className="ok row">
                      <Check size={14} />
                      {L('已封存 · AI 已退出', 'Sealed · AI exited')}
                    </small>
                    <button
                      className="link"
                      aria-label={L('另存預測憑證', 'Save prediction receipt')}
                      onClick={() => save('TIDE-lock-' + v.room.slice(0, 8), v.receipt)}
                    >
                      <ArrowDownToLine size={16} />
                      {L('另存預測憑證', 'Save receipt')}
                    </button>
                  </div>
                  <div className="receipt-tools">
                    <details className="line">
                      <summary>{L('比對我的設定', 'My answer')}</summary>
                      {[source, ...(v.first.b ? [v.first.b] : [])].map((q, j) => (
                        <div key={j} className="sub">
                          <b>
                            {v.first.b ? (j ? 'B' : 'A') : L('封存答案', 'Sealed answer')} ·{' '}
                            {q.sites.length}
                          </b>
                          {q.sites.map((r) => (
                            <button
                              className="link"
                              key={r[0]}
                              onClick={() => go({ i: r[0], point: pinPt(r) })}
                            >
                              {data?.mesh.links[r[0]].id} · {r[1]}%
                            </button>
                          ))}
                        </div>
                      ))}
                    </details>
                    {settings}
                  </div>
                </>
              ) : (
                <p className="row">
                  <span className="spin" />
                  {L('正在保存預測', 'Saving prediction')}
                </p>
              )}
              {state !== 'received' && settings}
            </>
          ) : (
            <>
              <div className="head">
                <LockKeyhole size={21} />
                <h2>
                  {state === 'sealed'
                    ? L('答案已封存', 'Answer sealed')
                    : s.paused
                      ? L('大屏已暫停', 'Display paused')
                      : L('正在提供量測', 'Serving measurements')}
                </h2>
              </div>
              <p>
                {state === 'sealed'
                  ? L(
                      '大屏將自動開始檢查。請保持本頁開啟，讓測站回傳讀數。',
                      'Inspection starts automatically. Keep this page open to supply readings.',
                    )
                  : L(
                      '請保持本頁開啟。評委設定仍保存在此裝置。',
                      'Keep this page open. Settings remain on this device.',
                    )}
              </p>
              <div className="muted row spread">
                <span>
                  {experiment(d.exp, en)}
                  {v.first?.available != null ? ' · ' + v.first.available + '%' : ''}
                  {v.first?.noisePct && ' · ' + v.first.noisePct / 100 + '×'}
                </span>
                <b>
                  {fmt(s.valueCount)} {L('讀數', 'readings')}
                </b>
              </div>
              <KeyText en={en} short name={L('封存指紋', 'Seal hash')} value={s.second || s.seal} />
              {state === 'running' && d.exp !== 'off' && (
                <button
                  disabled={mute}
                  onClick={() => {
                    cut.current = true
                    shut(true)
                  }}
                  className="action secondary"
                >
                  <Power size={17} />
                  {mute ? L('正在停止', 'Stopping') : L('關閉感測器並停止', 'Stop sensor feed')}
                </button>
              )}
              <button
                className="link"
                onClick={() =>
                  save('TIDE-private-' + v.room.slice(0, 8), {
                    first: v.first,
                    second: v.second || null,
                    seal: s.seal,
                    secondSeal: s.second,
                  })
                }
              >
                <ArrowDownToLine size={16} />
                {L('保留私人答案副本', 'Save private answer')}
              </button>
              {settings}
            </>
          )}
          {water && (
            <details className="line evidence" data-test="water-evidence">
              <summary>{L('檢查證據', 'Inspection evidence')}</summary>
              <div className="evidence-slot" ref={waterSlot} />
            </details>
          )}
        </div>
      </Glass>
    </main>
  )
}
