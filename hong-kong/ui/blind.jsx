import React, { useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { api, dual } from './blindShared'
import { Display } from './blindDisplay'
import { Judge } from './blindJudge'
// All sheets are public and identical for every room. Load them before pairing.
const restoreStyles = () => {
  for (const sheet of document.querySelectorAll('link[rel="stylesheet"]')) {
    if (sheet.sheet) continue
    let attempts = 0
    const retry = () => {
      if (sheet.sheet || attempts >= 2) return
      attempts++
      const ref = new URL(sheet.href)
      ref.searchParams.set('retry', String(attempts))
      sheet.href = ref.href
    }
    sheet.addEventListener('error', () => setTimeout(retry, 260))
    retry()
  }
}
if (document.readyState === 'complete') restoreStyles()
else window.addEventListener('load', restoreStyles, { once: true })
const url = new URL(location.href)
const LANG = 'tide-hongkong-lang',
  THEME = 'tide-hongkong-theme'
function App() {
  const [en, lang] = useState(
    () => (url.searchParams.get('lang') || localStorage.getItem(LANG)) === 'en',
  )
  const [night, tone] = useState(
    () => (url.searchParams.get('theme') || localStorage.getItem(THEME)) === 'dark',
  )
  const [info, set] = useState(null)
  const L = dual(en)
  function flip(what) {
    if (what === 'night') {
      localStorage.setItem(THEME, night ? 'light' : 'dark')
      tone(!night)
    } else {
      localStorage.setItem(LANG, en ? 'zh' : 'en')
      lang(!en)
    }
  }
  useEffect(() => {
    api('/blind/info')
      .then(set)
      .catch(() => set({ role: 'failed' }))
  }, [])
  useEffect(() => {
    document.documentElement.classList.toggle('dark', night)
    document.documentElement.lang = en ? 'en' : 'zh-HK'
    document.querySelector('[name="theme-color"]').content = night ? '#10283b' : '#edf4f8'
    document.title =
      'TIDE · ' +
      (url.pathname === '/challenge'
        ? L('盲測挑戰', 'Blind Challenge')
        : info && ['judge', 'companion'].includes(info.role)
          ? L('私人評委端', 'Private judge')
          : 'Hong Kong')
  }, [night, en, info])
  const ui = { en, night, flip }
  if (!info || info.role === 'failed')
    return (
      <div className="splash">
        <img src="/mark.svg" alt="" width="48" />
        TIDE
        {info && (
          <button className="link" onClick={() => location.reload()}>
            {L('重新連線', 'Reconnect')}
          </button>
        )}
      </div>
    )
  if (info.role !== 'display') return <Judge info={info} ui={ui} />
  return <Display info={info} ui={ui} />
}
createRoot(document.getElementById('app')).render(<App />)
