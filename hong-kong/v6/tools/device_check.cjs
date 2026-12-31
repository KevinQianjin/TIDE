const fs = require('node:fs')
const math = require('../.work/meter.cjs')
const context = JSON.parse(fs.readFileSync('.work/devices.json', 'utf8'))
const matched = []
for (const q of context) {
  const buf = fs.readFileSync('.work/' + q.mode + '-instrument')
  const dev = math.parseDevice(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.length))
  let count = 0,
    stress = { 150: 0, 200: 0 }
  for (const r of q.observations) {
    const raw = math.measure(
      q.mode,
      dev,
      q.proj,
      r.world,
      r.salt,
      r.index,
      r.req,
      r.available,
      r.noisePct,
    )
    if (r.noisePct) stress[r.noisePct] += raw.length
    else count += raw.length
    if (math.digest(raw) !== r.expected)
      throw Error('Different sensor packet in ' + q.mode + ' #' + r.index)
  }
  const key = math.createKey()
  const signature = math.sign(q.room, 'measure', q.head, [1, 2, 3], key)
  matched.push({ mode: q.mode, count, stress, public: key.public, signature })
}
console.log(JSON.stringify(matched))
