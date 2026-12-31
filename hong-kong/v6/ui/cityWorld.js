// Only sent to the private receipt vault. Replays consume this snapshot offline.
import { locate } from './citygeo'
const e7 = (n) => Math.round(n * 1e7)
export function freezeWeather(profile) {
  const { name, issued, end, observed, samples } = profile
  return {
    name,
    issued,
    end,
    observed: !!observed,
    samples: samples.map(([x, y, n]) => [e7(x), e7(y), Math.round(n * 1000)]),
  }
}
export function toWorld(mode, d, profile) {
  const drain = mode === 'drain'
  if (drain && d.weather.kind !== 'manual' && !profile) throw Error('WEATHER')
  const sites = d.sites.map(({ i, level, point: [x, y] }) => [i, level, e7(x), e7(y)])
  if (drain && profile) return { sites, weather: 0, cells: [], bulletin: freezeWeather(profile) }
  const cells = drain
    ? d.weather.cells.map(({ point: [x, y], radius, intensity }) => [e7(x), e7(y), radius, intensity])
    : []
  return { sites, weather: drain ? d.weather.intensity : d.load, cells }
}
export function fromWorld(mesh, record, snapshots) {
  const drain = mesh.mode === 'drain'
  const start = record || { weather: drain ? 90 : 100, sites: [], cells: [] }
  const point = (x, y) => [x / 1e7, y / 1e7]
  const sites = start.sites.map(([i, level, x, y]) => ({ ...locate(point(x, y), mesh, [], i), level }))
  const cells = start.cells.map(([x, y, radius, intensity]) => ({
    point: point(x, y),
    radius,
    intensity,
  }))
  const weather = { kind: 'manual', intensity: drain ? start.weather : 90, cells }
  const b = start.bulletin
  if (b && drain) {
    weather.kind = b.name
    weather.issued = b.issued
    weather.intensity = 90
    // Preserve the precise sealed grid even if HKO updates while the user reloads.
    const match = snapshots.find((v) => v.name === b.name && v.issued === b.issued)
    const samples = b.samples.map(([x, y, r]) => [x / 1e7, y / 1e7, r / 1000])
    const stations =
      match?.stations ||
      (b.observed
        ? samples.map(([x, y, mm], i) => ({
            point: [x, y],
            mm,
            name: ['雨量站 ' + (i + 1), 'Gauge ' + (i + 1)],
          }))
        : undefined)
    snapshots = [
      { ...b, samples, stations },
      ...snapshots.filter((v) => v.name !== b.name || v.issued !== b.issued),
    ]
  }
  return { config: { sites, weather, load: drain ? 100 : start.weather }, snapshots }
}
export async function loadExtras(data) {
  const [hydrants, reservoirs, waterworks, focus, snapshots, relief] = await Promise.all(
    [
      '/hydrants.json',
      '/reservoirs.json',
      '/waterworks.json',
      '/focus.json',
      '/api/snapshots',
      '/relief.json',
    ].map(async (path) => {
      const response = await fetch(path)
      if (!response.ok) throw Error('Offline layers')
      return response.json()
    }),
  )
  const facilities = new Map(waterworks.filter((w) => w.reservoir).map((w) => [w.reservoir, w]))
  if (data.mode === 'supply')
    for (const r of reservoirs) {
      const facility = facilities.get(r.code)
      if (facility) {
        r.name = facility.name
        r.waterworks = facility
      }
      const v = data.mesh.links[r.i]
      v.name = r.name
      v.facility = r
    }
  return {
    projection: data.q,
    [data.mode]: data.mesh,
    places: data.places,
    hydrants,
    reservoirs,
    waterworks,
    focus,
    snapshots,
    relief,
  }
}
