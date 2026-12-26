/** Real-time check of the current harbour renderer, no simulated clock. */
import {launch,root,origin} from './browser.mjs'
import path from 'node:path'
import assert from 'node:assert/strict'
import fs from 'node:fs'
const [tag='trial',independent='free',size='1440',mode='all']=process.argv.slice(2)
assert(/^[a-z0-9-]+$/.test(tag))
const w=Number(size),h=w>700?Math.round(w*.625):844
const {context,page:p,errors,external}=await launch(w,h,{independentClock:independent==='free'})
const el=s=>p.locator(s).first(),tap=async s=>{await el(s).click();await p.mouse.move(1,1)}
const wait=ms=>p.waitForTimeout(ms)
const report={width:w,height:h,clock:independent,method:'Mean of rendered frames per second over complete in-scene intervals. Real time, headless Chromium, adaptive drawing buffer. The free run disables browser vsync. Neither profile measures a physical monitor.',profiles:{}}
const sec=mode==='short'?4.6:9.4
async function read(label){
  await wait(mode==='short'?1850:3750)
  const values=await p.evaluate(async duration=>{
    const c=document.querySelector('canvas.city')
    const start=performance.now(),samples=[]
    let last=start
    const measure=e=>samples.push(e.detail)
    c.dataset.profile='yes'
    c.addEventListener('bbx-frame-rate',measure)
    await new Promise(done=>{
      const check=t=>{
        last=t
        if(t-start<duration)requestAnimationFrame(check)
        else done()
      }
      requestAnimationFrame(check)
    })
    c.removeEventListener('bbx-frame-rate',measure)
    const gl=c.getContext('webgl2'),d=gl.getExtension('WEBGL_debug_renderer_info')
    return {samples,elapsed:last-start,gpu:d&&gl.getParameter(d.UNMASKED_RENDERER_WEBGL)}
  },sec*1000)
  const v=values.samples.length>1?values.samples.slice(1):values.samples
  assert(v.length>0)
  const rate=1000*v.reduce((a,b)=>a+b.frames,0)/v.reduce((a,b)=>a+b.ms,0)
  const round=v=>+v.toFixed(2)
  const o={fps:round(rate),minIntervalFPS:round(Math.min(...v.map(k=>k.frames*1000/k.ms))),frames:v.reduce((n,k)=>n+k.frames,0),elapsedMs:round(v.reduce((n,k)=>n+k.ms,0)),
    quality:v.at(-1).quality,sprays:Math.max(...v.map(i=>i.tyres.drops)),size:[v.at(-1).w,v.at(-1).h]}
  report.profiles[label]={...o,samples:v}
  report.gpu=values.gpu
  console.log(label,JSON.stringify(o))
}
try{
 await p.goto(origin+'/?lang=en')
 await el('.cityStart').waitFor({timeout:52000})
 await tap('.cityClock')
 await el('input[type=time]').fill('13:10')
 await p.keyboard.press('Escape')
 await read('harbour')
 await tap('[data-explore]')
 await tap('[data-angles]')
 await tap('[data-camera=street]')
 await read('street')
 await tap('.cityClock');await tap('[data-showers]');await p.keyboard.press('Escape')
 await tap('[data-camera=bus]')
 await read('rain-bus')
 await tap('[data-camera=walk]')
 await read('rain-walk')
 if(mode!=='short'){
   await tap('.cityClock');await el('input[type=time]').fill('19:52');await p.keyboard.press('Escape')
   await tap('[data-camera=ferry]')
   await read('rain-boat')
 }
 assert.deepEqual(errors,[]);assert.deepEqual(external,[])
 fs.writeFileSync(path.join(root,'.work',tag+'.json'),JSON.stringify(report,null,2)+'\n')
 console.log('PASS',report.gpu)
}finally{await context.close()}
