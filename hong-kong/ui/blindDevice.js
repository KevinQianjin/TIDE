// Private device only. No network or storage calls in the measuring device.
import nacl from 'tweetnacl'
import { sha256 } from '@noble/hashes/sha256'
import { shake256 } from '@noble/hashes/sha3'
import { bytesToHex, hexToBytes } from '@noble/hashes/utils'
import { east, degrees } from './citygeo'
const enc = new TextEncoder()
const bytes = (x) => enc.encode(x)
export const hash = (x) => bytesToHex(sha256(typeof x === 'string' ? bytes(x) : x))
export const randomHex = () => bytesToHex(crypto.getRandomValues(new Uint8Array(32)))
export const createKey = () => {
  const kp = nacl.sign.keyPair.fromSeed(crypto.getRandomValues(new Uint8Array(32)))
  return { secret: bytesToHex(kp.secretKey), public: bytesToHex(kp.publicKey) }
}
const sorted = (_, v) =>
  v && typeof v === 'object' && !Array.isArray(v)
    ? Object.fromEntries(
        Object.keys(v)
          .sort()
          .map((k) => [k, v[k]]),
      )
    : v
// Signed judge structures contain only ASCII keys, integers and hex strings.
export function canonical(v) {
  if (Array.isArray(v) && v.length > 32 && typeof v[0] === 'number') return JSON.stringify(v)
  return JSON.stringify(v, sorted)
}
export const digest = (v) => hash(canonical(v))
const message = (room, verb, head, d) => bytes(['TIDE4', room, verb, head, d].join('|'))
export function sign(room, verb, head, data, key) {
  return bytesToHex(nacl.sign.detached(message(room, verb, head, digest(data)), hexToBytes(key.secret)))
}
export function verifyEvent(event, room, server) {
  const { header, head, sig } = event
  return (
    header.room === room &&
    head === digest(header) &&
    nacl.sign.detached.verify(
      message(room, 'event', header.prev, head),
      hexToBytes(sig),
      hexToBytes(server),
    )
  )
}
export function checkStatus(res, room, server) {
  if (
    !res ||
    res.common.room !== room ||
    res.common.server !== server ||
    res.head !== res.tip.head ||
    res.state !== res.tip.header.state ||
    !verifyEvent(res.tip, room, server)
  )
    throw new Error('SIGNATURE')
  if (res.state === 'running' && digest(res.request) !== res.tip.header.request)
    throw new Error('REQUEST')
  if (res.prediction) {
    if (
      !verifyEvent(res.lock, room, server) ||
      res.lock.header.verb !== 'lock' ||
      res.lock.header.body !== hash(res.prediction)
    )
      throw new Error('PREDICTION')
  }
  return res
}
export function parseDevice(buffer) {
  const [n, k] = new Uint32Array(buffer, 0, 2)
  if (k !== Math.ceil(n / 2) || buffer.byteLength !== 8 + 8 * k + 24 * n) throw new Error('HARDWARE')
  return {
    n,
    k,
    pairs: new Int32Array(buffer, 8, k * 2),
    scale: new Float64Array(buffer, 8 + 8 * k, n),
    mid: new Float64Array(buffer, 8 + 8 * k + 8 * n, 2 * n),
  }
}
export function noise(salt, index, count, factor) {
  const data = shake256(bytes('TIDE4/observation/' + salt + '/' + index), {
    dkLen: 8 * Math.ceil(count / 2),
  })
  const x = new Uint32Array(data.buffer, data.byteOffset, data.byteLength / 4)
  const out = new Float64Array(x.length)
  for (let i = 0; i < x.length; i += 2) {
    const mag = Math.sqrt(-2 * Math.log((x[i] + 0.5) / 4294967296))
    const a = 2 * Math.PI * ((x[i + 1] + 0.5) / 4294967296)
    out[i] = mag * Math.cos(a) * factor
    out[i + 1] = mag * Math.sin(a) * factor
  }
  return out
}
const position = (x, y, q) => east([x * 1e-7, y * 1e-7], q)
const ticks = [3, 6, 10]
const duty = [
  [3, 4.41, 7.81],
  [1.08, 4.02, 6.74],
]
const height = (x) => 62.5 * (Math.sqrt(1 + 32 * x) - 1)
const clip = (x) => Math.min(220, Math.max(0, x))
const quant = (x) => Math.round(10 * x)
// Independent of all world parameters. Only received station IDs and gauge
// values travel to the public display. The private salt stays on this device.
export function onlineStations(k, salt, available) {
  const n = Math.floor((k * available + 50) / 100)
  const buf = shake256(bytes('TIDE4/stations/' + salt), { dkLen: k * 4 })
  const view = new DataView(buf.buffer, buf.byteOffset, buf.byteLength)
  const code = Uint32Array.from({ length: k }, (_, i) => view.getUint32(4 * i, true))
  return Array.from({ length: k }, (_, i) => i)
    .sort((a, b) => code[a] - code[b] || a - b)
    .slice(0, n)
    .sort((a, b) => a - b)
}
// Same four-neighbour interpolation as the independent offline scorer.
// Compute the station field once per sealed source, then read only authorised channels.
export function rainfall(record, q, rig, salt, mid) {
  const samples = record.samples,
    n = samples.length
  const xyz = new Float64Array(n * 3)
  for (let i = 0; i < n; i++) {
    const [x, y, v] = samples[i]
    xyz[3 * i] = x / 1e7
    xyz[3 * i + 1] = y / 1e7
    xyz[3 * i + 2] = v / 1000
  }
  const dist = new Float64Array(4),
    val = new Float64Array(4)
  const m = Math.min(4, n)
  function at(x, y) {
    const [lon, lat] = degrees([x, y], q)
    dist.fill(Infinity)
    for (let i = 0; i < xyz.length; i += 3) {
      const dx = (lon - xyz[i]) * 102915,
        dy = (lat - xyz[i + 1]) * 110735
      const d = dx * dx + dy * dy
      if (d >= dist[m - 1]) continue
      let j = m - 1
      while (j > 0 && d < dist[j - 1]) {
        dist[j] = dist[j - 1]
        val[j] = val[j - 1]
        j--
      }
      dist[j] = d
      val[j] = xyz[i + 2]
    }
    let sum = 0,
      w = 0
    for (let j = 0; j < m; j++) {
      const k = 1 / Math.max(1, dist[j])
      sum += k * val[j]
      w += k
    }
    return clip(((record.observed ? 1 : 2) * sum) / w)
  }
  if (rig.fieldSalt !== salt) {
    rig.fieldSalt = salt
    rig.field = new Float64Array(rig.n).fill(NaN)
  }
  return (x, y, id) => {
    if (id == null) return at(x, y)
    const saved = rig.field[id]
    if (Number.isFinite(saved)) return saved
    const a = 2 * id
    return (rig.field[id] = at(mid[a], mid[a + 1]))
  }
}
export function measure(mode, rig, q, world, salt, index, request, available = 100, noisePct = 100) {
  const { n, k, pairs, scale, mid } = rig
  const { ask, site } = request
  if (
    !Number.isInteger(site) ||
    site >= n ||
    !Array.isArray(ask) ||
    (![-1, -2, -3, -5].includes(site) && site < 0)
  )
    throw new Error('REQUEST')
  if (!Number.isInteger(available) || available < 0 || available > 100) throw Error('HARDWARE')
  if (![100, 150, 200].includes(noisePct)) throw Error('HARDWARE')
  if (!available) return []
  const drain = mode === 'drain'
  const cells = world.cells.map(([a, b, r, z]) => [...position(a, b, q), r * r, z])
  const hko = world.bulletin && rainfall(world.bulletin, q, rig, salt, mid)
  function rain(x, y, id) {
    if (hko) return hko(x, y, id)
    let rate = world.weather
    for (const [a, b, r2, z] of cells) {
      const w = Math.max(0, 1 - ((x - a) ** 2 + (y - b) ** 2) / r2) ** 2
      rate = (1 - w) * rate + w * z
    }
    return rate
  }
  if (site >= 0) {
    const a = noise(salt, index, 12, noisePct / 100)
    const target = world.sites.find((row) => row[0] === site)
    const px = mid[2 * site],
      py = mid[2 * site + 1]
    const [x, y] = target ? position(target[2], target[3], q) : [px, py]
    const level = target ? target[1] : 0
    if (ask.length && (ask.length !== 1 || ask[0] !== 4)) throw Error('CLOCK')
    const schedule = ask.length ? [8, 9, 10] : ticks
    const result = schedule.map((t, j) => quant(height(0.0025 * scale[site] * level * t) + 3.2 * a[j]))
    const w = level / (level + 0.015),
      dx = w * (x - px) + (1 - w) * 8 * a[3],
      dy = w * (y - py) + (1 - w) * 8 * a[4]
    ;[
      [-4000, 0],
      [4000, 0],
      [0, -4000],
      [0, 4000],
    ].forEach(([x, y], j) =>
      result.push(quant(Math.sqrt((x - dx) ** 2 + (y - dy) ** 2) / 1.48 + 1.6 * a[5 + j])),
    )
    if (drain) for (let j = 0; j < 3; j++) result.push(quant(clip(rain(x, y) + 2.5 * a[9 + j])))
    return result
  }
  const first = site === -1 || site === -5
  const online =
    available === 100
      ? null
      : rig.lastSalt === salt && rig.lastRatio === available
        ? rig.active
        : onlineStations(k, salt, available)
  if (online && rig.active !== online) {
    rig.lastSalt = salt
    rig.lastRatio = available
    rig.active = online
    rig.located = new Set(online)
  }
  const size = first ? (online?.length ?? k) : ask.length
  if (!size || size > k) throw new Error('REQUEST')
  const local = first ? 3 * (drain ? (online ? size * 2 : n) : 1) : 0
  const out = new Array(local + 3 * size)
  const r = noise(salt, index, out.length, noisePct / 100)
  const rates = new Float64Array(n)
  for (const [i, t] of world.sites) rates[i] = t
  for (let i = 0; i < size; i++) {
    const id = first ? (online ? online[i] : i) : site === -2 ? ask[i] : ask[i][0]
    if (!Number.isInteger(id) || id < 0 || id >= k || (online && !rig.located.has(id)))
      throw new Error('REQUEST')
    const u = pairs[2 * id],
      v = pairs[2 * id + 1]
    const p = 0.0025 * scale[u] * rates[u],
      s = v < 0 ? 0 : 0.0025 * scale[v] * rates[v]
    const flip = site === -2 ? 1 : 0
    for (let j = 0; j < 3; j++) {
      const volume =
        site === -3
          ? (p * (ask[i][1] === 0 ? 0.04 : 0.98) + s * (ask[i][1] === 1 ? 0.04 : 0.98)) * ticks[j]
          : p * duty[flip][j] + s * duty[1 - flip][j]
      out[local + 3 * i + j] = quant(height(volume) + 2.85 * r[3 * i + j])
    }
  }
  for (let j = 0; j < local; j++) {
    const g = j % (online ? 2 * size : n)
    const a = 2 * (online && drain ? pairs[2 * online[g >> 1] + (g % 2)] : g),
      e = r[3 * size + j]
    out[j] = quant(drain ? clip(rain(mid[a], mid[a + 1], a / 2) + 2.5 * e) : world.weather + 1.8 * e)
  }
  if (first && online) return [-10001, ...online, ...out]
  return out
}
