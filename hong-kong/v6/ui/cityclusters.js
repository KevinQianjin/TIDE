// Groups are made in screen space. Hydraulic IDs, pins and observations
// stay separate. Only touching anchors form a group. A long crowded road
// is split along its major axis so one icon never represents the whole road.
export function crowdedPins(items, touch = false) {
  const groups = [],
    target = touch ? 20 : 16
  if (items.length < 5) return groups
  const available = new Set(items)
  function divide(rows) {
    if (rows.length < 5) return
    const xs = rows.map((e) => e.x),
      ys = rows.map((e) => e.y),
      dx = Math.max(...xs) - Math.min(...xs),
      dy = Math.max(...ys) - Math.min(...ys)
    if (Math.max(dx, dy) > 58) {
      const axis = dx >= dy ? 'x' : 'y'
      const sorted = [...rows].sort((a, b) => a[axis] - b[axis])
      const center = (sorted[0][axis] + sorted.at(-1)[axis]) / 2
      const cut = sorted.findIndex((p) => p[axis] > center)
      divide(sorted.slice(0, cut))
      divide(sorted.slice(cut))
      return
    }
    const mean = (x) => x.reduce((a, b) => a + b, 0) / x.length
    groups.push({
      x: mean(xs),
      y: mean(ys),
      points: rows.map((r) => r.pin),
      ids: rows.map((r) => r.entry.i),
      fixed: rows.every((r) => r.entry.fixed),
    })
  }
  for (const first of items) {
    if (!available.delete(first)) continue
    const component = [first]
    for (let i = 0; i < component.length; i++) {
      const p = component[i]
      for (const q of available) {
        if ((q.x - p.x) ** 2 + (q.y - p.y) ** 2 <= target * target) {
          component.push(q)
          available.delete(q)
        }
      }
    }
    divide(component)
  }
  return groups
}
