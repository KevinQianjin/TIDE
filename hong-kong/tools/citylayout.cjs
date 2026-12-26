// Inspect visible controls only. Clip is not accepted as a fix for overflow.
module.exports = async function layout(page, label) {
  const report = await page.evaluate(() => {
    const $ = (s) =>
      [...document.querySelectorAll(s)].filter((e) => e.clientWidth > 0 && e.clientHeight > 0)
    const horizontal = $(
      '.frost,.panel,.stage,.editor,header,.action,.scores,.welcome,.sensors,.q-field,.quantity,.result,.sticky,.list,.sheet,dialog[open],.finder,.field-warning,.segment,.time-inner,.city-time,.chips,.replay,.pills,.env,.q-name,.address,.pill,.chip,.gridTable,.water-card,.water-body,.water-time,.water-layer .evo,.main-glass,.info-glass',
    )
      .filter((e) => e.scrollWidth > e.clientWidth + 3)
      .map((e) => [e.className, e.scrollWidth, e.clientWidth])
    const vertical = $('.panel,.welcome,.water-body,.scores,.list,.main-glass,.info-glass,dialog[open]')
      .filter((e) => e.scrollHeight > e.clientHeight + 3)
      .map((e) => [e.className, e.scrollHeight - e.clientHeight])
    const bars = $('input[type=range],[role=slider]').length
    const algorithms = $(
      '.engine-pick, select[data-test=profile],.choice select, [aria-label="盲測方式"],[aria-label="Challenge type"]',
    ).length
    const surfaces = $('.frost,.brand,.pref,.finder,.map-tools,.legend,.map-name,dialog[open]').filter(
      (e) => e.matches('.frost,dialog[open]') || e.closest('.stage'),
    )
    const colors = [...new Set(surfaces.map((e) => getComputedStyle(e).backgroundColor))]
    const dark = document.documentElement.classList.contains('dark')
    const ref = document.createElement('span')
    ref.style.backgroundColor = dark ? '#102439c9' : 'rgba(255,255,255,0.71)'
    document.body.appendChild(ref)
    const expected = getComputedStyle(ref).backgroundColor
    ref.remove()
    const glass =
      colors.length > 0 &&
      colors.every((c) => c === expected) &&
      surfaces.every((e) => getComputedStyle(e).backdropFilter.includes('blur(24px)'))
    const cta = $('.panel .sticky .action,.main-glass [data-test="start"]').filter((b) => {
      const r = b.getBoundingClientRect(),
        p = b.closest('.panel,.main-glass').getBoundingClientRect()
      return r.bottom > p.bottom + 1 || r.top < p.top - 1
    }).length
    return {
      height: innerHeight,
      width: innerWidth,
      glass,
      dark,
      colors,
      surfaces: surfaces.length,
      horizontal,
      vertical,
      bars,
      algorithms,
      cta,
    }
  })
  const result = { label, ...report }
  if (
    report.horizontal.length ||
    !report.glass ||
    report.bars ||
    report.algorithms ||
    report.cta ||
    report.vertical.length
  )
    console.log('LAYOUT', JSON.stringify(result))
  return result
}
