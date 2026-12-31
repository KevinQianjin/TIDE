// This dedicated worker has no sockets, HTTP, local storage or display code.
// The document signs the integer packet, keeping the private signing key separate.
import { measure } from './blindDevice'
import { fieldRead } from './modelInstrument'
let device
self.onmessage = ({ data }) => {
  try {
    if (data.type === 'init') {
      device = data
      return
    }
    if (!device) throw Error('NO_DEVICE')
    const { mode, rig, q } = device
    const packet = ([-6, -7].includes(data.request.site) ? fieldRead : measure)(
      mode,
      rig,
      q,
      data.world,
      data.salt,
      data.index,
      data.request,
      data.available,
      data.noisePct,
    )
    self.postMessage({ id: data.id, packet })
  } catch {
    self.postMessage({ id: data.id, error: true })
  }
}
