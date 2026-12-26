import { onNetwork } from './citygeo'
// The room fragment is consumed privately. Only a random invite and public
// key are used to join. No private fields travel in status or sensor requests.
import { checkStatus, createKey, sign, hash, digest, randomHex, verifyEvent } from './blindDevice'
import { api, read, post } from './blindShared'

const CURRENT = 'tide-judge-active-v1'
const vault = (r) => 'tide-judge-local-v1-' + r
const demand = (ok, msg = 'SIGNATURE') => {
  if (!ok) throw Error(msg)
}
const id = /^#([a-f0-9]{32})\.([a-f0-9]{48})\.([a-f0-9]{64})$/
const args = location.hash
if (location.pathname === '/judge' && args) history.replaceState(null, '', '/judge')
export function invite(info) {
  if (info.solver) return ''
  if (args) return location.origin + '/judge' + args
  const room = sessionStorage.getItem(CURRENT)
  if (!room) return ''
  const saved = JSON.parse(localStorage.getItem(vault(room)) || 'null')
  return saved?.link || ''
}
export function store(v) {
  const key = vault(v.room)
  const data = JSON.stringify(v)
  try {
    localStorage.setItem(key, data)
    if (localStorage.getItem(key) !== data) throw Error('STORAGE')
    sessionStorage.setItem(CURRENT, v.room)
  } catch {
    throw Error('STORAGE')
  }
}
export function forget(v) {
  if (v) localStorage.removeItem(vault(v.room))
  sessionStorage.removeItem(CURRENT)
}
export function check(v, s) {
  checkStatus(s, v.room, v.server)
  if (s.state !== 'revealed') demand(s.common.version === 2)
  demand(s.common.mode === 'supply' || s.common.mode === 'drain')
  demand(s.common.hardware === 'adaptive' || s.common.hardware === 'sparse')
  demand(s.tip.header.n >= v.number)
  if (v.common) demand(digest(v.common) === digest(s.common))
  if (s.state === 'waiting')
    demand(!v.common && s.tip.header.body === digest(s.common) && s.tip.header.n === 0)
  if (s.judge) demand(v.key.public === s.judge, 'OTHER')
  if (s.state === 'paired')
    demand(s.tip.header.body === digest({ public: v.key.public, inviteHash: hash(v.invite) }))
  if (s.seal) demand(v.first && digest(v.first) === s.seal)
  if (s.second) demand(v.second && digest(v.second) === s.second)
  if (s.prediction) {
    const p = JSON.parse(s.prediction)
    demand(
      p.judge === v.key.public &&
        p.room === v.room &&
        p.mode === v.common.mode &&
        p.first === s.seal &&
        p.second === s.second &&
        p.isolation?.profileRemoved &&
        p.isolation.code === s.common.observer &&
        p.chain === s.lock.header.prev,
    )
    if (v.receipt) demand(v.receipt.hash === hash(s.prediction))
  }
  if (s.state === 'received' || (s.state === 'revealed' && s.common.version === 2)) {
    const ack = s.ack || s.tip
    demand(
      v.receipt &&
        verifyEvent(ack, v.room, v.server) &&
        ack.header.verb === 'ack' &&
        ack.header.prev === v.receipt.event.head &&
        ack.header.body === digest({ prediction: v.receipt.hash }),
    )
    if (s.forecast) {
      const f = s.forecast
      demand(
        verifyEvent(f, v.room, v.server) &&
          f.header.verb === 'forecast' &&
          f.header.prev === ack.head &&
          f.header.body === digest(f.body) &&
          f.body.prediction === v.receipt.hash,
      )
      demand(s.state !== 'received' || s.tip.head === f.head)
      if (v.receipt.forecast) demand(f.head === v.receipt.forecast.head)
      else {
        demand(s.state === 'received')
        v.receipt.forecast = f
        store(v)
      }
    } else demand(ack.head === s.tip.head && !v.receipt.forecast)
  }
  if (s.state === 'running' || s.state === 'checkpoint') {
    demand(Number.isInteger(s.count) && s.count >= 0 && s.count < 204 && s.count <= v.inputs.length)
    if (s.count > 0 && s.tip.header.verb === 'measure')
      demand(s.tip.header.body === v.inputs[s.count - 1])
  }
  if (s.common.hardware === 'adaptive' && s.request && s.count === 0) demand(s.request.site === -1)
  if (s.state !== 'waiting' && s.tip.header.n > v.number) {
    v.number = s.tip.header.n
    v.common = s.common
    if (s.tip.header.verb === 'seal') v.anchor = s.tip
    if (s.tip.header.verb === 'epoch') v.anchor2 = s.tip
    store(v)
  }
  return s
}
export async function send(v, s, action, data) {
  check(v, s)
  const body = {
    room: v.room,
    action,
    head: s.head,
    signature: sign(v.room, action, s.head, data, v.key),
    data,
    invite: action === 'join' ? v.invite : null,
  }
  const reply = await post('judge', body)
  return check(v, reply)
}
export async function connect(info, link) {
  let u
  try {
    u = new URL(link.trim())
  } catch {
    throw Error('LINK')
  }
  const parts = u.hash.match(id)
  demand(
    u.protocol === 'http:' &&
      u.pathname === '/judge' &&
      !u.search &&
      parts &&
      (info.solver || u.origin === location.origin),
    'LINK',
  )
  const [, room, invite, server] = parts
  let v = JSON.parse(localStorage.getItem(vault(room)) || 'null')
  if (!v) {
    v = { link: u.href, room, server, invite, number: -1, key: createKey(), inputs: [], requests: [] }
    store(v)
  }
  demand(v.room === room && v.server === server && v.invite === invite)
  let s = check(v, info.solver ? await api('/pair', { url: u.href }) : await read(room))
  if (s.common.hardware === 'sparse' && !info.solver) throw Error('SOLVER')
  if (s.state === 'waiting')
    s = await send(v, s, 'join', { public: v.key.public, inviteHash: hash(invite) })
  demand(s.judge === v.key.public, 'OTHER')
  return { s, v }
}
export function draft(mode) {
  const world = () => ({ sites: [], cells: [], weather: mode === 'drain' ? 90 : 100 })
  return { exp: 'normal', available: 100, noisePct: 100, a: world(), b: world(), side: 'a' }
}
export function siteHash(world) {
  return digest([...world.sites].sort((a, b) => a[0] - b[0]))
}
export function worldHash(world) {
  return digest({ ...world, sites: siteHash(world) })
}
export async function commit(v, s, d, mesh) {
  if (s.state === 'paired') {
    const b = d.exp === 'swap' ? d.b : null
    demand(onNetwork(mesh, d.a) && (!b || onNetwork(mesh, b)), 'ROUTE')
    if (b) demand(siteHash(d.a) !== siteHash(b), 'SAME')
    const first = { v: 1, mode: v.common.mode, room: v.room, salt: randomHex(), exp: d.exp, a: d.a, b }
    if (s.common.hardware === 'adaptive' && d.exp === 'normal') {
      first.available = d.available ?? 100
      if (first.available && s.common.noiseChoices) {
        const pct = d.noisePct ?? 100
        demand([100, 150, 200].includes(pct) && s.common.noiseChoices.includes(pct), 'HARDWARE')
        first.noisePct = pct
      }
    }
    v.first = first
    v.draft = d
    store(v)
    return send(v, s, 'seal', { seal: digest(first), monitor: ['stable', 'change'].includes(d.exp) })
  }
  demand(s.state === 'checkpoint')
  const world = v.first.exp === 'stable' ? v.first.a : d.after || v.first.a
  demand(onNetwork(mesh, world), 'ROUTE')
  if (v.first.exp === 'change') demand(worldHash(world) !== worldHash(v.first.a), 'SAME')
  v.second = { room: v.room, salt: randomHex(), parent: s.seal, after: s.head, world }
  store(v)
  return send(v, s, 'epoch', { seal: digest(v.second) })
}
export async function acknowledge(v, s) {
  check(v, s)
  demand(s.state === 'locked' && s.lock.head === s.head)
  v.receipt = {
    hash: hash(s.prediction),
    prediction: s.prediction,
    event: s.lock,
    server: v.server,
    judge: v.key.public,
    first: v.anchor,
    second: v.anchor2,
  }
  store(v)
  const persisted = JSON.parse(localStorage.getItem(vault(v.room)))
  demand(persisted.receipt.hash === hash(s.prediction), 'STORAGE')
  return send(v, s, 'ack', { prediction: v.receipt.hash })
}
export async function openSeal(v, s) {
  demand(s.state === 'received' && v.receipt?.hash === hash(s.prediction))
  if (s.common.version === 2)
    demand(s.forecast && s.forecast.head === v.receipt.forecast?.head && s.head === s.forecast.head)
  return send(v, s, 'reveal', { first: v.first, second: v.second || null })
}

export function device(data) {
  const worker = new Worker('/blindRemote.js', { type: 'module', name: 'TIDE private instrument' })
  worker.postMessage({ type: 'init', rig: data.rig, q: data.q, mode: data.mode })
  let next = 0
  const request = (args) =>
    new Promise((resolve, reject) => {
      const id = ++next
      const stop = setTimeout(() => reject(Error('METER')), 28000)
      worker.onerror = () => {
        clearTimeout(stop)
        reject(Error('METER'))
      }
      worker.onmessage = (e) => {
        if (e.data.id !== id) return
        clearTimeout(stop)
        if (e.data.error) reject(Error('METER'))
        else resolve(e.data.packet)
      }
      worker.postMessage({ ...args, id })
    })
  return { request, close: () => worker.terminate() }
}
export async function sample(v, s, rig, hold) {
  const { request, count: index } = check(v, s)
  demand(s.state === 'running' && request && !s.paused)
  const sparse = s.common.hardware === 'sparse'
  const world = v.second?.world || v.first.b || v.first.a
  let packet = []
  if (!hold() && v.first.exp !== 'off') {
    if (sparse) {
      v.requests[index] = request
      store(v)
      packet = await api('/instrument', {
        head: s.head,
        first: v.first,
        requests: v.requests.slice(0, index + 1),
      })
    } else {
      packet = await rig.request({
        world,
        available: v.first.available ?? 100,
        noisePct: v.first.noisePct ?? 100,
        salt: v.second?.salt || v.first.salt,
        index,
        request,
      })
    }
  }
  if (hold()) packet = []
  demand(Array.isArray(packet) && packet.every(Number.isSafeInteger))
  // The display can pause while a local solver is working.
  const latest = check(v, await read(v.room))
  if (latest.paused || latest.head !== s.head) return latest
  v.inputs[index] = digest(packet)
  store(v)
  return send(v, s, 'measure', packet)
}
