// Browser-side experiment. Only the private instrument receives the setup.
// This independent implementation solves the public storage equations with
// the actual restrictions. The analyst receives only quantised replies.
function solve({ ptr, idx, value, diagonal }, z) {
  const n = z.length
  for (let i = 0; i < n; i++) {
    for (let j = ptr[i]; j < ptr[i + 1]; j++) z[idx[j]] -= value[j] * z[i]
  }
  for (let i = n - 1; i >= 0; i--) {
    z[i] *= diagonal[i]
    for (let j = ptr[i]; j < ptr[i + 1]; j++) z[i] -= value[j] * z[idx[j]]
  }
  return z
}

// Pivot the small interaction system, solving all three excitations together.
function coupling(A, y, n) {
  for (let j = 0; j < n; j++) {
    let k = j
    for (let r = j + 1; r < n; r++)
      if (Math.abs(A[r][j]) > Math.abs(A[k][j])) k = r
    if (Math.abs(A[k][j]) < 1e-12) throw Error('PULSE')
    if (j !== k) {
      const temp = A[j], v = y[j]
      A[j] = A[k]
      A[k] = temp
      y[j] = y[k]
      y[k] = v
    }
    for (let r = j + 1; r < n; r++) {
      const ratio = A[r][j] / A[j][j]
      if (ratio === 0) continue
      for (let s = j + 1; s < n; s++) A[r][s] -= ratio * A[j][s]
      for (let s = 0; s < 3; s++) y[r][s] -= ratio * y[j][s]
    }
  }
  for (let j = n - 1; j >= 0; j--) {
    for (let t = 0; t < 3; t++) {
      for (let s = j + 1; s < n; s++) y[j][t] -= A[j][s] * y[s][t]
      y[j][t] /= A[j][j]
    }
  }
}

export function wetTest(params, source, rows) {
  const { a, b, drive, perm, conduct } = params
  const out = new Float64Array(rows.length * 6)
  const n = perm.length, m = source.length
  if (!m) return out
  if (m > 96 || !drive || drive.length !== n) throw Error('PULSE')
  const head = [0, 1, 2].map(() => new Float64Array(n))
  // Signed forest built only from public geometry and the requested
  // responding panel. Same pressure limit at every one of the three epochs.
  const parents = Int32Array.from({length:n}, (_,i)=>i)
  const sizes = new Int32Array(n).fill(1)
  const colour = new Int8Array(n).fill(1)
  const active = new Uint8Array(n)
  const sampled = new Uint8Array(a.length)
  function find(i) {
    let sign=1
    while (parents[i]!==i) {
      sign *= colour[i]
      i = parents[i]
    }
    return [i,sign]
  }
  function join(k,t) {
    let [i,u]=find(a[k]), [j,v]=find(b[k])
    if (i===j) return
    if (sizes[i]<sizes[j]) { const prev=i; i=j; j=prev }
    parents[j]=i
    sizes[i]+=sizes[j]
    colour[j]=u*v*t
  }
  for (const i of rows) {
    active[a[i]]=active[b[i]]=sampled[i]=1
  }
  for (let i=0;i<a.length;i++)
    if (active[a[i]] && active[b[i]] && !sampled[i]) join(i,-1)
  for (const i of rows) join(i,1)
  for (let u=0;u<n;u++) if (active[u]) {
    const [root,parity]=find(u)
    const x=drive[u]*parity*(1-2*(((root*48271+13291)%104729)&1))
    head[0][perm[u]]=x
    head[1][perm[u]]=-x
    head[2][perm[u]]=x
  }
  for (const h of head) solve(params, h)
  // Bound the reference head independently in each public catchment.
  const limiter = new Float64Array(n).fill(1)
  for (let u = 0; u < n; u++) {
    const c = params.component[u]
    limiter[c] = Math.max(limiter[c], Math.abs(head[0][perm[u]]) / 1.2)
  }
  for (const h of head)
    for (let u = 0; u < n; u++) h[perm[u]] /= limiter[params.component[u]]
  const z = new Float64Array(n)
  const matrix = source.map(() => new Float64Array(m))
  const slots = new Map()
  const amp = source.map(([i, level], j) => {
    slots.set(i, j)
    return head.map((h,t) => (level / 100) * (h[perm[a[i]]] - h[perm[b[i]]] + params.datum[3*i+t]))
  })
  for (let j = 0; j < m; j++) {
    z.fill(0)
    const i = source[j][0]
    z[perm[a[i]]] += conduct[i]
    z[perm[b[i]]] -= conduct[i]
    solve(params, z)
    for (let r = 0; r < m; r++) {
      const [s, level] = source[r]
      matrix[r][j] = Number(r === j) - (level / 100) * (z[perm[a[s]]] - z[perm[b[s]]])
    }
  }
  coupling(matrix, amp, m)
  for (let t = 0; t < 3; t++) {
    z.fill(0)
    for (let r = 0; r < m; r++) {
      const i = source[r][0], x = conduct[i] * amp[r][t]
      z[perm[a[i]]] += x
      z[perm[b[i]]] -= x
    }
    solve(params, z)
    for (let k = 0; k < rows.length; k++) {
      const i = rows[k], u = z[perm[a[i]]], v = z[perm[b[i]]]
      const x = slots.has(i) ? amp[slots.get(i)][t] : 0
      out[6 * k + 2 * t] = 0.5 * (u + v)
      out[6 * k + 2 * t + 1] = 1000 * conduct[i] * (u - v - x)
    }
  }
  return out
}
