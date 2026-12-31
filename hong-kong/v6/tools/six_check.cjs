// Independent instrument implementations must emit identical quantised scalars.
const fs = require('node:fs'),
  { parseDevice, digest, measure } = require('../.work/meter.cjs')
const { calibration, fieldRead } = require('../.work/modelInstrument.cjs')
const get = (name) => {
  const data = fs.readFileSync('.work/' + name)
  return data.buffer.slice(data.byteOffset, data.byteOffset + data.length)
}
const out = []
for (const { mode, q, tests } of JSON.parse(fs.readFileSync('.work/six-tests.json', 'utf8'))) {
  const rig = parseDevice(get(mode + '-sensors'))
  rig.pulse = calibration(mode, rig.n, get(mode + '-calib'))
  for (const t of tests) {
    const packet = fieldRead(mode, rig, q, t.world, t.salt, 1, { site: -7, ask: t.ids }, t.pct, t.noise)
    const local = [...t.world.sites.map(q => q[0]), ...t.ids.slice(0, 4)]
    const visits = local.map((site,j) => measure(mode,rig,q,t.world,t.salt,11+j,{ site, ask: [4] },t.pct,t.noise))
    out.push({
      direct: visits.length, directHash: digest(visits),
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
        fieldRead(mode, rig, q, t.world, t.salt, 1, { site: -7, ask: [t.offline] }, t.pct, t.noise)
      } catch (e) {
        ok = e.message === 'OFFLINE'
      }
      if (!ok) throw Error('Offline instrument supplied data')
    }
  }
}
console.log(JSON.stringify(out))
