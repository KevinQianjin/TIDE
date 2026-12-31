/* Developer regression for public map layers. All HTTP(S) requests are
   intercepted, even the test page. No room, judge credentials or truth. */
const f = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const crypto = require('node:crypto')
const zlib = require('node:zlib')
const { execFileSync } = require('node:child_process')
const { chromium } = require('playwright-core')
const esbuild = require('../ui/node_modules/esbuild')
const root = path.resolve(__dirname, '..')
const home = path.join(root, '.work')
const origin = 'http://127.0.0.1:13018'
const read = (name) => f.readFileSync(path.join(root, name))
const hash = (name) => crypto.createHash('sha256').update(read(name)).digest('hex')
const publicSources = [
  'tools/scene_check.cjs',
  'ui/terrain.js',
  'ui/cityMaterials.js',
  'ui/mapProjection.js',
  'ui/citygeo.js',
  'ui/waterSurface.js',
  'ui/blindMap.jsx',
  'ui/stationMap.js',
  'ui/stationLayer.jsx',
  'ui/stations.css',
  'ui/cityatlas.js',
  'ui/depthButton.jsx',
  'ui/stylemap.js',
  'web/hk-scene.bin',
  'web/tide.js',
  'web/vendor/maplibre-gl.mjs',
  'web/atlas.bin',
  'reports/adaptive/scene.json',
]
const report = {
  sources: Object.fromEntries(publicSources.map((k) => [k, hash(k)])),
  networks: [],
  views: [],
}

async function checkPairs(mode) {
  const { prepare, locate } = await import('../ui/citygeo.js')
  const { stationGaps, stationGroups } = await import('../ui/stationMap.js')
  const q = JSON.parse(read('data/city/projection.json'))
  const mesh = prepare(JSON.parse(zlib.gunzipSync(read('data/city/' + mode + '.json.gz'))), q)
  const pairs = execFileSync(
    path.join(root, 'runtime/python/python.exe'),
    [
      '-I',
      '-B',
      '-c',
      'import sys; from city_map import arrays; sys.stdout.buffer.write(arrays(sys.argv[1]+"_survey")["pairs"].astype("<i4").tobytes())',
      mode,
    ],
    { cwd: root, windowsHide: true, maxBuffer: 2000000 },
  )
  const rig = {
    pairs: new Int32Array(Uint8Array.from(pairs).buffer),
    k: pairs.length / 8,
    n: mesh.links.length,
  }
  const data = { mesh, rig }
  const all = Array.from({ length: rig.k }, (_, i) => i)
  for (const row of [
    null,
    { site: -5, valid: true, observedStations: [3] },
    { site: 0, valid: true },
    { site: -4, valid: false },
    { site: -1, valid: true },
    { site: -1, valid: true, observedStations: all },
    { site: -1, valid: true, observedStations: [2, 1] },
    { site: -1, valid: true, observedStations: [0, rig.k] },
  ])
    assert.equal(stationGaps(data, row), null)
  assert.equal(stationGaps(data, null, 'not@base64'), null)
  const none = stationGaps(data, { site: -1, valid: false })
  assert.equal(none.list.length, rig.k)
  assert.equal(none.missing, rig.n)
  let max = 0
  for (const entry of none.list) {
    const [a, b] = entry.links
    assert.equal(none.index[a], entry.order)
    if (b != null) assert.equal(none.index[b], entry.order)
    max = Math.max(max, locate(entry.pt, mesh, [], a).offset)
  }
  assert(max < 0.02)
  for (const pct of [1, 37, 99]) {
    const present = all.filter((i) => i % 100 < pct)
    const bands = Buffer.alloc(Math.ceil(rig.k / 8))
    for (const i of present) bands[i >> 3] |= 1 << (i & 7)
    const first = stationGaps(data, { site: -1, valid: true, observedStations: present })
    const mirror = stationGaps(data, undefined, bands.toString('base64'))
    assert.equal(first.list.length, rig.k - present.length)
    assert.deepEqual(first.index, mirror.index)
    for (const i of present) assert.equal(first.index[rig.pairs[i * 2]], -1)
  }
  const row = { ...none.list[0], xy: [130, 100] }
  const cluster = stationGroups(
    { list: [row] },
    { zoom: 17, minx: 0, miny: 0, maxx: 1, maxy: 1 },
    { left: 0, top: 0, bottom: 224, right: 350 },
    [[80, 75, 172, 123]],
    null,
  )
  assert.equal(cluster.length, 1)
  assert.deepEqual(cluster[0].origin, row.xy)
  assert.equal(cluster[0].row.id, row.id)
  report.networks.push({ mode, stations: rig.k, links: rig.n, maxMetres: max })
  console.log(mode, rig.k, 'stations anchored')
}
const js = esbuild.buildSync({
  absWorkingDir: root,
  nodePaths: [path.join(home, 'judge/node_modules')],
  bundle: true,
  format: 'esm',
  external: ['/vendor/*'],
  platform: 'browser',
  target: 'es2022',
  write: false,
  define: { 'process.env.NODE_ENV': '"production"' },
  stdin: {
    resolveDir: path.join(root, 'ui'),
    contents: `
 import {Map as GL} from '/vendor/maplibre-gl.mjs'
 import {basemap} from './blindMap'
 import {sceneStyle,harborView,changeDepth,setInteractions} from './terrain'
 import {viewFrame,traceGeometry,rainBoundary} from './mapProjection'
 import {unit,east} from './citygeo'
 const make=(night,depth)=>sceneStyle(basemap(night),night,depth)
 const map=new GL({container:'app',style:make(false,true), ...harborView(innerWidth,innerHeight),maxPitch:68,maxZoom:19,renderWorldCopies:false,
   attributionControl:false,canvasContextAttributes:{antialias:true,preserveDrawingBuffer:true}})
 setInteractions(map,true)
 const errors=[]
 window.test={map,errors,make,changeDepth,ready:false}
 map.on('error',e=>{errors.push(e.error.message);console.error(e.error.message)})
 map.on('idle',()=> {window.test.ready=true})
 window.sample=(q)=>{
  const rig=viewFrame(map,innerWidth,innerHeight)
  const x=innerWidth,y=innerHeight
  let peak=0,count=0
  const shape=[]
  for(let j=2;j<10;j++)for(let i=2;i<13;i++){
   const ll=map.unproject([i*x/14,j*y/11]).toArray()
   const a=map.project(ll), b=rig.point(ll), c=rig.project(...unit(ll))
   peak=Math.max(peak,Math.hypot(a.x-b[0],a.y-b[1]),Math.hypot(a.x-c[0],a.y-c[1]))
   shape.push(...unit(ll));count++
  }
  const probe={merc:Float64Array.from(shape)}, ctx=new Path2D()
  traceGeometry(ctx,probe,rig)
  const again=viewFrame(map,innerWidth,innerHeight)
  const cached=again===rig && (!rig.paths||rig.paths.has(probe.merc))
  traceGeometry(ctx,probe,again)
  const center=map.getCenter().toArray()
  const [mx,my]=east(center,q)
  let ring=0, distance=0
  const vertex=(a,b)=>{
    const point=map.unproject([a,b]).toArray()
    const [u,v]=east(point,q)
    distance=Math.max(distance,Math.abs(Math.hypot(u-mx,v-my)-42))
    ring++
  }
  rainBoundary({beginPath(){},closePath(){},lineTo:vertex,moveTo:vertex},rig,center,42,q)
  const gl=map.getCanvas().getContext('webgl2')
  const renderer=gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info')?.UNMASKED_RENDERER_WEBGL||gl.RENDERER)
  const b=map.queryRenderedFeatures({layers:['hk-skyline','hk-curtain']})
  const heights=b.map(f=>f.properties.h)
  const up=!!map.getTerrain()
  return {renderer,count,peak,cached,ring,distance,up,pitch:map.getPitch(),bearing:map.getBearing(),zoom:map.getZoom(),walls:heights.length,
    highest:Math.max(0,...heights)/10,peakHeight:map.queryTerrainElevation([114.145,22.275])||0,theme:map.getStyle().metadata['tide:theme'],
    layers:['hk-bay','hk-harbor','hk-footprint','hk-skyline','hk-curtain','hk-terrace','hk-shade'].every(id=>map.getLayoutProperty(id,'visibility')===(up?'visible':'none')),
    textures:map.listImages().filter(id=>id.startsWith('tide-')).length,errors}
 }
 `,
  },
}).outputFiles[0].text

async function main() {
  f.mkdirSync(home, { recursive: true })
  for (const mode of ['supply', 'drain']) await checkPairs(mode)
  const c = await chromium.launchPersistentContext(f.mkdtempSync(path.join(home, 'qa-scene-')), {
    executablePath:
      process.env.TIDE_BROWSER ||
      path.resolve(root, '../.work/bs/chrome-headless-shell-win64/chrome-headless-shell.exe'),
    headless: true,
    chromiumSandbox: true,
    viewport: { width: 1280, height: 800 },
    deviceScaleFactor: 1,
    args: [
      '--disable-sync',
      '--disable-background-networking',
      '--no-first-run',
      '--disable-component-update',
      '--disable-breakpad',
      '--disable-crash-reporter',
      ...(process.env.TIDE_GPU === '1'
        ? ['--enable-gpu', '--use-angle=d3d11']
        : ['--enable-unsafe-swiftshader']),
    ],
  })
  try {
    const p = c.pages()[0] || (await c.newPage())
    const faults = [],
      requests = []
    p.on('pageerror', (e) => {
      console.error('page', e.message)
      faults.push(e.message)
    })
    p.on('console', (m) => {
      if (m.type() === 'error') {
        console.error(m.text())
        faults.push(m.text())
      }
    })
    const routes = new Map([
      ['/district.geojson', ['district.geojson', 'application/json']],
      ['/relief.webp', ['relief.webp', 'image/webp']],
      ['/blind/atlas', ['atlas.bin', 'application/octet-stream']],
      ['/blind/scene?v=2', ['hk-scene.bin', 'application/octet-stream']],
    ])
    for (const id of ['maplibre-gl', 'maplibre-gl-shared', 'maplibre-gl-worker'])
      routes.set('/vendor/' + id + '.mjs', ['vendor/' + id + '.mjs', 'text/javascript'])
    await c.route('**/*', (route) => {
      const u = new URL(route.request().url())
      if (!['http:', 'https:'].includes(u.protocol)) return route.continue()
      const key = u.pathname + u.search
      requests.push(key)
      if (u.origin !== origin) {
        faults.push('egress')
        return route.abort()
      }
      if (key === '/')
        return route.fulfill({
          contentType: 'text/html',
          body: '<!doctype html><style>body{margin:0}#app{width:100vw;height:100dvh;overflow:hidden;position:relative}canvas{position:absolute;inset:0}</style><div id=app></div><script type=module src="/test.js"></script>',
        })
      if (key === '/test.js') return route.fulfill({ contentType: 'text/javascript', body: js })
      // MapLibre appends its library version to the static worker URL.
      const res = routes.get(
        /^\/vendor\/maplibre-gl-worker\.mjs\?v=[\d.]+$/.test(key) ? u.pathname : key,
      )
      if (!res) {
        console.error('Unexpected static asset', u.pathname)
        faults.push('unexpected request ' + key)
        return route.abort()
      }
      return route.fulfill({ path: path.join(root, 'web', res[0]), contentType: res[1] })
    })
    const q = JSON.parse(read('data/city/projection.json'))
    await p.goto(origin, { waitUntil: 'domcontentloaded' })
    const central = { center: [114.1607, 22.281], pitch: 54, bearing: -35, zoom: 16.32 }
    const view = async (id, action) => {
      if (action)
        await p.evaluate((task) => {
          const { map, changeDepth, make } = window.test
          window.test.ready = false
          if (task === 'flat' || task === 'depth') changeDepth(map, task === 'depth', [46, -66])
          else if (task === 'dark') map.setStyle(make(true, !!map.getTerrain()), { diff: false })
          else map.jumpTo(task)
        }, action)
      await p.waitForFunction(() => window.test?.ready && !window.test.map.isMoving(), null, {
        timeout: 50000,
      })
      const { renderer, ...sample } = await p.evaluate((q) => window.sample(q), q)
      report.renderer = renderer
      console.log(
        id,
        sample.up ? '3D' : '2D',
        sample.walls,
        'walls',
        sample.peak,
        'px',
        sample.distance,
        'm',
        sample.textures,
        'textures',
      )
      assert.deepEqual(sample.errors, [])
      assert(
        sample.cached &&
          sample.layers &&
          sample.peak < 0.005 &&
          sample.count === 88 &&
          sample.ring >= 28,
      )
      assert(sample.textures >= 16)
      if (id === 'flat')
        assert(!sample.up && sample.walls === 0 && sample.pitch === 0 && sample.bearing === 0)
      else assert(sample.up && sample.pitch > 0 && sample.walls > 0)
      if (id === 'central') assert(sample.highest > 200 && sample.peakHeight > 400)
      if (id === 'dark') assert.equal(sample.theme, 'night')
      if (id === 'flat' || id === 'central') assert(sample.distance < 2)
      report.views.push({ id, ...sample })
      await p.screenshot({ path: path.join(home, 'render-' + id + '.png') })
    }
    await view('harbour')
    await view('central', central)
    await view('flat', 'flat')
    await view('restored', 'depth')
    await view('dark', 'dark')
    await view('yuen-long', { center: [114.028, 22.443], zoom: 15.3, pitch: 49, bearing: 26 })
    await view('sha-tin', { center: [114.19, 22.382], zoom: 15.95, pitch: 55, bearing: 14 })
    await view('territory', { center: [114.16, 22.35], zoom: 10.2, pitch: 32, bearing: -13 })
    assert.deepEqual(faults, [])
    const sceneLoads = requests.filter((r) => r.startsWith('/blind/scene')).length
    assert.equal(sceneLoads, 1)
    report.sceneLoads = sceneLoads
    report.errors = faults
    console.log(report.renderer, sceneLoads, 'scene download')
    if (process.argv.includes('--reference'))
      f.writeFileSync(
        path.join(root, 'reports/adaptive/scene-check.json'),
        JSON.stringify(report, null, 2) + '\n',
      )
  } finally {
    await c.close()
  }
}
main().catch((e) => {
  console.error(e)
  process.exitCode = 1
})
