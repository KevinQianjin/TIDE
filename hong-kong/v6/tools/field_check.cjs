// Independent instrument implementations must emit identical quantised scalars.
const fs = require('node:fs'),
  { parseDevice, digest } = require('../.work/meter.cjs')
const { calibration, fieldRead } = require('../.work/modelInstrument.cjs')
const get = (name) => {
  const data = fs.readFileSync('.work/' + name)
  return data.buffer.slice(data.byteOffset, data.byteOffset + data.length)
}
const out = []
for (const { mode, q, tests } of JSON.parse(fs.readFileSync('.work/field-tests.json', 'utf8'))) {
  const rig = parseDevice(get(mode + '-sensors'))
  rig.calib = calibration(mode, rig.n, get(mode + '-calib'))
  for (const t of tests) {
    const packet = fieldRead(mode, rig, q, t.world, t.salt, 1, { site: -6, ask: t.ids }, t.pct, t.noise)
    out.push({
      mode,
      noise: t.noise,
      pct: t.pct,
      source: t.source,
      n: packet.length,
      hash: digest(packet),
    })
    if (t.offline != null) {
      let ok = false
      try {
        fieldRead(mode, rig, q, t.world, t.salt, 1, { site: -6, ask: [t.offline] }, t.pct, t.noise)
      } catch (e) {
        ok = e.message === 'OFFLINE'
      }
      if (!ok) throw Error('Offline instrument supplied data')
    }
  }
}
console.log(JSON.stringify(out))
