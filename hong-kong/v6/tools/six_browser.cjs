/* Two independent browser profiles. Exercise only visible actions. No server
   test route can inject a world, a lock, a score or a sensor response. */
const { chromium } = require('playwright-core')
const f = require('node:fs'),
  path = require('node:path'),
  assert = require('node:assert/strict')
const root = path.resolve(__dirname, '..')
const [mode = 'drain', exp = 'normal', lang = 'zh', kind = 'full'] = process.argv.slice(2)
const solver = exp === 'physical',
  bridge = solver || kind === 'bridge',
  mobile = !bridge && kind !== 'desktop'
const en = lang === 'en',
  L = (a, b) => (en ? b : a)
const online =
  exp === 'mixed' ? 37 : exp.startsWith('online') ? Number(exp.slice(6)) : exp === 'off' ? 0 : 100
const factor = exp === 'mixed' ? 150 : exp.startsWith('noise') ? Number(exp.slice(5)) : 100
const frames = []
const selection = true
// Delay *transport* only for the sealed-state privacy and reload assertions.
// Neither page nor server gets a QA control, truth, or synthetic response.
let releaseStart
const holdStart=new Promise(ok=>{releaseStart=ok})
let autoStart=false
const tag = (selection ? 'v6-' : '') + ['blind', mode, exp, lang, kind].join('-')
assert(kind !== 'inline' || mode === 'drain', 'Same-map water preview is a drainage action')
const dir = path.join(root, '.work')
const base = 'http://127.0.0.1:' + Number(process.env.TIDE_TEST_PORT || 8906)
const companion = 'http://127.0.0.1:' + Number(process.env.TIDE_TEST_JUDGE || 8916)
assert.match(tag, /^[a-z0-9-]+$/)
assert.ok(/:(8906|8907|8908|8909)$/.test(base))
const allowed = new Set([base, companion])
let room,
  operator,
  secret,
  open = false
let errors = [],
  verdict,
  initial,
  seen = [],
  summary = {}
const wait = (ms) => new Promise((r) => setTimeout(r, ms))
const launch = async (judge = false) => {
  const touch = judge && mobile
  const c = await chromium.launchPersistentContext(
    f.mkdtempSync(path.join(process.env.TIDE_TEST_HOME || dir, 'qa-' + (judge ? 'j-' : 'd-'))),
    {
      timeout: 20000,
      headless: true,
      executablePath:
        process.env.TIDE_BROWSER ||
        path.join(root, '..', '.work', 'bs', 'chrome-headless-shell-win64', 'chrome-headless-shell.exe'),
      chromiumSandbox: true,
      acceptDownloads: true,
      downloadsPath: path.join(dir, 'temp'),
      viewport: touch ? { width: 390, height: 844 } : { width: 1440, height: 900 },
      isMobile: touch,
      hasTouch: touch,
      deviceScaleFactor: 1,
      args: [
        '--disable-sync',
        '--disable-background-networking',
        '--disable-component-update',
        '--no-first-run',
        '--disable-default-apps',
        ...(process.env.TIDE_GPU === '1'
          ? ['--enable-gpu', '--use-angle=d3d11']
          : ['--enable-unsafe-swiftshader']),
        '--disable-features=OptimizationHints,MediaRouter',
        '--disable-breakpad',
        '--disable-crash-reporter',
        '--no-default-browser-check',
      ],
    },
  )
  const page = c.pages()[0] || (await c.newPage())
  page.setDefaultTimeout(26000)
  page.on('requestfailed', (req) => {
    const u = new URL(req.url())
    console.log('Request failed', u.origin, u.pathname, req.failure()?.errorText)
  })
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      console.log(judge ? 'J' : 'D', 'ERROR', msg.text().slice(0, 220))
      errors.push('console')
    }
  })
  page.on('pageerror', (e) => {
    console.log(judge ? 'J' : 'D', 'UI ERROR', String(e.stack).slice(0, 500))
    errors.push('page')
  })
  page.on('response', async (resp) => {
    const u = new URL(resp.url())
    if (!resp.ok()) console.log('HTTP', resp.status(), u.pathname)
    if (!judge && u.pathname === '/blind/create' && resp.ok()) {
      const res = await resp.json().catch(() => null)
      if (res) {
        room = res.state.common.room
        operator = res.operator
        allowed.add(res.origin)
        secret = res.invite
      }
    }
    if (!judge && u.pathname === '/blind/state' && resp.ok()) {
      const q = await resp.json().catch(() => null)
      if (!q) return
      if (q.state !== 'revealed' && q.truth !== null) errors.push('early truth')
      if (q.state === 'sealed') initial = q
      if (q.state === 'revealed') verdict = q.verification
    }
  })
  await c.route('**/*', async (route) => {
    const req = route.request(),
      u = new URL(req.url())
    if (!['http:', 'https:'].includes(u.protocol)) return route.continue()
    if (
      process.env.TIDE_PREVIEW === '1' &&
      allowed.has(u.origin) &&
      u.pathname === '/blind/scene' &&
      f.existsSync(path.join(dir, 'hk-scene.bin'))
    ) {
      return route.fulfill({
        path: path.join(dir, 'hk-scene.bin'),
        contentType: 'application/octet-stream',
      })
    }
    if (
      process.env.TIDE_PREVIEW === '1' &&
      allowed.has(u.origin) &&
      ['/tide.js', '/blind.css', '/adaptive.css', '/blindRemote.js'].includes(u.pathname)
    )
      return route.fulfill({
        path: path.join(dir, 'preview', u.pathname.slice(1)),
        contentType: u.pathname.endsWith('.js') ? 'text/javascript' : 'text/css',
      })
    if (!allowed.has(u.origin)) {
      errors.push('outside')
      return route.abort()
    }
    // Separate compatibility check for the native judge on a test server only.
    if (!judge && solver && u.pathname === '/blind/create')
      return route.continue({ postData: JSON.stringify({ ...req.postDataJSON(), hardware: 'sparse' }) })
    if (!judge && u.pathname === '/blind/control' && req.method()==='POST' && req.postDataJSON().verb==='start') {
      autoStart=true
      await holdStart
    }
    if (judge) {
      if (u.pathname.startsWith('/tiles/')) errors.push('tile disclosure')
      if (u.pathname !== '/instrument' && u.pathname !== '/pair') {
        seen.push([u.pathname, req.method()])
        if (req.method() === 'POST') {
          const p = req.postDataJSON()
          if (p.action === 'reveal' && !open) errors.push('early reveal')
          if (p.action === 'measure' && !(Array.isArray(p.data) && p.data.every(Number.isInteger)))
            errors.push('non-numeric measurement')
          if (
            !open &&
            /\"(salt|cells|weather|world|sites|secret|exp|level|available|availability|noisePct|noiseFactor)\"/.test(
              req.postData(),
            )
          )
            errors.push('early settings')
        }
      }
    }
    return route.continue()
  })
  await page.addInitScript(
    ({ en, night }) => {
      localStorage.setItem('tide-hongkong-lang', en ? 'en' : 'zh')
      localStorage.setItem('tide-hongkong-theme', night ? 'dark' : 'light')
    },
    { en, night: en },
  )
  return [c, page]
}
function stage(page, state, timeout = 27000) {
  return page.locator('[data-state="' + state + '"]').waitFor({ state: 'visible', timeout })
}
async function shot(p, s, delay = 360) {
  await wait(delay)
  const q = await require('./citylayout.cjs')(p, s)
  frames.push(q)
  if (!q.glass || q.bars || q.algorithms || q.horizontal.length) errors.push(s + ' layout')
  const issues = await p.evaluate(() =>
    [...document.querySelectorAll('.panel,.stage,.editor,header,.action,.scores,.welcome')]
      .filter((e) => e.clientWidth && e.scrollWidth > e.clientWidth + 3)
      .map((e) => [
        e.classList[e.classList.length - 1],
        e.scrollWidth,
        e.clientWidth,
        [...e.children].map((c) => [c.tagName, c.offsetWidth, c.offsetLeft]),
      ]),
  )
  if (issues.length) errors.push('Overflow ' + s + ' ' + JSON.stringify(issues))
  await p.screenshot({ path: path.join(dir, tag + '-' + s + '.png'), timeout: 24000 })
}
async function stationCheck(client, record, ident, interact) {
  const control = client.locator('[data-test=offline-toggle]')
  if (online === 100 || solver) {
    assert.equal(await control.count(), 0, 'All stations reported')
    return
  }
  await control.waitFor({ timeout: 10000 })
  const received = new Set(record.trail[0].observedStations || [])
  const k = Math.ceil(record.common.links / 2)
  assert.equal(Number(await control.getAttribute('data-missing')), k - received.size)
  assert.equal(
    Number(await control.getAttribute('data-links')),
    record.common.links - received.size * 2 + (record.common.links % 2 && received.has(k - 1) ? 1 : 0),
  )
  const markers = client.locator('.station-symbol:visible')
  await markers.first().waitFor({ timeout: 9000 })
  assert(
    (await markers.evaluateAll((ms) => ms.map((m) => +m.dataset.id))).every((id) => !received.has(id)),
  )
  if (!interact) return
  await control.click()
  await client.locator('.station-symbol').first().waitFor({ state: 'detached' })
  assert.equal(await control.getAttribute('aria-pressed'), 'false')
  await control.click()
  for (let z = 0; z < 6; z++) {
    await markers.first().waitFor({ timeout: 9000 })
    const els = await markers.evaluateAll((ms) => ms.map((m) => [m.dataset.id, +m.dataset.count]))
    const [id] = els.find(([n, c]) => c === 1) || els[0]
    assert(!received.has(+id))
    await client.locator('.station-symbol[data-id="' + id + '"]').click({ timeout: 5000 })
    await wait(780)
    const card = client.locator('[data-test=offline-card]')
    if (await card.count()) {
      assert.equal(await card.getAttribute('data-id'), id)
      const buttons = card.locator('[data-test=offline-route]')
      assert.equal(await buttons.count(), mode === 'supply' && +id === k - 1 ? 1 : 2)
      await buttons.last().click()
      await wait(650)
      assert.equal(await buttons.last().getAttribute('data-id'), await card.getAttribute('data-link'))
      assert(
        await card.locator('.station-head b').evaluate((el) => el.clientWidth + 1 >= el.scrollWidth),
        'Station title truncated',
      )
      const chosen = client.locator('[data-test=offline-selected]')
      await chosen.waitFor({ timeout: 4500 })
      assert.equal(await chosen.getAttribute('data-id'), id)
      const clear = await chosen.evaluate((el) => {
        const r = el.getBoundingClientRect(),
          box = el.closest('.field').getBoundingClientRect()
        const occluded = [
          ...document.querySelectorAll(
            '.station-controls,.dock,.map-tools,.water-card,.water-time,.brand,.pref',
          ),
        ].some((x) => {
          const b = x.getBoundingClientRect()
          return (
            b.width &&
            b.height &&
            r.left < b.right &&
            r.right > b.left &&
            r.top < b.bottom &&
            r.bottom > b.top
          )
        })
        return (
          !occluded &&
          r.left >= box.left &&
          r.right <= box.right &&
          r.top >= box.top &&
          r.bottom <= box.bottom
        )
      })
      assert(clear, 'Map should leave room for the selected station')
      await shot(client, ident)
      await client.locator('[data-test=offline-close]').click()
      await btn(client, '全港', 'All Hong Kong').click()
      await wait(860)
      return
    }
  }
  throw Error('Could not inspect a silent station')
}
async function depthCheck(client, editor) {
  const overlay = editor ? 'canvas#flow' : 'canvas.points'
  const button = client.locator('[data-test="depth-mode"]')
  const map = client.locator(
    editor ? '#map canvas.maplibregl-canvas' : '.map-body canvas.maplibregl-canvas',
  )
  const canvas = await map.elementHandle()
  const read = () => client.locator(overlay).evaluate((el) => el.dataset.camera.split(',').map(Number))
  const first = await read()
  assert.equal(await button.getAttribute('data-view'), '3D')
  assert(first[3] > 0, 'Default 3D pitch: ' + first)
  for (const dim of ['2D', '3D']) {
    assert.equal(await button.innerText(), dim)
    await button.click()
    await client.waitForFunction(
      ({ overlay, dim }) => {
        const el = document.querySelector(overlay)
        if (!el?.dataset.camera) return false
        const camera = el.dataset.camera.split(',').map(Number)
        return dim === '2D' ? camera[3] === 0 && camera[4] === 0 : camera[3] >= 29.95
      },
      { overlay, dim },
      { timeout: 12000 },
    )
    await wait(680)
    assert.equal(await button.getAttribute('data-view'), dim)
    assert(await canvas.evaluate((el) => el.isConnected), 'View change must retain the WebGL canvas')
    assert(Math.abs((await read())[2] - first[2]) < 0.25, 'View change should preserve scale')
    if (dim === '2D') await shot(client, editor ? 'flat-editor' : 'flat-report')
  }
}
async function rememberMap(client, zoom = false) {
  if (mode !== 'drain') return
  const pin = client.locator('.result .list button').first()
  if (zoom && (await pin.count())) {
    await pin.click()
    await wait(1100)
  }
  const map = client.locator('main.stage .field .map-body canvas.maplibregl-canvas')
  const el = await map.elementHandle()
  const cam = await client.locator('canvas.points').getAttribute('data-camera')
  return { url: client.url(), el, cam }
}
async function verifyMap(client, original, change = false) {
  if (!original) return
  assert.equal(client.url(), original.url)
  assert.equal(await client.locator('main.shell.district').count(), 0)
  assert.equal(await client.locator('main.stage .dock').count(), 1)
  assert.equal(
    await original.el.evaluate(
      (el) =>
        el.isConnected &&
        el === document.querySelector('main.stage .field .map-body canvas.maplibregl-canvas'),
    ),
    true,
  )
  if (!change)
    assert.equal(
      await client.locator('canvas.points').getAttribute('data-camera'),
      original.cam,
      'Forecast must retain camera',
    )
}
async function checkEvidence(client, label) {
  const right = client.locator('.dock [data-test=water-evidence]')
  assert.equal(
    await client.locator('.water-card .evidence-link,.water-card [data-test=water-record]').count(),
    0,
  )
  const narrow = await client.locator('.water-shade').isVisible()
  if (narrow) await client.locator('[data-test=water-fold]').click()
  await right.locator('summary').click()
  const record = right.locator('[data-test=water-record]')
  await record.waitFor({ timeout: 9000 })
  await record.locator('.fact').first().scrollIntoViewIfNeeded()
  assert.equal((await record.locator('.check-row').count()) > 0, true)
  if (!narrow) assert((await record.boundingBox()).x > client.viewportSize().width / 2)
  await shot(client, label)
  await right.locator('summary').click()
  if (narrow) await client.locator('[data-test=water-expand]').click()
}
async function checkWater(client, original, detailed) {
  if (mode !== 'drain') return
  const pick = (k) => client.locator('[data-test="' + k + '"]')
  const tick = (t) => client.locator('.water-ticks [data-minute="' + t + '"]')
  await client.locator('canvas.points[data-minute]').waitFor({ timeout: 32000 })
  await verifyMap(client, original)
  const plot = client.locator('.water-plot')
  const b = await plot.boundingBox()
  assert(b?.width > 80)
  await client.mouse.move(b.x + b.width * 0.2, b.y + b.height / 2)
  await client.mouse.down()
  await client.mouse.move(b.x + b.width * 0.6, b.y + b.height / 2, { steps: 4 })
  await client.mouse.up()
  await client.locator('canvas.points[data-minute="18"]').waitFor({ timeout: 8500 })
  await plot.focus()
  await client.keyboard.press('ArrowRight')
  await client.locator('canvas.points[data-minute="19"]').waitFor({ timeout: 8500 })
  for (const t of [0, 10, 30]) {
    await tick(t).click()
    await client.locator('canvas.points[data-minute="' + t + '"]').waitFor({ timeout: 8500 })
    const cells = Number(await client.locator('canvas.points').getAttribute('data-cells'))
    const area = Number(
      (await client.locator('.water-when span').textContent()).split(' ')[0].replaceAll(',', ''),
    )
    assert.equal(cells * 25, area, 'Hydraulic frame and area must match')
  }
  await verifyMap(client, original)
  if (detailed) {
    await shot(client, 'watermap')
    assert(
      await client.evaluate(() => {
        const lens = document.querySelector('.lens-card')?.getBoundingClientRect()
        const chip = document.querySelector('.water-chip')?.getBoundingClientRect()
        const time = document.querySelector('.water-time')?.getBoundingClientRect()
        const separate = (a, b) =>
          !a || !b || a.left >= b.right || b.left >= a.right || a.top >= b.bottom || b.top >= a.bottom
        return separate(lens, chip) && separate(lens, time) && separate(chip, time)
      }),
      'Flood controls overlap',
    )
  }
  if (await pick('water-expand').count()) await pick('water-expand').click()
  await pick('water-card').waitFor()
  await wait(300)
  const left = await pick('water-card').boundingBox()
  assert(left.x >= 0 && left.x < 50)
  if (detailed) {
    assert.equal(await client.locator('.result .forecast-open b').count(), 0)
    await checkEvidence(client, 'right')
    await pick('water-details').click()
    assert.equal(await client.locator('dialog[open]').count(), 0)
    await shot(client, 'left')
    await pick('water-back').click()
    if (await pick('compare').count()) {
      await pick('compare').click()
      await shot(client, 'plans')
      await pick('water-back').click()
    }
  }
  await verifyMap(client, original)
}

const btn = (p, a, b) => p.getByRole('button', { name: L(a, b), exact: true }).first()
const status = async (p, s) => {
  console.log(s, (await p.locator('body').innerText()).slice(0, 265).replaceAll('\n', ' / '))
}
const find = async (j, id, amount) => {
  await btn(j, '搜尋全港地點及管段', 'Search Hong Kong or a pipe ID').click()
  const search = j.locator('.city-search input')
  await search.fill(id)
  const target = j.locator('dialog .finder-result').filter({ hasText: id }).first()
  await target.locator('.icon-btn').first().click()
  const slider = j.locator('#focus-level')
  await slider.fill(String(amount))
  await slider.press('Enter')
  assert.equal(Number(await slider.inputValue()), amount)
  await btn(j, '完成編輯', 'Done editing').click()
}
async function run() {
  const [a, p] = await launch()
  let b, j
  try {
    const live = await a.request.get(base + '/api/health')
    assert.equal(live.status(),200)
    const health=await live.json()
    assert.equal(health.version,4)
    assert.equal(health.solverGeneration,6)
    assert.deepEqual(health.profiles,['standard'])
    assert(health.challengeOnly && health.preRevealForecast && health.verifiedInterventions)
    const old = await (await a.request.get(base + '/blind/current')).json()
    assert(!old.room, 'A test room is active')
    if (kind === 'exit') await p.setViewportSize({ width: 320, height: 568 })
    await p.goto(base)
    assert.equal(await p.locator('a[href*="simulation"]').count(), 0)
    await stage(p, 'lobby')
    if (mode === 'supply') await btn(p, '供水', 'Water supply').click()
    assert.equal(await p.locator('.choice select').count(), 0)
    await p.locator('.map-body[data-ready=true]').first().waitFor({ state: 'attached', timeout: 42000 })
    await shot(p, 'lobby', 280)
    await btn(p, '建立挑戰', 'Create challenge').click()
    await stage(p, 'waiting')
    if (kind === 'full' || kind === 'outlook' || kind === 'exit') {
      await p.locator('[data-test=exit]').click()
      await p.locator('dialog .exit-options').waitFor()
      await shot(p, 'exit')
      const v = await p.locator('dialog').evaluate((el) => {
        const r = el.getBoundingClientRect()
        const [first, second] = [...el.querySelectorAll('.exit-options button')].map((b) =>
          b.getBoundingClientRect(),
        )
        return (
          first.left >= r.left &&
          second.right <= r.right &&
          first.right < second.left &&
          Math.abs(first.width - second.width) < 1.1 &&
          second.height >= 44
        )
      })
      assert(v)
      await btn(p, '取消', 'Cancel').click()
      await stage(p, 'waiting')
      if (kind === 'exit') {
        await p.locator('[data-test=exit]').click()
        await p.locator('dialog .danger').click()
        await stage(p, 'lobby')
        assert.deepEqual(errors, [])
        return
      }
    }
    await shot(p, 'pair', 1200)
    await status(p, 'WAIT')
    const link = solver
      ? await p.locator('.copybox input').inputValue()
      : await p.locator('.judge-link').getAttribute('href')
    assert.ok(link.includes(room) && link.includes(secret))
    ;[b, j] = await launch(true)
    if (bridge) {
      await j.goto(companion + '/pair')
      await j.locator('input[type=url]').fill(link)
      await btn(j, '配對', 'Pair').click()
    } else await j.goto(link)
    await stage(j, 'paired')
    assert.equal(new URL(j.url()).hash, '')
    await stage(p, 'paired')
    await j.locator('[data-ready=true]').waitFor({ state: 'attached', timeout: 60000 })
    await shot(j, 'editor', 1200)
    await status(j, 'JUDGE')
    const count = seen.length
    if (!solver) {
      const input = j.locator('#availability')
      assert.equal(await input.inputValue(), '100')
      await j.locator('.sensors button').first().click()
      assert.equal(await input.inputValue(), '99')
      await j.locator('.sensors button').last().click()
      assert.equal(await input.inputValue(), '100')
      await input.fill(String(online))
      await input.press('Enter')
      assert.equal(await input.inputValue(), String(online))
      if (online) {
        const noise = j.locator('[data-test="noise"]')
        assert.equal(await noise.locator('button').count(), 3)
        assert.equal(await noise.locator('[aria-pressed=true]').innerText(), '1×')
        await j.locator('[data-test="noise-' + factor + '"]').click()
        assert.equal(await noise.locator('[aria-pressed=true]').innerText(), String(factor / 100) + '×')
      } else assert.equal(await j.locator('[data-test="noise"]').count(), 0)
    }
    const paired = ['change', 'stable', 'swap'].includes(exp)
    if (paired) {
      await j.locator('[data-test="private-setup"]').click()
      await shot(j, 'controls')
      await j.locator('[data-test="source-' + exp + '"]').click()
      await j.locator('dialog').waitFor({ state: 'hidden' })
    }
    const ids =
      mode === 'drain' ? ['SWD7061807', 'SWD4061772', 'SWD7045158'] : ['W29317', 'W14129', 'W31107']
    if (mode === 'drain' && ['gauge', 'storm', 'grid'].includes(exp)) {
      await j.locator('.chooseSource').click()
      await shot(j, 'sources')
      const option =
        exp === 'storm'
          ? L('歷史網格預報', 'Archived nowcast')
          : exp === 'gauge'
            ? L('天文台雨量站', 'HKO gauges')
            : L('天文台網格快照', 'HKO grid snapshot')
      await j.locator('dialog button').filter({ hasText: option }).last().click()
      await j.locator('.bulletin').waitFor()
      await shot(j, 'weather')
    }
    if (mode === 'supply' && ['full', 'actions'].includes(kind)) {
      await j.locator('[data-test="reference"]').click()
      await shot(j, 'sheet')
      await j.locator('[data-test="reference"]').click()
      await btn(j, '高峰', 'Peak').click()
    }
    if (exp !== 'clear') {
      if (kind === 'map') {
        // A point away from any route may navigate the map, never create a fault.
        const canvas = j.locator('#map .maplibregl-canvas')
        await canvas.click({ position: { x: 36, y: 159 } })
        await wait(400)
        assert.equal(await j.locator('#focus-level').count(), 0)
        await btn(j, '搜尋全港地點及管段', 'Search Hong Kong or a pipe ID').click()
        await j.locator('.city-search input').fill(ids[0])
        await j
          .locator('dialog .finder-result')
          .filter({ hasText: ids[0] })
          .first()
          .locator('.finder-main')
          .click()
        await wait(1250)
        await depthCheck(j, true)
        await shot(j, 'highlight')
        const position = await j.locator('canvas#flow').evaluate((el) => {
          const { width: w, height: h } = el,
            data = el.getContext('2d').getImageData(0, 0, w, h).data
          const list = []
          for (let i = 0; i < data.length; i += 4)
            if (data[i] === 124 && data[i + 1] === 64 && data[i + 2] === 222 && data[i + 3] === 255) {
              const x = ((((i / 4) % w) + 0.5) * el.clientWidth) / w,
                y = ((Math.floor(i / 4 / w) + 0.5) * el.clientHeight) / h
              if (document.elementFromPoint(x, y)?.classList.contains('maplibregl-canvas'))
                list.push({ x, y })
            }
          return list[Math.floor(list.length / 2)]
        })
        assert(position, 'The selected route is not visible')
        await canvas.click({ position })
        await j.locator('#focus-level').waitFor()
        await shot(j, 'tap')
        await btn(j, '移除此點', 'Delete site').click()
        await btn(j, '查看全港', 'Fit Hong Kong').click()
        await wait(870)
        if (mode === 'drain') {
          await j.locator('.rain-btn').last().click()
          await j.locator('#map .maplibregl-canvas').click({ position: { x: 185, y: 282 } })
          await j
            .getByRole('spinbutton', { name: L('局部雨強', 'Local rain intensity'), exact: true })
            .waitFor()
          await j
            .getByRole('spinbutton', { name: L('局部雨強', 'Local rain intensity'), exact: true })
            .press('End')
          await shot(j, 'shower')
          await j.locator('.rain-btn').first().click()
        }
      }
      await find(j, ids[0], 3)
      if (exp === 'swap') await j.locator('.source-side button').last().click()
      await find(j, ids[1], 27)
      if (!solver && (online < 100 || ['normal', 'change'].includes(exp))) await find(j, ids[2], 82)
    }
    await shot(j, 'pins', 650)
    await btn(j, '查看全港', 'Fit Hong Kong').click()
    await shot(j, 'map', 730)
    assert.ok(
      seen.slice(count).every(([u, verb]) => u === '/blind/state' && verb === 'GET'),
      'Map disclosure ' +
        JSON.stringify(seen.slice(count).filter(([u, v]) => u !== '/blind/state' || v !== 'GET')),
    )
    assert.equal(
      await p
        .locator('body')
        .innerText()
        .then((x) => ids.some((id) => x.includes(id))),
      false,
    )
    if (kind === 'setup') {
      assert.deepEqual(errors, [])
      return
    }
    await btn(j, '封存並啟動檢查', 'Seal & start inspection').click()
    await stage(j, 'sealed')
    await stage(p, 'sealed')
    for (const view of [p, j])
      assert.equal(await view.locator('.station-controls,.station-symbol').count(), 0)
    await shot(p, 'seal')
    assert(
      initial &&
        initial.valueCount === 0 &&
        initial.count === 0 &&
        !initial.request &&
        !initial.prediction,
    )
    if (kind === 'full') {
      await j.reload()
      await stage(j, 'sealed')
      await j.locator('.map-loading').waitFor({ state: 'hidden' })
      await p.reload()
      await stage(p, 'sealed')
    }
    releaseStart()
    assert(autoStart, 'The display must have requested inspection without a second click')
    await stage(p, 'running')
    await stage(j, 'running')
    if (exp === 'normal' && kind === 'full') {
      await btn(p, '暫停檢查', 'Pause').click()
      await btn(p, '繼續檢查', 'Resume').waitFor()
      const q0 = await (await a.request.get(base + '/blind/state?room=' + room)).json()
      await wait(1400)
      const q1 = await (await a.request.get(base + '/blind/state?room=' + room)).json()
      assert.equal(q1.count, q0.count)
      await btn(p, '繼續檢查', 'Resume').click()
    }
    if (online && !['change','stable','pauseoff'].includes(exp)) {
      const speed=p.locator('.six-pace')
      await speed.waitFor()
      assert.equal(await speed.locator('button').count(),5)
      if (kind==='full') {
        await speed.locator('[data-pace="2"]').click()
        await speed.locator('[data-pace="2"][aria-pressed=true]').waitFor()
      }
    }
    if (['change', 'stable'].includes(exp)) {
      await stage(j, 'checkpoint')
      if (exp === 'change') await find(j, ids[0], 75)
      await shot(j, 'checkpoint')
      await btn(j, '第二次封存並繼續', 'Seal again and continue').click()
    }
    if (online) {
      await p.locator('.evidence summary').waitFor({ timeout: 125000 })
      await p.locator('.evidence summary').click()
      await shot(p, 'scan', 420)
      await p.locator('.evidence summary').click()
      if (exp === 'pauseoff') await btn(j, '關閉感測器並停止', 'Stop sensor feed').click()
      await shot(p, 'active', solver ? 6500 : 2400)
    }
    await stage(j, 'received', 190000)
    await stage(p, 'received')
    if (online < 100 && !solver) {
      for (const client of [p, j]) {
        assert(await client.locator('[data-test="coverage-before"]').isVisible())
        assert.equal(await client.locator('[data-test="coverage-after"]').count(), 0)
        assert.equal(await client.locator('[data-test="revealed-settings"]').count(), 0)
      }
    }
    const pending = online ? 'forecast-before' : 'no-feed'
    await j.locator('[data-test="' + pending + '"]').waitFor({ timeout: 180000 })
    await p.locator('[data-test="' + pending + '"]').waitFor({ timeout: 20000 })
    const surveyed = await (await a.request.get(base + '/blind/state?room=' + room)).json()
    if (mode==='drain' && surveyed.forecast.body.advice) {
      await p.locator('[data-test="water-layer"]').waitFor({timeout:65000})
      await p.locator('[data-test="forecast-before"][aria-expanded="true"]').click()
      await p.locator('[data-test="water-layer"]').waitFor({state:'detached'})
    }
    await stationCheck(p, surveyed, 'stations', online < 100)
    await stationCheck(j, surveyed, 'station-private', online < 100)
    if (kind === 'map') await depthCheck(p, false)
    let retained,
      hadPreview = false
    if (online && ['full', 'outlook', 'bridge', 'actions', 'inline'].includes(kind)) {
      const client = kind === 'outlook' || kind === 'bridge' ? j : p
      retained = await rememberMap(client, true)
      await client.locator('[data-test="forecast-before"]').click()
      await client.locator('[data-phase="forecast"]').waitFor({ state: 'attached', timeout: 120000 })
      await checkWater(client, retained, true)
      await shot(client, 'before', 600)
      assert.equal(await client.locator('[data-test="execute"]').count(), 0)
      const early = await (await a.request.get(base + '/blind/state?room=' + room)).json()
      assert.equal(early.state, 'received')
      assert.equal(early.truth, null)
      assert.equal(early.verification, null)
      assert.equal(early.forecast.body.status, 'ready')
      assert.equal(early.forecast.body.frames.wait.length, 31)
      if (await client.locator('[data-test="preview"]').count()) {
        hadPreview = true
        await client.locator('[data-test="preview"]').click()
        await client.locator('[data-test="locked-preview"]').waitFor()
        assert.equal(await client.locator('[data-test="execute"]').count(), 0)
        await shot(client, 'lockedpreview', 950)
      }
      await verifyMap(client, retained)
      if (kind !== 'inline') {
        await client.locator('[data-test="back-score"]').click()
        await client.locator('[data-test="forecast-before"]').waitFor()
        await verifyMap(client, retained)
      }
    }
    await shot(p, 'lock')
    await shot(j, 'receipt')
    if (kind !== 'inline' && ['normal', 'storm', 'gauge', 'grid'].includes(exp)) {
      for (const view of [p, j]) {
        const lens = view.locator('[data-test="lens"]')
        await lens.waitFor()
        const first = await lens.getAttribute('data-host')
        assert(ids.includes(first), 'Only a measured host may appear')
        const box = await lens.evaluate((el) => {
          const title = el.querySelector('.lens-id'),
            card = el.querySelector('.lens-card'),
            rect = card.getBoundingClientRect()
          return [
            title.clientWidth,
            card.scrollWidth - card.clientWidth,
            rect.left,
            rect.top,
            innerWidth - rect.right,
            innerHeight - rect.bottom,
          ]
        })
        assert(
          box[0] >= 70 && box[1] <= 2 && box.slice(2).every((x) => x >= -1),
          'Fault inset clipped ' + box,
        )
        await lens.locator('[data-test="lens-next"]').click()
        await wait(250)
        assert.notEqual(await lens.getAttribute('data-host'), first)
        await lens.locator('[data-test="lens-prev"]').click()
        assert.equal(await lens.getAttribute('data-host'), first)
        await lens.locator('[data-test="lens-close"]').click()
        assert.equal(await lens.count(), 0)
        await view.locator('.result .list button').first().click()
        await lens.waitFor()
        await shot(view, view === p ? 'closeup' : 'mobilezoom', 920)
      }
    }
    if (kind === 'full' || kind === 'archive') {
      const event = j.waitForEvent('download')
      await btn(j, '另存預測憑證', 'Save prediction receipt').click()
      await (await event).saveAs(path.join(dir, tag + '-private.json'))
    }
    assert.equal(await btn(p, '揭曉真相', 'Reveal answer').count(), 0)
    const lock = await p.locator('.keyline code').first().getAttribute('title')
    assert.equal(lock, await j.locator('.keyline code').first().getAttribute('title'))
    const record = await (await a.request.get(base + '/blind/state?room=' + room)).json()
    assert.equal(record.truth, null)
    const prediction = JSON.parse(record.prediction)
    assert.equal(record.common.reasonPolicy, 'observations-v1')
    if (selection && record.profile !== 'monitor') {
      assert.equal(record.common.modelPolicy, 'active-response-1')
      assert.deepEqual(prediction.selection, record.report.selection)
      const m = prediction.selection
      assert.match(m.assignment, /^[0-9a-f]{64}$/)
      assert.equal(
        Object.values(m.experts).reduce((a, b) => a + b, 0),
        m.groups,
      )
      assert(m.spatial >= 0 && m.spatial <= m.links)
      if(!solver) {
        assert.equal(m.generation,6)
        assert.equal(m.confirmed,prediction.sites.length)
        assert.equal(m.extraTime,0)
        assert.equal(m.extraCost,0)
        assert(record.trail.every(t=>t.site<0 || [0,4].includes(t.criteria.clock)))
        if (online < 100 && online) {
          assert.equal(m.channel, 'pulse')
          assert(m.blindLinks>0)
        }
      }
      assert(m.extra >= 0 && m.extra <= 24)
      assert(record.trail.every((v) => v.result.selection && v.result.selection.stations > 0))
      assert.equal(
        record.trail.reduce((a, v) => a + v.inputs, 0),
        prediction.readings,
      )
      if (online && !solver) {
        assert.equal(m.available, record.report.available)
        assert(Math.abs(m.noise - factor / 100) < 0.19)
        if (online < 100 || factor === 200) {
          assert(m.telemetry > 0 && m.epochs >= m.telemetry && m.epochs <= 3 * m.telemetry)
          const panel = record.trail.filter((t) => t.site === (online<100?-7:-6))
          assert.equal(panel.length, 1)
          assert.equal(panel[0].hydraulicStations, m.telemetry)
          assert.equal(panel[0].distinctEpochs, m.epochs)
          assert(m.graphUsed)
        }
        if (kind !== 'inline') assert(await p.locator('.result [data-test=model-summary]').isVisible())
      }
      if (!online) assert(!m.available && !m.telemetry && !m.extra && !m.graphUsed)
      assert(
        record.trail.every(
          (v) => !(v.site >= 0 && v.before != null) || (v.before >= 0 && v.before <= 1),
        ),
      )
    }
    const reasons = prediction.limitations.map((row) => row.kind)
    assert.equal(!!reasons.length, ['partial', 'uncertain'].includes(prediction.status))
    for (const client of [p, j]) {
      const shown = client.locator('[data-reason]')
      assert.deepEqual(await shown.evaluateAll((es) => es.map((el) => el.dataset.reason)), reasons)
      for (const reason of reasons) {
        const text = await client.locator('[data-reason="' + reason + '"]').innerText()
        assert(text.length > 10 && !text.includes('undefined'), text)
        if (reason === 'coverage') assert(text.includes(prediction.unknown.toLocaleString('en-US')))
      }
    }
    assert.equal(record.common.pinPolicy, 'network-v1')
    assert(record.forecast && record.forecast.header.verb === 'forecast')
    assert(record.runtime.profileRemoved && record.runtime.appContainer)
    assert(record.trail.every((t) => t.inputs === 0 || t.valid))
    await status(p, 'LOCK')
    open = true
    await btn(j, '揭曉真相', 'Reveal answer').click()
    await stage(p, 'revealed', 120000)
    await shot(p, 'merging', 650)
    await stage(j, 'revealed')
    await shot(p, 'grade', 2350)
    await shot(j, 'judge')
    await status(p, 'SCORE')
    if (kind === 'inline') {
      await verifyMap(p, retained)
      assert.equal(await p.locator('[data-test="water-layer"]').count(), 1)
      if (hadPreview) await p.locator('[data-test="execute"]').waitFor({ timeout: 8000 })
      else {
        assert.equal(
          verdict.hits + verdict.false,
          0,
          'A measured blockage should have a treatment option',
        )
        await p.locator('[data-test="no-intervention"]').waitFor({ timeout: 8000 })
        assert.equal(await p.locator('[data-test="execute"]').count(), 0)
      }
      await p.locator('[data-test="back-score"]').click()
      await verifyMap(p, retained)
    }
    if (['swap', 'change'].includes(exp)) {
      await p.locator('.result .segment button').last().click()
      await shot(p, 'alternate')
      await p.locator('.result .segment button').nth(1).click()
    }
    assert.ok(verdict?.verified)
    if (paired) {
      assert.equal(verdict.experiment, exp)
      if (exp !== 'swap')
        assert.equal(JSON.parse(record.prediction).stability.detected, exp === 'change')
      assert.equal(record.report.available, Math.ceil(record.common.links / 2))
    } else if (!solver) {
      assert.equal(verdict.available, online)
      assert.equal(verdict.noisePct, online ? factor : undefined)
      const title = await p.locator('[data-test="outcome"]').innerText()
      if (verdict.verified && verdict.matched && verdict.truth > 0 && !verdict.stopped) {
        for (const client of [p, j]) {
          const color = await client
            .locator('[data-test=outcome]')
            .evaluate((el) => getComputedStyle(el).color)
          assert.ok(['rgb(7, 119, 92)', 'rgb(93, 230, 180)'].includes(color), 'Result color: ' + color)
          assert((await client.locator('.head.ok').count()) > 0)
        }
      }
      assert(!/僅確認局部|Local evidence only/.test(title))
      if (online)
        assert(
          (await p.locator('[data-test="revealed-settings"]').innerText()).includes(factor / 100 + '×'),
        )
      if (online < 100) {
        assert.equal(
          verdict.offlineMisses,
          verdict.rows.filter((r) => !r.observed && r.status === 'miss').length,
        )
        assert(await p.locator('[data-test="coverage-after"]').isVisible())
        if (verdict.matched && verdict.truth && online)
          assert.equal(title, L('本題全部命中', 'All faults found'))
      }
      const stations = Math.ceil(record.common.links / 2)
      assert.equal(record.report.available, Math.round((stations * online) / 100))
      if (online < 100) {
        assert(!verdict.exact && ['partial', 'uncertain'].includes(verdict.status))
        assert.equal(record.report.confidence, null)
        if (!online) {
          assert.equal(record.valueCount, 0)
          assert.equal(await p.locator('[data-test=no-samples]').count(),1)
          assert.equal(await p.locator('.result small.ok').count(),0)
        }
        else assert.equal(record.trail[0].observedStations.length, record.report.available)
      }
    }
    if (['normal', 'change', 'stable'].includes(exp)) assert.ok(verdict.exact)
    if (exp === 'off' || exp === 'pauseoff') assert.equal(verdict.status, 'uncertain')
    if (exp === 'swap') assert.ok(verdict.sourceScore.exact && !verdict.exact)
    await btn(p, '重播檢查過程', 'Replay inspections').click()
    await p.locator('.replay input').waitFor()
    await btn(p, '暫停', 'Pause').click()
    await p.locator('.replay input').focus()
    await p.keyboard.press('Home')
    assert.equal(await p.locator('.replay input').inputValue(), '0')
    await shot(p, 'rewind')
    assert.equal(await p.locator('[data-test=outcome],[data-test=plan-advice],[data-test=use-advice],[data-test=execute]').count(),0)
    assert.equal(await p.locator('.replay .six-pace button').count(),5)
    assert.equal(
      await p.locator('.station-controls,.station-symbol').count(),
      0,
      'No future station readings in replay',
    )
    await p.locator('.replay input').press('ArrowRight')
    assert.equal(await p.locator('.replay input').inputValue(), '1')
    await stationCheck(p, record, 'replay-offline', false)
    await btn(p, '返回評分', 'Back to score').click()
    if (kind === 'full' || kind === 'archive') {
      const pdf = await a.request.get(base + '/blind/pdf?room=' + room)
      assert.equal(pdf.status(), 200)
      assert.equal((await pdf.body()).slice(0, 4).toString(), '%PDF')
      const download = p.waitForEvent('download', { timeout: 65000 })
      await p.locator('.files a').last().click()
      await (await download).saveAs(path.join(dir, tag + '.zip'))
    }
    if (kind==='apply') {
      assert(record.forecast.body.advice && !record.forecast.body.advice.monitor,'A recommendation is required')
      await p.locator('[data-test=use-advice]').click()
      await p.locator('[data-phase=review]').waitFor({state:'attached',timeout:180000})
      await shot(p,'apply-review')
      await p.locator('[data-phase=verified]').waitFor({state:'attached',timeout:180000})
      await shot(p,'apply-verified')
      await p.locator('[data-test=back-score]').click()
      const checked = await (await a.request.get(base + '/blind/state?room=' + room)).json()
      assert.deepEqual(checked.forecast, record.forecast)
      assert.equal(checked.prediction, record.prediction)
      assert.deepEqual(checked.verification, verdict)
    }
    if (['full', 'outlook', 'bridge', 'actions'].includes(kind)) {
      const client = kind === 'outlook' || kind === 'bridge' ? j : p
      const pick = (k) => client.locator('[data-test="' + k + '"]')
      const waitPhase = (phase) =>
        client.locator('[data-phase="' + phase + '"]').waitFor({ state: 'attached', timeout: 185000 })
      if (online === 0) {
        await pick('no-feed').waitFor()
        assert.equal(await pick('outlook').count(), 0)
      } else {
        const original = await rememberMap(client)
        await pick('outlook').click()
        await waitPhase('forecast')
        await checkWater(client, original, false)
        await shot(client, 'forecast', 600)
        if (mode === 'drain') await checkEvidence(client, 'details')
        else {
          await client.locator('.evidence-link').first().click()
          await shot(client, 'details')
          await client
            .locator('dialog')
            .getByRole('button', { name: L('關閉', 'Close'), exact: true })
            .first()
            .click()
        }
        if (['located', 'partial'].includes(verdict.status) && verdict.found) {
          await pick('evolution').click()
          await pick('fan').waitFor()
          await shot(client, 'fan')
          await pick('evolution-plan').selectOption({ index: 1 })
          await client.locator('.evo-time').focus()
          await client.keyboard.press('ArrowLeft')
          assert.equal(await client.locator('.evo-time').getAttribute('aria-valuetext'), '110 min')
          await client.locator('[data-metric="impact"]').click()
          await client.locator('.evo-preview').click()
          await waitPhase('preview')
          await shot(client, 'preview', 950)
          await verifyMap(client, original)
          await pick('execute').click()
          await waitPhase('review')
          await shot(client, 'review')
          await waitPhase('verified')
          await shot(client, 'verified', 900)
        }
        await verifyMap(client, original)
        await pick('back-score').click()
        await client.locator('.result').waitFor()
        const checked = await (await a.request.get(base + '/blind/state?room=' + room)).json()
        assert.deepEqual(checked.forecast, record.forecast)
        assert.equal(checked.prediction, record.prediction)
        assert.deepEqual(checked.verification, verdict)
      }
    }
    await btn(p, '再次挑戰', 'New challenge').click()
    await stage(p, 'lobby')
    await p.locator('.start-card .link').first().click()
    await p.locator('.past button[data-room="' + room + '"]').click()
    await stage(p, 'revealed')
    await p.locator('[data-test=outcome]').waitFor()
    if (online < 100 && !solver) {
      assert(await p.locator('[data-test=coverage-after]').isVisible())
      await stationCheck(p, record, 'history-offline', false)
    }
    summary = {
      mode,
      exp,
      lang,
      autoStart,
      forecast:record.forecast.body.status,
      recommendation:record.forecast.body.advice,
      code:record.common.observer,
      kind,
      bridge,
      mobile,
      room,
      frames,
      online: solver ? null : online,
      pinPolicy: record.common.pinPolicy,
      reasons,
      responding: record.report.available,
      readings: record.valueCount,
      observations: record.count,
      visits: record.report.visits,
      hits: verdict.hits,
      truth: verdict.truth,
      missed: verdict.missed,
      false: verdict.false,
      noise: verdict.noisePct,
      offlineMisses: verdict.offlineMisses,
      matched: verdict.matched,
      status: verdict.status,
      verified: verdict.verified,
      exact: verdict.exact,
      controls: verdict.sourceScore?.exact,
      profileRemoved: record.runtime.profileRemoved,
      selection: prediction.selection,
      errors,
    }
    assert.deepEqual(errors, [])
    f.writeFileSync(path.join(dir, tag + '.json'), JSON.stringify(summary))
    console.log('OK', JSON.stringify({ ...summary, frames: frames.length }))
  } catch (e) {
    await status(p, 'DISPLAY FAILED').catch(() => {})
    await shot(p, 'error', 60).catch(() => {})
    if (j) {
      await status(j, 'JUDGE FAILED').catch(() => {})
      await shot(j, 'fault', 60).catch(() => {})
    }
    throw e
  } finally {
    releaseStart()
    if (room && operator)
      await a.request
        .post(base + '/blind/control', { data: { room, token: operator, verb: 'close' } })
        .catch(() => {})
    if (b) await b.close()
    await a.close()
  }
}
run().catch((e) => {
  console.log('FAILED', String(e.stack).slice(0, 750))
  process.exitCode = 1
})
