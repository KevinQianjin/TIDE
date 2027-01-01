import {chromium} from '../frontend/node_modules/playwright-core/index.mjs'
import path from 'node:path'
import fs from 'node:fs'
import {fileURLToPath} from 'node:url'
import {artifact} from './run-output.mjs'
export {artifact}
export const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
export const origin=process.env.BBX_TEST_URL||'http://127.0.0.1:8740'
const exe=process.env.CHROME_PATH||['C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe','C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe'].find(s=>fs.existsSync(s))
export async function launch(w=1440,h=900,options={}){
  const {independentClock=false,graphics=process.env.BBX_RTX==='1'?['--force_high_performance_gpu','--use-angle=d3d11']:[],...contextOptions}=options
  // An empty profile path gives Playwright ownership of a fresh temporary
  // profile. It cleans up browser state on close, separately from evidence.
  const context=await chromium.launchPersistentContext('',{
    timeout:18000,executablePath:exe,viewport:{width:w,height:h},headless:true,acceptDownloads:false,ignoreHTTPSErrors:false,
    args:[...graphics,...(independentClock?['--disable-frame-rate-limit','--disable-gpu-vsync']:[]),'--no-first-run','--no-default-browser-check','--disable-extensions','--disable-component-update',
          '--no-pings','--disable-domain-reliability','--disable-sync','--disable-background-networking',
          '--disable-breakpad','--disable-crash-reporter','--disable-background-timer-throttling',
          '--disable-renderer-backgrounding','--enable-unsafe-swiftshader','--disable-features=Translate,MediaRouter,OptimizationHints,AutofillServerCommunication'],
    ...contextOptions})
  console.log('Browser ready')
  const page=context.pages()[0]||await context.newPage()
  const errors=[],external=[]
  context.on('page',p=>capture(p))
  function capture(p){
    p.on('pageerror',e=>{errors.push(e.stack||e.message);console.error(e.message)})
    p.on('console',e=>{if(e.type()==='error'){errors.push(e.text());console.error(e.text().slice(0,500))}else if(e.type()==='warning')console.warn(e.text().slice(0,180))})
  }
  capture(page)
  await context.route('**/*',route=>{
    const u=new URL(route.request().url())
    if(u.protocol==='file:'&&fileURLToPath(u).startsWith(root+path.sep))return route.continue()
    if(['data:','blob:','about:'].includes(u.protocol)||['127.0.0.1','localhost'].includes(u.hostname))return route.continue()
    external.push(u.href);return route.abort()
  })
  const snap=async (name,p=page,timeout=700)=>{
    await p.waitForTimeout(timeout)
    await p.screenshot({path:artifact(name+'.png'),animations:'allow',timeout:45000})
  }
  return {context,page,errors,external,snap}
}
