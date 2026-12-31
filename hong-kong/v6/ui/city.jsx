import { FloodBoard } from './floodBoard'
import { FaultLens } from './faultLens'
import React, { useState, useEffect, useLayoutEffect, useRef, useMemo } from 'react'
import { toWorld, fromWorld, loadExtras } from './cityWorld'
import { depthPreference } from './terrain'
import { DistrictAtlas } from './cityatlas'
import { hash } from './blindDevice'
import { example, onNetwork, inside, east, parseFrame, atDepth, nameOf, stamp, clamp } from './citygeo'
import { Dashboard } from './citypanels'

const $ = (id) => document.getElementById(id)
const normal = {
  phase: 'edit',
  progress: null,
  active: null,
  cloud: null,
  rain: 'site',
  busy: false,
  paused: false,
  report: null,
  minute: 0,
  playing: false,
  frame: null,
  outlook: null,
  verified: null,
  which: 'wait',
  detail: null,
  highlight: null,
  sheet: false,
  inspection: null,
  dialog: '',
  pointGroup: null,
  toast: null,
  round: 1,
  limits: null,
  audit: null,
  compact: false,
}
function preferences() {
  const url = new URL(location.href)
  const en =
    url.searchParams.has('en') ||
    url.searchParams.get('lang') === 'en' ||
    (!url.searchParams.has('lang') && localStorage.getItem('tide-hongkong-lang') === 'en')
  const theme = url.searchParams.get('theme') || localStorage.getItem('tide-hongkong-theme') || 'light'
  return {
    en,
    night: theme === 'dark',
    mode: url.searchParams.get('mode') === 'supply' ? 'supply' : 'drain',
    availability: 100,
    depth: depthPreference(),
    names: true,
    pipes: true,
    infrastructure: true,
    relief: true,
    opacity: 64,
    speed: 1,
  }
}
async function get(url) {
  const response = await fetch(url)
  if (!response.ok) throw new Error('Read ' + response.status)
  return response.json()
}
async function submit(path, body, raw = false, signal) {
  const response = await fetch(path, {
    method: 'POST',
    body: JSON.stringify(body),
    headers: { 'Content-Type': 'application/json' },
    signal,
  })
  if (!response.ok) {
    const msg = await response.json().catch(() => ({}))
    throw new Error(msg.error || 'HTTP ' + response.status)
  }
  return raw ? response.arrayBuffer() : response.json()
}
function App({
  data,
  ui,
  scenario,
  room,
  signature,
  onDraft,
  onSeal,
  onBack,
  loading,
  problem,
  sync,
  label,
  locked,
  question,
  editKey,
  hardware,
  draftAvailability,
  draftNoise,
  state,
  packet,
  requestPlan,
  pace,
  inline,
}) {
  const [s, set] = useState(() => {
    const mode = data.supply ? 'supply' : 'drain'
    const restored = fromWorld(data[mode], scenario, data.snapshots)
    return {
      ...preferences(),
      speed: pace ?? 1,
      ...normal,
      phase: room ? 'starting' : 'edit',
      busy: !!room,
      mode,
      en: ui.en,
      night: ui.night,
      availability: draftAvailability ?? 100,
      noisePct: draftNoise ?? 100,
      snapshots: restored.snapshots,
      [mode]: restored.config,
      viewport: { zoom: 9.6, meters: 2000, width: 80, mpp: 20 },
      ready: !!inline,
    }
  })
  const post = (verb, body, raw = false, signal) => {
    if (verb === 'refresh') return submit('/api/refresh', {})
    if (!room) throw Error('No verified room')
    return submit(
      '/blind/after/' + verb,
      { ...body, room, ...(verb === 'open' ? {} : { round: body.round ?? session.current.round }) },
      raw,
      signal,
    )
  }
  const atlas = useRef(),
    live = useRef(),
    session = useRef({ id: 0, token: null, round: 1, cache: new Map() }),
    timer = useRef()
  const events = useRef()
  const patch = (v) => set((t) => ({ ...t, ...(typeof v === 'function' ? v(t) : v) }))
  const mode = s.mode,
    d = s[mode],
    drain = mode === 'drain',
    net = data[mode],
    weather = d.weather
  const { sites } = d,
    cells = weather.cells
  const profile = s.snapshots.find(
    (v) => v.name === weather.kind && (!weather.issued || v.issued === weather.issued),
  )
  const en = inline ? ui.en : s.en,
    L = (a, b) => (en ? b : a)
  const edit = s.phase === 'edit',
    checking = ['inspect', 'review'].includes(s.phase),
    done = s.phase === 'verified'
  const choice = done ? s.verified : s.outlook?.choices?.find((row) => row.id === s.which)
  const phase = s.phase,
    show = !!choice && ['forecast', 'preview', 'verified'].includes(phase)
  const validKey = done ? 'verified' : s.which
  const frame = show && s.frame?.key === validKey ? s.frame : null
  const drawnMinute = frame?.t ?? s.minute
  const reading = choice?.frames?.[drawnMinute]
  const marked = useMemo(() => {
    if (!s.report || s.report.sweeps < (s.report.profile === 'sparse' ? 1 : 2) || edit) return []
    const cleared = done ? s.outlook?.choices.find((p) => p.id === s.verified.id)?.work || [] : []
    const result = s.report.evidence
      .filter((r) => r.positive || (checking && r.p > 0.055))
      .map((e) => {
        const estimate = choice?.residual?.find((v) => v.i === e.i)
        if (!done && estimate && drawnMinute >= choice.delay)
          return { ...e, mu: estimate.level, fixed: estimate.level <= 0 }
        return e
      })
    if (done)
      for (const i of cleared)
        if (!result.some((v) => v.i === i)) {
          const old = s.original?.evidence.find((v) => v.i === i)
          if (old && s.report.profile === 'sparse') {
            const tested = s.report.evidence.find((q) => q.i === i)
            result.push({
              ...old,
              positive: false,
              uncertain: tested?.verdict !== 'negative',
              fixed: false,
              retested: tested?.verdict === 'negative',
              p: tested?.p ?? 0,
            })
          } else if (old) result.push({ ...old, fixed: s.report.status !== 'uncertain' })
        }
    // Recover the user's pin numbering only for display, after inference has
    // finished. Do not add any absent point or replace an estimated position.
    if (s.report.pending) return result
    const numbers = new Map(sites.map((e, j) => [e.i, j + 1]))
    let next = sites.length
    return result
      .map((e) => ({ ...e, displayNo: numbers.get(e.i) ?? ++next }))
      .sort((a, b) => a.displayNo - b.displayNo)
  }, [s.report, choice, drawnMinute, done, edit, checking, s.outlook, s.verified, s.original, sites])
  const v = {
    ...s,
    problem,
    label,
    locked,
    question,
    hardware,
    sync,
    loading,
    pre: state === 'received',
    config: d,
    net,
    sites,
    cells,
    profile,
    weather,
    choice: show ? choice : null,
    drain,
    frame,
    marked,
    mode,
    en,
    L,
    data,
    edit,
    checking,
    done,
    show,
    reading,
    phase,
  }
  live.current = v
  function clearSession() {
    const job = session.current
    job.id++
    job.cache.clear()
    if (job.token) post('close', { token: job.token }).catch(() => {})
    job.token = null
    job.round = 1
  }
  function notify(zh, eng, error = false) {
    const txt = live.current.en ? eng : zh
    clearTimeout(timer.current)
    patch({ toast: { txt, error } })
    timer.current = setTimeout(() => patch({ toast: null }), error ? 5000 : 2900)
  }
  function fail(e) {
    console.error(e)
    patch({ busy: false, paused: true, playing: false })
    if (e.message === 'FORECAST')
      notify('預測與封存紀錄不符，已停止顯示。', 'The signed forecast differs. Playback stopped.', true)
    else if (/older simulation/i.test(e.message))
      notify(
        '已開啟 8 個檢查，請關閉不用的分頁後重試。',
        'Eight sessions are active. Close an unused tab and retry.',
        true,
      )
    else if (/expired|closed/i.test(e.message))
      notify(
        '本機情境已過期，請返回設定重試。',
        'Local session expired. Return to setup and try again.',
        true,
      )
    else
      notify(
        '未能完成這一步。保留設定，可重試。',
        'Could not finish this step. Your setup is saved. Try again.',
        true,
      )
  }
  function reset() {
    clearSession()
    onBack?.()
  }
  function config(fields, other = {}) {
    patch((a) => ({ [a.mode]: { ...a[a.mode], ...fields }, ...other }))
  }
  function setWeather(fields, other = {}) {
    config({ weather: { ...weather, ...fields } }, other)
  }
  function activeSite(i, want = false) {
    const list = edit ? sites : marked
    const item = list.find((v) => v.i === i)
    const e = net.links[i]
    const point = item?.point || [e.x, e.y]
    patch({
      active: i,
      cloud: null,
      rain: 'site',
      highlight: null,
      inspection: edit ? null : { i, point },
      dialog: '',
      compact: false,
    })
    if (want) atlas.current?.focus(point, s.dialog === 'points' && s.pointGroup ? 20.15 : 17.65)
  }
  function missRoute() {
    if (!s.pipes) {
      patch({ pipes: true })
      return notify('已顯示管網，請點選一條路線。', 'Network shown. Select a mapped line.')
    }
    if (drain)
      return notify(
        '請點選圖上已有的渠段，可放大地圖再選。',
        'Tap a mapped drain. Zoom in for a closer look.',
      )
    return notify(
      '請點選圖上已有的供水管段，可放大地圖再選。',
      'Tap a mapped water main. Zoom in for a closer look.',
    )
  }
  function setPin(entry, previous = null) {
    if (!edit) return
    if (!entry) return missRoute()
    const old = previous == null ? null : sites.find((e) => e.i === previous)
    if (previous != null && !old) return
    const found = sites.find((e) => e.i === entry.i && e.i !== previous)
    if (found) {
      if (old)
        return notify(
          '該管段已標記，原位置不變。',
          'That link is marked. Your original pin is unchanged.',
        )
      return activeSite(found.i)
    }
    if (!old && sites.length >= 96)
      return notify('每輪最多可設 96 個異常點。', 'Up to 96 sites per run.')
    const item = { ...entry, level: old?.level ?? 80 }
    clearTimeout(timer.current)
    config(
      { sites: old ? sites.map((e) => (e.i === previous ? item : e)) : [...sites, item] },
      {
        active: item.i,
        cloud: null,
        rain: 'site',
        pipes: true,
        inspection: null,
        dialog: '',
        compact: false,
        highlight: null,
        toast: null,
      },
    )
    return item
  }
  function add(entry) {
    return setPin(entry)
  }
  function movePin(i, entry) {
    return setPin(entry, i)
  }
  function changeSite(i, level) {
    config({ sites: sites.map((v) => (v.i === i ? { ...v, level } : v)) })
  }
  function remove(i) {
    config(
      { sites: sites.filter((q) => q.i !== i) },
      { active: null, inspection: null, highlight: null },
    )
  }
  function shower(p) {
    if (cells.length >= 32)
      return notify('這一輪已設 32 個雨區。', 'This run already has 32 local showers.')
    const cell = {
      point: p,
      radius: Math.round(clamp(s.viewport.mpp * 65, 100, 4000) / 25) * 25,
      intensity: Math.min(220, weather.intensity + 55),
    }
    setWeather(
      { kind: 'manual', issued: null, cells: [...cells, cell] },
      { active: null, cloud: cells.length, compact: false, inspection: null },
    )
  }
  function changeCloud(index, fields) {
    setWeather({ cells: cells.map((q, j) => (j === index ? { ...q, ...fields } : q)) })
  }
  function deleteCloud(index) {
    setWeather({ cells: cells.filter((q, j) => j !== index) }, { cloud: null })
  }
  function atPin(p) {
    if (!profile) return 0
    const u = profile.samples
      .map(([x, y, q]) => ({
        q,
        w: Math.max(1, ((p[0] - x) * 102915) ** 2 + ((p[1] - y) * 110735) ** 2),
      }))
      .sort((a, b) => a.w - b.w)
      .slice(0, 4)
    return clamp(
      (u.reduce((v, r) => v + r.q / r.w, 0) / u.reduce((v, r) => v + 1 / r.w, 0)) *
        (profile.observed ? 1 : 2),
      0,
      220,
    )
  }
  function hit(h, p) {
    if (h.kind === 'stack') return patch({ dialog: 'points', pointGroup: h.pack.ids, toast: null })
    if (h.kind === 'site') return activeSite(h.i)
    if (h.kind === 'cloud')
      return patch({ rain: 'cloud', active: null, cloud: h.index, inspection: null, compact: false })
    if (h.kind === 'gauge')
      return patch({ inspection: { point: h.item.point, gauge: h.item }, compact: false })
    if (h.kind === 'worksite') return inspect({ point: h.item.point, worksite: h.item })
    if (h.kind === 'reservoir')
      return patch({
        inspection: { point: h.item.point, reservoir: h.item, i: h.item.i },
        highlight: h.item.i,
        compact: false,
      })
    if (h.kind === 'hydrant')
      return patch({ inspection: { point: h.item.slice(0, 2), fire: h.item }, compact: false })
  }
  function inspect(row) {
    patch({ inspection: row, highlight: row.i ?? null, active: row.i ?? null, compact: false })
  }
  function openView(details) {
    patch({
      inspection: details,
      highlight: details?.i ?? null,
      dialog: '',
      compact: false,
      active: null,
    })
    if (details?.point) atlas.current?.focus(details.point, details.zoom ?? 17.2)
  }
  function locateAll() {
    const visible = edit ? sites : marked
    if (visible.length)
      atlas.current.fit(
        visible.map((o) => o.point || [net.links[o.i].x, net.links[o.i].y]),
        true,
        17.65,
      )
    else atlas.current.home()
  }
  function refSheet(open) {
    patch({ sheet: open, dialog: '' })
    if (open) atlas.current.focus([114.0435, 22.4521], 16.44)
  }
  events.current = {
    hit,
    add,
    movePin,
    shower,
    inspect,
    sample: (p) => inspect({ point: p, mm: atPin(p) }),
    error: (err) => {
      console.warn(err)
      notify('底圖部分資料未載入。', 'Part of the map could not load.', true)
    },
    outside: () => notify('請在香港範圍內選點。', 'Choose a point inside Hong Kong.'),
    ready: () => patch({ ready: true }),
    scale: (viewport) => patch({ viewport }),
    moving: () => {},
  }
  useLayoutEffect(() => {
    if (inline) {
      atlas.current = { focus: inline.focus }
      return () => {
        clearSession()
        clearTimeout(timer.current)
      }
    }
    const proxy = new Proxy(
      {},
      {
        get:
          (_, k) =>
          (...a) =>
            events.current[k]?.(...a),
      },
    )
    const map = new DistrictAtlas($('map'), $('flow'), data, proxy, s.night, s.depth)
    atlas.current = map
    map.set(live.current)
    return () => {
      map.destroy()
      clearSession()
      clearTimeout(timer.current)
    }
  }, [])
  useLayoutEffect(() => {
    if (inline) return
    atlas.current?.set(v)
    document.documentElement.classList.toggle('dark', s.night)
    document.documentElement.lang = en ? 'en' : 'zh-HK'
    document.title = L('TIDE · 香港水務地圖', 'TIDE · Hong Kong water networks')
  }, [s])
  useEffect(() => {
    const quit = (e) => {
      const token = session.current.token
      if (!token || e.persisted) return
      navigator.sendBeacon(
        '/blind/after/close',
        new Blob([JSON.stringify({ token, room, round: session.current.round })], {
          type: 'application/json',
        }),
      )
    }
    function alive() {
      const token = session.current.token
      if (token) post('alive', { token }).catch(() => {})
    }
    const lease = window.setInterval(alive, 40000)
    document.addEventListener('visibilitychange', alive)
    window.addEventListener('pageshow', alive)
    window.addEventListener('pagehide', quit)
    return () => {
      window.clearInterval(lease)
      window.removeEventListener('pageshow', alive)
      window.removeEventListener('pagehide', quit)
      document.removeEventListener('visibilitychange', alive)
    }
  }, [])
  async function api(verb, params = {}, raw = false, signal) {
    const { token, round } = session.current
    if (!token) throw new Error('Session closed')
    return post(verb, { ...params, token, round }, raw, signal)
  }
  useEffect(() => {
    if (!s.busy || !['solve', 'preview'].includes(phase)) return
    const expected = phase === 'solve' ? 'predict' : 'execute'
    const controller = new AbortController()
    let timer
    async function poll() {
      try {
        const { progress } = await api('progress', {}, false, controller.signal)
        if (!controller.signal.aborted && progress?.job === expected) patch({ progress })
      } catch {
        // The primary request owns errors. A missing progress sample is harmless.
      }
      if (!controller.signal.aborted) timer = setTimeout(poll, 420)
    }
    poll()
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [phase, s.busy, s.round])
  // Only out-of-band local draft storage is allowed during setup.
  const side = useRef(editKey)
  // Reuse the same map, camera and resources when the judge changes A/B.
  // The browser must not request any tiles or even reload assets on this action.
  useLayoutEffect(() => {
    if (!edit || editKey === side.current) return
    side.current = editKey
    const restored = fromWorld(net, scenario, s.snapshots)
    patch({ ...normal, [mode]: restored.config, snapshots: restored.snapshots })
  }, [editKey, edit])
  const encoded = useMemo(() => (edit ? toWorld(mode, d, profile) : null), [edit, d, profile, mode])
  useEffect(() => {
    if (edit && encoded) onDraft(encoded, s.availability, s.noisePct)
  }, [encoded, s.availability, s.noisePct])
  function start() {
    if (!edit || s.busy || loading || s.updating || !s.ready) return
    if (!onNetwork(net, encoded))
      return notify(
        '請移動或刪除不在管段上的舊標記。',
        'Move or remove off-route pins before sealing.',
        true,
      )
    onSeal(encoded, s.availability, s.noisePct)
  }
  async function adopt() {
    if (!room || session.current.token) return
    const cur = session.current.id
    patch({ phase: 'starting', busy: true })
    try {
      const result = await post('open', signature ? { signature } : {})
      if (cur !== session.current.id) {
        post('close', { token: result.token }).catch(() => {})
        return
      }
      session.current.token = result.token
      session.current.round = result.round
      patch({ report: result.report, round: result.round })
      await predict()
    } catch (e) {
      if (cur === session.current.id) fail(e)
    }
  }
  useEffect(() => {
    if (s.ready && room) adopt()
  }, [s.ready, room])
  async function predict() {
    const id = session.current.id
    patch({
      phase: 'solve',
      progress: null,
      busy: true,
      paused: false,
      inspection: null,
      dialog: '',
      highlight: null,
      active: null,
      frame: null,
    })
    try {
      const result = await api('predict')
      if (
        packet &&
        session.current.round === 1 &&
        (!result.snapshot || hash(result.snapshot) !== packet.summary)
      )
        throw Error('FORECAST')
      const outlook = result.snapshot ? JSON.parse(result.snapshot) : result
      if (session.current.id !== id) return
      patch({
        outlook,
        busy: false,
        phase: 'forecast',
        which: 'wait',
        minute: 0,
        playing: true,
        frame: null,
      })
      setTimeout(() => {
        if (inline || id !== session.current.id || live.current.phase !== 'forecast') return
        const points = live.current.marked.filter((p) => p.point).map((p) => p.point)
        if (points.length) atlas.current.fit(points, true, 17.3)
      }, 125)
    } catch (e) {
      if (session.current.id === id) fail(e)
    }
  }
  const accepted = useRef(null)
  // A single, explicit user action. Only the verified first-round
  // recommendation can be carried from the score into the simulation.
  useEffect(() => {
    if (state !== 'revealed' || !requestPlan || s.busy || s.round !== 1 ||
        s.outlook?.decision?.monitor || s.outlook?.recommended !== requestPlan ||
        packet?.advice?.method !== requestPlan || packet?.advice?.monitor) return
    if (phase === 'forecast' && !accepted.current) {
      accepted.current = 'preview'
      preview(requestPlan)
    } else if (phase === 'preview' && s.which === requestPlan && accepted.current === 'preview') {
      accepted.current = 'accepted'
      execute()
    }
  }, [requestPlan, s.outlook, phase, s.which, s.busy, state, s.round])
  async function execute(direct = false) {
    if (state !== 'revealed' || !s.outlook || s.busy) return
    const immediate = direct === true
    const work = immediate ? s.outlook.recommended : s.which
    if (!work || work === 'wait') return
    if (immediate ? (phase !== 'forecast' || s.outlook.decision?.monitor) : phase !== 'preview') return
    const id = session.current.id
    patch({
      busy: true,
      progress: null,
      playing: false,
      dialog: '',
      active: null,
      inspection: null,
      highlight: null,
    })
    try {
      const res = await api('execute', { plan: work })
      if (session.current.id !== id) return
      patch({
        paused: false,
        busy: false,
        phase: 'review',
        original: s.report,
        which: work,
        report: res.report,
        frame: null,
      })
      if (!inline) atlas.current.home()
    } catch (e) {
      if (session.current.id === id) fail(e)
    }
  }
  async function follow() {
    const id = session.current.id
    patch({ busy: true })
    try {
      const res = await api('follow')
      if (session.current.id !== id) return
      session.current.round = res.round
      session.current.cache.clear()
      patch({ ...normal, phase: 'solve', report: res.report, round: res.round, original: null })
      predict()
    } catch (e) {
      if (session.current.id === id) fail(e)
    }
  }
  useEffect(() => {
    if (!checking || s.paused || s.busy || !s.report?.pending) return
    const id = session.current.id,
      step = s.report.steps,
      inspection = phase === 'review' ? 'review' : 'step'
    const sweeps = s.report.pending.site < 0
    const delay = sweeps ? 1770 : step > 18 ? 390 : 1050
    let current = true
    const scheduled = setTimeout(async () => {
      try {
        const response = await api(inspection, { step })
        if (!current || id !== session.current.id) return
        const report = inspection === 'review' ? response.report : response
        if (report.pending) {
          patch({ report })
          return
        }
        if (inspection === 'step') {
          if (report.available === 0) {
            patch({ report, phase: 'unobserved', busy: false, compact: false })
            return
          }
          patch({ report })
          await predict()
        } else {
          patch({
            report,
            phase: 'verified',
            verified: response.verification,
            minute: 30,
            playing: false,
            frame: null,
            compact: false,
            active: null,
            inspection: null,
            highlight: null,
          })
          setTimeout(() => {
            if (
              id === session.current.id &&
              !inline &&
              live.current.marked.length &&
              live.current.phase === 'verified'
            )
              locateResults(live.current, atlas.current)
          }, 125)
        }
      } catch (e) {
        if (current && id === session.current.id) fail(e)
      }
    }, s.speed ? delay / s.speed : 0)
    return () => {
      current = false
      clearTimeout(scheduled)
    }
  }, [phase, s.paused, s.speed, s.report, s.busy])
  function locateResults(state, m) {
    const pts = state.marked.map((e) => e.point).filter(Boolean)
    if (pts.length) m.fit(pts, true, 17.65)
  }
  useEffect(() => {
    if (!show || !session.current.token) return
    const job = session.current,
      mark = job.round + '-' + validKey + '-' + s.minute,
      target = s.minute
    if (job.cache.has(mark)) {
      patch({ frame: job.cache.get(mark) })
      return
    }
    const ac = new AbortController(),
      id = job.id
    api('frame', { plan: validKey, t: target }, true, ac.signal)
      .then((bytes) => {
        if (id !== job.id || ac.signal.aborted) return
        if (
          packet &&
          job.round === 1 &&
          validKey !== 'verified' &&
          hash(new Uint8Array(bytes)) !== packet.frames[validKey]?.[target]
        )
          throw Error('FORECAST')
        const next = parseFrame(bytes, target, validKey)
        if (job.cache.size >= 32) job.cache.delete(job.cache.keys().next().value)
        job.cache.set(mark, next)
        patch({ frame: next })
      })
      .catch((err) => {
        if (!ac.signal.aborted && id === job.id) fail(err)
      })
    return () => ac.abort()
  }, [s.minute, validKey, show, s.round])
  useEffect(() => {
    if (!show || !s.playing || s.dialog || frame?.t !== s.minute) return
    if (s.minute >= 30) {
      patch({ playing: false })
      return
    }
    const id = setTimeout(() => patch((r) => ({ minute: Math.min(30, r.minute + 1) })), 186)
    return () => clearTimeout(id)
  }, [show, s.playing, frame, s.minute, s.dialog])
  function preview(id) {
    if (s.busy) return
    const k = id || s.outlook?.recommended
    if (!k) return
    const phase = k === 'wait' ? 'forecast' : 'preview'
    patch({
      which: k,
      phase,
      frame: null,
      minute: 30,
      playing: false,
      dialog: '',
      inspection: null,
      highlight: null,
      active: null,
    })
  }
  function selectProfile(q) {
    if (q)
      setWeather(
        { kind: q.name, issued: q.issued },
        { rain: 'site', cloud: null, inspection: null, dialog: '', active: null },
      )
    else
      setWeather(
        { kind: 'manual', issued: null },
        { rain: 'site', cloud: null, inspection: null, dialog: '' },
      )
  }
  async function refresh() {
    patch({ updating: true })
    try {
      const q = await post('refresh', {})
      if (q.unavailable) throw new Error('unavailable')
      const list = await get('/api/snapshots')
      patch({ snapshots: list })
      if (live.current.phase === 'edit' && live.current.mode === 'drain') selectProfile(q)
    } catch {
      notify('天文台暫未連線，已保留本機資料。', 'HKO unavailable. Local data retained.', true)
    } finally {
      patch({ updating: false })
    }
  }
  async function analyse(what) {
    const id = session.current.id,
      round = session.current.round
    if (v[what]) return
    patch({ [what]: 'busy' })
    try {
      const response = await api(what === 'audit' ? 'wave' : 'limits')
      if (id === session.current.id && round === session.current.round)
        patch({ [what]: response.range || response.check || { unavailable: true } })
    } catch {
      if (id === session.current.id && round === session.current.round)
        patch({ [what]: { unavailable: true } })
    }
  }
  useEffect(() => {
    if (s.audit?.status !== 'running') return
    const id = session.current.id,
      round = session.current.round
    const timer = setTimeout(async () => {
      try {
        const result = await api('wave')
        if (id === session.current.id && round === session.current.round) {
          patch({ audit: result.check })
          if (result.check.status === 'done' && live.current.dialog !== 'metrics')
            notify(
              '全港 SWMM 核對完成，點預測數值查看。',
              'SWMM check ready. Select the forecast totals to read it.',
            )
        }
      } catch {
        if (id === session.current.id && round === session.current.round)
          patch({ audit: { unavailable: true } })
      }
    }, 1050)
    return () => clearTimeout(timer)
  }, [s.audit, s.round])
  function setTime(t) {
    patch({ minute: t, playing: false })
  }
  function zoomTo(p, z) {
    atlas.current.focus(p, z)
  }
  function home() {
    atlas.current.home()
  }
  function toggle(k) {
    if (k === 'night' || k === 'en') ui.flip(k)
    patch({ [k]: !s[k] })
  }
  function closeInfo() {
    patch({ inspection: null, highlight: null, active: null })
  }
  function open(dialog) {
    patch({ dialog, pointGroup: null, toast: null })
  }
  useEffect(() => {
    if (inline) return
    function onKey(e) {
      if (
        live.current.dialog ||
        e.target.matches('input,textarea,button,select,[contenteditable]') ||
        e.altKey ||
        e.ctrlKey ||
        e.metaKey
      )
        return
      if (e.key === '/') {
        e.preventDefault()
        open('search')
      }
      if (e.key === 'Escape') {
        closeInfo()
        patch({ rain: 'site', cloud: null })
      }
      if (e.key === 'Home') {
        e.preventDefault()
        home()
      }
      if (e.key === ' ') {
        if (live.current.checking) {
          e.preventDefault()
          patch((t) => ({ paused: !t.paused }))
        } else if (live.current.show) {
          e.preventDefault()
          patch((t) => ({ playing: !t.playing, minute: t.minute === 30 ? 0 : t.minute }))
        }
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])
  const methods = {
    patch,
    config,
    setWeather,
    add,
    changeSite,
    activeSite,
    remove,
    changeCloud,
    deleteCloud,
    inspect,
    home,
    openView,
    zoomTo,
    locateAll,
    zoom: (amount) => atlas.current.zoom(amount),
    toggle,
    open,
    closeInfo,
    reset,
    notify,
    center: () => atlas.current.center(),
    refSheet,
    selectProfile,
    refresh,
    analyse,
    start,
    predict: phase === 'starting' ? adopt : predict,
    execute: () => execute(),
    applyNow: () => execute(true),
    follow,
    preview,
    setTime,
    depth: (point) => atDepth(point, frame, net.q),
    setupExample: () => {
      config(
        { sites: example(net) },
        { active: null, cloud: null, rain: 'site', dialog: '', inspection: null, pipes: true },
      )
      home()
    },
  }
  if (inline) return <FloodBoard s={{ ...v, en, night: ui.night }} a={methods} inline={inline} />
  return (
    <main className="shell district" data-state={state} data-view={room ? 'outlook' : 'question'}>
      <div id="map" aria-label={L('全港互動地圖', 'Interactive map of Hong Kong')} />
      <canvas id="flow" aria-hidden="true" />
      <div id="pin-groups" role="group" aria-label={L('密集標記', 'Grouped pins')} />
      {show && s.ready && (
        <FaultLens
          city
          mesh={net}
          main={atlas}
          records={marked}
          selected={s.active}
          anchor={s.inspection}
          center={(r) => atlas.current.focus(r.point, 18.6)}
          frame={frame}
          phase={phase}
          night={s.night}
          en={en}
        />
      )}
      <Dashboard s={v} a={methods} />
    </main>
  )
}
class ErrorView extends React.Component {
  constructor(props) {
    super(props)
    this.state = { failed: false }
  }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  render() {
    if (this.state.failed) return <Failure />
    return this.props.children
  }
}
function Failure() {
  return (
    <div className="loading">
      <h1>TIDE</h1>
      <p>地圖未能載入 · Map unavailable</p>
      <button className="action" onClick={() => location.reload()}>
        重新載入 · Reload
      </button>
    </div>
  )
}
export function CityWorkspace({ atlas, bad, ...props }) {
  const [data, loaded] = useState(null)
  const [error, failed] = useState(false)
  useLayoutEffect(() => {
    const title = document.title
    const district = document.querySelectorAll('link[data-city]')
    const challenge = document.querySelector('#blind-skin')
    challenge.media = 'not all'
    for (const css of district) css.media = 'all'
    return () => {
      for (const css of district) css.media = 'not all'
      challenge.media = 'all'
      document.title = title
    }
  }, [])
  useEffect(() => {
    if (!atlas) return
    let active = true
    loadExtras(atlas)
      .then((d) => {
        if (active) loaded(d)
      })
      .catch((e) => {
        console.error(e)
        if (active) failed(true)
      })
    return () => {
      active = false
    }
  }, [atlas])
  if (error || bad) return <Failure />
  return data ? (
    <ErrorView>
      <App data={data} {...props} />
    </ErrorView>
  ) : (
    <div className="loading">
      <img src="/mark.svg" width="42" height="42" alt="" />
      {props.ui.en ? 'Loading Hong Kong…' : '正在載入香港地圖…'}
    </div>
  )
}

// Bridge to the existing, signed hydraulic session. This renders no second
// map or shell, loads no private draft and never toggles the challenge skin.
export function InlineFlood({ atlas, inline, ...props }) {
  const data = useMemo(
    () => ({ drain: atlas.mesh, snapshots: [], projection: atlas.q, places: atlas.places }),
    [atlas],
  )
  return <App data={data} inline={inline} {...props} />
}
