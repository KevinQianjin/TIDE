import {setRange} from './ui-steps.mjs'
import {launch,origin,root} from './browser.mjs'
import assert from 'node:assert/strict'
import path from 'node:path'
import fs from 'node:fs'
const capacity=process.argv.includes('--capacity')
const edge=process.argv.includes('--edge')
const {context,page:p,snap,errors,external}=await launch(1440,900,{independentClock:capacity,...(edge?{executablePath:'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe'}:{})})
p.setDefaultTimeout(40000)
const el=s=>p.locator(s).first()
const click=async s=>el(s).click()
const wait=ms=>p.waitForTimeout(ms)
const report={clock:capacity?'Vsync and frame rate limit disabled in isolated browser only. Application limits retained. Measures draw throughput, not screen refresh.':'Default browser clock',engine:edge?'Edge':'Chrome',sampling:"Main Three.js render loop after warm-up, not encoded video. FPS is total draws / elapsed seconds. Independent rAF intervals reflect frame opportunities in this tab.",viewport:[1440,900],browser:context.browser()?.version(),profiles:{}}
async function profile(label,duration=15500){
  await wait(4200)
  await p.evaluate(()=>{window.measure=[];window.times=[]})
  await wait(duration)
  const data=await p.evaluate(()=>window.measure.slice(1))
  const raf=await p.evaluate(()=>{
    const t=window.times,ms=t.at(-1)-t[0]
    const gaps=t.slice(1).map((x,i)=>x-t[i]).sort((a,b)=>a-b)
    const quant=q=>+gaps[Math.floor(q*gaps.length)].toFixed(2)
    return {events:t.length-1,ms,meanHz:+((t.length-1)*1000/ms).toFixed(2),p05:quant(.05),p50:quant(.5),p95:quant(.95),p99:quant(.99),visibility:document.visibilityState}
  })
  const seconds=data.reduce((s,a)=>s+a.ms,0)/1000
  const frames=data.reduce((s,a)=>s+a.frames,0)
  assert(frames>0&&seconds>1,JSON.stringify(data))
  const ratings=data.map(item=>item.frames*1000/item.ms)
  const out={fps:+(frames/seconds).toFixed(2),range:[Math.min(...ratings),Math.max(...ratings)].map(n=>+n.toFixed(2)),seconds,frames,raf,samples:data}
  console.log(label,out.fps,'fps',out.range,'ratio',data.at(-1).quality,'rAF',raf.meanHz,raf.p50,'ms')
  report.profiles[label]=out
  if(process.argv.includes('--snapshots'))await snap('perf-'+label,p,120)
}
try{
  await p.goto(origin,{waitUntil:'domcontentloaded'})
  await el('.cityStart').waitFor()
  report.renderer=await p.evaluate(()=>{
    const c=document.querySelector('canvas.city'),gl=c.getContext('webgl2')
    const gpu=gl.getExtension('WEBGL_debug_renderer_info')
    c.dataset.profile='yes'
    window.times=[]
    const time=t=>{window.times.push(t);requestAnimationFrame(time)}
    requestAnimationFrame(time)
    window.measure=[]
    c.addEventListener('bbx-frame-rate',e=>window.measure.push(e.detail))
    return gpu?gl.getParameter(gpu.UNMASKED_RENDERER_WEBGL):'WebGL2'
  })
  console.log(report.renderer)
  await profile('city')
  await p.keyboard.press('3')
  await el('[data-phase=setup] [data-rain]:enabled').waitFor()
  await wait(2120)
  await click('[data-manhole=D10]')
  await setRange(p,'[data-rain]',140)
  await setRange(p,'[data-clog]',82)
  await profile('scan')
  await click('[data-job-action=start]')
  await el('[data-phase=located]').waitFor({timeout:95000})
  await click('[data-compare]')
  await setRange(p,'[data-forecast-time]',900)
  await profile('overview')
  await click('[data-manhole=D10]')
  await el('[data-street-focus=D10]').waitFor()
  await profile('street')
  await setRange(p,'[data-forecast-time]',0)
  await click('[data-forecast-play]')
  await profile('play',13200)
  await click('[data-switch-ground]')
  await setRange(p,'[data-forecast-time]',900)
  await profile('network')
  await click('[data-compare]')
  await click('[data-job-action=repair]')
  await el('[data-phase=verified]').waitFor()
  await click('[data-job-action=restart]')
  await el('[data-rain]:enabled').waitFor()
  await wait(2050)
  for(const [site,rain,loss] of [[1,124,82],[6,95,73],[11,147,0]]){
    await el('[data-rain-centre]').selectOption(String(site))
    await setRange(p,'[data-rain]',rain)

   if(loss){await click('[data-manhole=D'+String(site+1).padStart(2,'0')+']');await setRange(p,'[data-clog]',loss)}
  }
  assert.equal(await p.locator('.drainPin[data-centre=true]').count(),3)
  await profile('rainCells')
  await p.evaluate(()=>document.activeElement?.blur())
  await p.keyboard.press('2')
  await el('.quickPanel').waitFor()
  await profile('supply')
  for(const [site,size] of [['J03',0],['J07',1],['J11',2]]){
    await click('[data-station='+site+']')
    await el('[data-severity]').selectOption(String(size))
  }
  await el('[data-load]').selectOption('1.12')
  await click('[data-job-action=start]')
  await el('[data-phase=located]').waitFor({timeout:60000})
  await el('[data-incident=J11]').waitFor()
  await profile('leak')
  assert(report.profiles.leak.samples.some(s=>s.traffic?.closed>0&&s.traffic?.drivers>24))
  assert(Number(await el('[data-queue]').getAttribute('data-queue'))>1)
  const rates=Object.values(report.profiles).map(x=>x.fps)
  report.slowest=Math.min(...rates)
  report.average=+(Object.values(report.profiles).reduce((n,x)=>n+x.frames,0)/Object.values(report.profiles).reduce((n,x)=>n+x.seconds,0)).toFixed(2)
  report.everyProfileAt30=report.slowest>=30
  assert.equal(errors.length,0,errors.join('\\n'))
  assert.deepEqual(external,[])
  console.log('Checks',report.profiles.street.samples.at(-1).traffic)
  fs.writeFileSync(path.join(root,'reports',capacity?'frames-capacity.json':process.argv.includes('--stress')?'flood-frames-stress.json':edge?'flood-frames-edge.json':'flood-frames.json'),JSON.stringify(report,null,2)+'\n')
}finally{await context.close()}