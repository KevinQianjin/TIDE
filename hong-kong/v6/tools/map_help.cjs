/* Real display/judge accessibility regression; no world or result injection.
   Run against an isolated --test-records server with TIDE_PREVIEW=1. */
const { chromium } = require('playwright-core')
const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const root = path.resolve(__dirname, '..')
const base = `http://127.0.0.1:${process.env.TIDE_TEST_PORT || 8909}`
assert.match(base, /:(8906|8907|8908|8909)$/)
async function main() {
  const browser = await chromium.launch({
    executablePath: process.env.TIDE_BROWSER,
    headless: true, chromiumSandbox: true,
    args: ['--enable-unsafe-swiftshader'],
  })
  const report = []
  try {
    for (const en of [true, false]) {
      const context = await browser.newContext()
      let room, operator
      const allowed = new Set([base])
      const errors = []
      context.on('page', p => p.on('pageerror', e => errors.push(String(e))))
      await context.addInitScript(en => {
        if (location.protocol === 'http:') localStorage.setItem('tide-hongkong-lang', en ? 'en' : 'zh')
      }, en)
      if (process.env.TIDE_PREVIEW === '1') await context.route('**/*', route => {
        const u = new URL(route.request().url())
        if (allowed.has(u.origin) && ['/tide.js', '/blindRemote.js', '/adaptive.css', '/blind.css'].includes(u.pathname))
          return route.fulfill({ path: path.join(root, '.work/preview', u.pathname.slice(1)), contentType: u.pathname.endsWith('.js') ? 'text/javascript' : 'text/css' })
        return route.continue()
      })
      try {
        assert.equal((await (await context.request.get(base + '/blind/current')).json()).room, null)
        const display = await context.newPage()
        display.setDefaultTimeout(60000)
        display.on('response', async response => {
          if (new URL(response.url()).pathname === '/blind/create' && response.ok()) {
            const q = await response.json()
            room = q.state.common.room; operator = q.operator; allowed.add(q.origin)
          }
        })
        await display.goto(base)
        await display.locator('.map-body[data-ready=true]').first().waitFor({ state: 'attached' })
        await display.getByRole('button', { name: en ? 'Create challenge' : '建立挑戰', exact: true }).click()
        const link = display.locator('.judge-link')
        await link.waitFor()
        const judge = await context.newPage()
        judge.setDefaultTimeout(60000)
        await judge.goto(await link.getAttribute('href'))
        await judge.locator('[data-ready=true]').first().waitFor({ state: 'attached' })
        await display.locator('main.stage[data-state=paired]').waitFor()
        assert.equal(await display.locator('.judge-link').count(), 0, 'Screenshots must not include an invitation link')
        for (const [role, page] of [['display', display], ['judge', judge]]) {
          for (const width of [1280, 390, 320]) {
            await page.setViewportSize({ width, height: width === 320 ? 568 : 800 })
            assert.equal(await page.locator('.map-tools [data-test=map-help],.map-buttons [data-test=map-help]').count(), 0, 'No permanent map-help toolbar button')
            const about = page.getByRole('button', { name: en ? 'Data and limitations' : '資料與限制', exact: true })
            if (role === 'judge') {
              await about.focus()
              await page.keyboard.press('Enter')
              await page.getByRole('dialog', { name: en ? 'Data and limitations' : '資料與限制', exact: true }).waitFor()
            }
            const button = page.locator('[data-test=map-help]')
            await button.scrollIntoViewIfNeeded()
            await page.screenshot({ path: path.join(root, `.work/map-help-entry-${en ? 'en' : 'zh'}-${role}-${width}.png`) })
            await button.focus()
            await page.keyboard.press('Enter')
            const dialog = page.getByRole('dialog', { name: en ? 'Map controls' : '地圖操作', exact: true })
            await dialog.waitFor()
            assert.equal(await button.getAttribute('aria-expanded'), 'true')
            assert.equal(await dialog.locator('dt').count(), 4)
            const bounds = await dialog.evaluate(d => {
              const r = d.getBoundingClientRect()
              return { fits: r.left >= 0 && r.right <= innerWidth && r.top >= 0 && r.bottom <= innerHeight, horizontalOverflow: d.scrollWidth > d.clientWidth }
            })
            assert(bounds.fits && !bounds.horizontalOverflow, JSON.stringify({ role, width, bounds }))
            await page.screenshot({ path: path.join(root, `.work/map-help-${en ? 'en' : 'zh'}-${role}-${width}.png`) })
            const lastInstruction = dialog.locator('dd').last()
            await lastInstruction.scrollIntoViewIfNeeded()
            assert(await lastInstruction.evaluate(d => {
              const text = d.getBoundingClientRect()
              const modal = d.closest('dialog').getBoundingClientRect()
              return text.top >= modal.top && text.bottom <= modal.bottom
            }), 'The final instruction is reachable without closing the dialog')
            await page.keyboard.press('Escape')
            await dialog.waitFor({ state: 'detached' })
            assert(await button.evaluate(b => b === document.activeElement), 'Escape restores focus')
            await button.click()
            await dialog.getByRole('button', { name: en ? 'Close' : '關閉', exact: true }).click()
            await dialog.waitFor({ state: 'detached' })
            assert(await button.evaluate(b => b === document.activeElement), 'Close restores focus')
            if (role === 'judge') {
              await page.keyboard.press('Escape')
              await page.getByRole('dialog', { name: en ? 'Data and limitations' : '資料與限制', exact: true }).waitFor({ state: 'detached' })
              assert(await about.evaluate(b => b === document.activeElement), 'Parent dialog restores focus')
            }
            const toggle = page.locator('[data-test=depth-mode]')
            await toggle.waitFor()
            const before = await toggle.getAttribute('data-view')
            await toggle.click()
            assert.notEqual(await toggle.getAttribute('data-view'), before)
            await toggle.click()
            assert.equal(await toggle.getAttribute('data-view'), before)
            report.push({ language: en ? 'en' : 'zh', role, width, passed: true })
          }
        }
        assert.deepEqual(errors, [])
      } finally {
        if (room && operator) assert((await context.request.post(base + '/blind/control', { data: { room, token: operator, verb: 'close' } })).ok())
        await context.close()
      }
    }
    fs.writeFileSync(path.join(root, '.work/map-help.json'), JSON.stringify(report, null, 2) + '\n')
    console.log(JSON.stringify({ passed: report.length, checks: report }))
  } finally { await browser.close() }
}
main().catch(e => { console.error(e); process.exitCode = 1 })
