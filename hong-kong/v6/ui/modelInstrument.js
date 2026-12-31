// A differential hydraulic test on the judge device. The simulator can use
// the hidden condition. The public observer sees only commissioned channels.
// The worker receives all coefficients as public typed arrays before sensing.
import { shake256 } from '@noble/hashes/sha3'
import { noise, rainfall, onlineStations } from './blindDevice'
import { east } from './citygeo'
import { wetTest } from './sixField'

export function calibration(mode, n, buf) {
  const head = new Uint32Array(buf, 0, 4)
  if (head[0] !== 0x35444954 || head[1] !== Number(mode === 'drain') || head[2] !== n || head[3] > 16)
    throw Error('CALIBRATION')
  const fields = Object.create(null)
  let pos = 16
  for (let k = 0; k < head[3]; k++) {
    const name = new TextDecoder().decode(new Uint8Array(buf, pos, 16)).replace(/\0+$/, '')
    const [bytes, size] = new Uint32Array(buf, pos + 16, 2)
    if (![4, 8].includes(bytes) || fields[name]) throw Error('INSTRUMENT')
    pos += 24
    fields[name] = bytes === 4 ? new Int32Array(buf, pos, size) : new Float64Array(buf, pos, size)
    pos += Math.ceil((bytes * size) / 8) * 8
  }
  if (
    pos !== buf.byteLength ||
    fields.noise.length !== 2 * n ||
    fields.a.length !== n ||
    fields.b.length !== n
  )
    throw Error('DATA')
  return fields
}

function water(r, source, rows) {
  const { a, b, ptr, idx, perm, value, diagonal, conduct, emitter } = r
  const n = perm.length,
    z = new Float64Array(n),
    local = new Float64Array(a.length)
  for (const [i, severity] of source) {
    const x = 2.5 * emitter[i] * severity
    local[i] = x
    z[perm[a[i]]] += x
    z[perm[b[i]]] += x
  }
  for (let i = 0; i < n; i++) for (let j = ptr[i]; j < ptr[i + 1]; j++) z[idx[j]] -= value[j] * z[i]
  for (let i = n - 1; i >= 0; i--) {
    z[i] *= diagonal[i]
    for (let j = ptr[i]; j < ptr[i + 1]; j++) z[i] -= value[j] * z[idx[j]]
  }
  const raw = new Float64Array(rows.length * 6)
  for (let j = 0; j < rows.length; j++) {
    const i = rows[j],
      u = z[perm[a[i]]],
      v = z[perm[b[i]]]
    const flow = conduct[i] * (v - u) + local[i]
    for (let t = 0; t < 3; t++) {
      const gain = r.drive ? r.drive[t] : [0.86, 1, 1.14][t]
      raw[6 * j + 2 * t] = 0.5 * (u + v) * gain
      raw[6 * j + 2 * t + 1] = flow * gain
    }
  }
  return raw
}

function drains(r, source, rows) {
  const { a, b, discharge, step } = r
  const out = new Float64Array(rows.length * 6)
  if (!source.length) return out
  const head = new Float64Array(step.length),
    mass = new Float64Array(step.length)
  const g = r.conduct.slice(),
    loss = new Float64Array(a.length)
  for (const [i, severity] of source) g[i] *= 1 - severity / 100
  let tick = 0
  for (let t = 0; t < 3; t++) {
    while (tick < [6, 18, 36][t]) {
      for (let i = 0; i < a.length; i++) loss[i] = g[i] * (head[b[i]] - head[a[i]])
      for (const [i, severity] of source) loss[i] += discharge[i * 3 + t] * (severity / 100)
      mass.fill(0)
      for (let i = 0; i < a.length; i++) {
        mass[a[i]] += loss[i]
        mass[b[i]] -= loss[i]
      }
      for (let i = 0; i < head.length; i++) head[i] += step[i] * mass[i]
      tick++
    }
    for (let j = 0; j < rows.length; j++) {
      const i = rows[j]
      out[j * 6 + 2 * t] = 0.5 * (head[a[i]] + head[b[i]])
      out[j * 6 + 2 * t + 1] = 1000 * loss[i]
    }
  }
  return out
}

export function fieldRead(mode, rig, q, world, salt, index, request, available = 100, noisePct = 100) {
  const { n, k, pairs, mid } = rig
  const controlled = request.site === -7
  const calib = controlled ? rig.pulse : rig.calib
  const rows = request.ask
  if (
    !calib ||
    (!controlled && request.site !== -6) ||
    !rows.length ||
    rows.length > 16384 ||
    !Number.isInteger(available) ||
    available < 1 ||
    available > 100 ||
    ![100, 150, 200].includes(noisePct)
  )
    throw Error('FIELD')
  // Standalone check even if the worker was reloaded after the first scan.
  const online = available === 100 ? null : onlineStations(k, salt, available)
  const active = new Uint8Array(n)
  if (online)
    for (const id of online) {
      active[pairs[2 * id]] = 1
      if (pairs[2 * id + 1] >= 0) active[pairs[2 * id + 1]] = 1
    }
  let prev = -1
  for (const i of rows) {
    if (!Number.isInteger(i) || i <= prev || i >= n || (online && !active[i])) throw Error('OFFLINE')
    prev = i
  }
  const cells = world.cells.map(([x, y, r, v]) => [...east([x * 1e-7, y * 1e-7], q), r * r, v])
  const hko = world.bulletin && rainfall(world.bulletin, q, rig, salt, mid)
  const drain = mode === 'drain'
  const ids = [...world.sites].sort((a, b) => a[0] - b[0])
  const trace = (drain ? (controlled ? wetTest : drains) : water)(calib, ids, rows)
  const cnt = rows.length
  const bits = shake256(new TextEncoder().encode('TIDE5/field/' + salt), { dkLen: 2 * cnt })
  const z = noise(salt, 1000006, 15 * cnt, 1),
    factor = noisePct / 100
  const frame = new Array(12 * cnt)
  for (let j = 0; j < cnt; j++) {
    const i = rows[j],
      pos = 12 * j,
      base = 15 * j
    const lag = Number(bits[2 * j] >= 177) + Number(bits[2 * j] >= 238)
    const grade = 58 + Math.floor((bits[2 * j + 1] * 43) / 256)
    frame[pos] = i
    frame[pos + 1] = lag
    frame[pos + 2] = grade
    const x = mid[2 * i],
      y = mid[2 * i + 1]
    let met = world.weather
    if (hko) met = hko(x, y, i)
    else
      for (const [a, b, r, amount] of cells) {
        const w = Math.max(0, 1 - ((x - a) ** 2 + (y - b) ** 2) / r) ** 2
        met = (1 - w) * met + w * amount
      }
    for (let t = 0; t < 3; t++) {
      const h = Math.max(0, t - lag)
      for (let ch = 0; ch < 2; ch++) {
        const dev = (calib.noise[i * 2 + ch] * (1 + 0.08 * h) * factor * 100) / grade
        const e = 0.42 * z[base + ch] + 0.21 * z[base + 2 + ch] * h + 0.77 * z[base + 4 + 2 * h + ch]
        const v = trace[6 * j + 2 * h + ch] * (1 + 0.026 * z[base + 10 + ch]) + e * dev
        frame[pos + 3 + 2 * t + ch] = Math.max(-1999999, Math.min(1999999, Math.round(v * 1000)))
      }
      frame[pos + 9 + t] = Math.round(
        Math.min(220, Math.max(0, met + z[base + 12 + t] * (drain ? 2.5 : 1.8) * factor)) * 10,
      )
    }
  }
  return frame
}
