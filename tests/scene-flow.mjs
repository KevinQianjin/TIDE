/** End-to-end, both networks, with paired measurements, city reconstruction and a live street camera. */
import {launch,origin,root} from './browser.mjs'
import {setRange} from './ui-steps.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
const {context,page:p,errors,external,snap}=await launch(1440,900)
const el=q=>p.locator(q).first(),wait=ms=>p.waitForTimeout(ms)
const click=async q=>{await el(q).click();await p.mouse.move(0,0)}
const data=async k=>await(await p.request.get(origin+'/api/'+k)).json()
const actions=[],scenes=[]
p.on('request',r=>{if(r.method()==='POST')actions.push(r.postDataJSON())})
p.on('pageerror',e=>console.log('ERROR',e.message.slice(0,380)))
p.on('console',r=>{if(r.type()==='error')console.log('GL',r.text().slice(0,1200))})
p.setDefaultTimeout(33000)
const save=async(k,ms=80)=>{
 await wait(ms)
 await p.screenshot({path:path.join(root,'reports','gallery','route-'+k+'.png')})
}
async function run(kind){
 const water=kind==='supply',endpoint=water?'state':'flood'
 const begin=actions.length,frames=[]
 const shot=async(n,delay=80)=>{
   await el('main[data-shot='+n+']').waitFor({timeout:50000})
   const record=await el('main').evaluate(x=>[x.dataset.shot,x.dataset.surfaceActive,x.dataset.lens,x.dataset.scan])
   frames.push(record);console.log(kind,...record)
   await save(kind+'-'+n,delay)
 }
 await click('[data-dock='+kind+']')
 await el(water?'[data-load]':'[data-rain]:enabled').waitFor()
 await wait(2100)
 if(water){
   for(const [k,l] of [['J03',0],['J07',1],['J11',2]]){
     await click('[data-station='+k+']')
     await el('[data-severity]').selectOption(String(l))
   }
   for(const [t,l] of [[2,0],[6,1],[10,2]]){
     await el('[data-severity-target]').selectOption(String(t))
     assert.equal(await el('[data-severity]').inputValue(),String(l))
   }
   await el('[data-load]').selectOption('1.12')
 }else{
   await click('[data-manhole=D10]')
   await setRange(p,'[data-clog]',82)
   await setRange(p,'[data-rain]',140)
 }
 await save(kind+'-setup',350)
 assert.equal(actions.length,begin)
 await click('[data-job-action=start]')
 await shot('city',420)
 assert.equal(await p.locator('[data-incident],[data-meter-reading],[data-configured]').count(),0)
 await el('main[data-shot=sweep]').waitFor()
 await wait(780)
 await click('[data-job-action=pause]')
 await el('[data-phase=paused]').waitFor()
 await shot('sweep',170)
 const blank=await data(endpoint)
 assert.equal(water?blank.records.length:blank.agent.count,0)
 assert.equal(await p.locator('[data-pair]').count(),water?7:6)
 await click('[data-job-action=resume]')
 await el('main[data-shot=readings]').waitFor()
 await click('[data-job-action=pause]')
 await el('[data-phase=paused]').waitFor()
 await shot('readings',550)
 const first=await data(endpoint)
 const reads=await p.locator('[data-meter-reading]').evaluateAll(els=>els.map(e=>Number(e.dataset.meterReading)))
 assert.deepEqual(reads,water?first.records[0].district:first.agent.paired.map(row=>row[2]))
 assert.equal(await p.locator('[data-incident]').count(),0)
 await wait(2670)
 assert.equal(await el('main').getAttribute('data-shot'),'readings')
 assert.deepEqual(await p.locator('[data-meter-reading]').evaluateAll(els=>els.map(e=>Number(e.dataset.meterReading))),reads)
 assert.equal(actions.filter((a,i)=>i>=begin&&a.op==='inspect').length,1)
 await click('[data-job-action=resume]')
 await shot('network',930)
 await el('[data-phase=located]').waitFor({timeout:90000})
 await shot('result',2350)
 const locked=await data(endpoint)
 assert(!locked.result&&!locked.validation)
 const selected=el('.incidentWindow')
 console.log(kind,'focused',await selected.getAttribute('data-incident'),await selected.innerText())
 const ref=water?'J11':'D10'
 assert.equal(await selected.getAttribute('data-incident'),ref)
 let queue=null,discharge=null,longest=null,occupied=null,release=null
 if(water){
  assert.deepEqual(actions[begin].settings.levels,{J03:0,J07:1,J11:2})
  assert.equal(locked.summary.choice,'J03+J07+J11')
  assert(!('levels' in locked.config))
  assert.equal(await p.locator('[data-supply-report]').count(),3)
  const jet=Number(await selected.getAttribute('data-water-flow'))
  assert(jet>4.9)
  await el('[data-traffic=queued]').waitFor({timeout:16000})
  queue=Number(await el('[data-queue]').getAttribute('data-queue'))
  assert(queue>=1)
  await p.waitForFunction(()=>Number(document.querySelector('[data-queue]')?.dataset.queue)>=5,null,{timeout:19000})
  queue=Number(await el('[data-queue]').getAttribute('data-queue'))
  longest=Number(await el('[data-queue]').getAttribute('data-longest'))
  assert(longest>=2)
  await p.waitForFunction(()=>Number(document.querySelector('[data-queue]')?.dataset.waiting)>=8,null,{timeout:25000})
  occupied=Number(await el('[data-queue]').getAttribute('data-waiting'))
  longest=Number(await el('[data-queue]').getAttribute('data-longest'))
  queue=Number(await el('[data-queue]').getAttribute('data-queue'))
  assert(longest>=4&&queue>=occupied)
  assert.equal(await el('[data-queue]').getAttribute('data-drivers'),'48')
  assert.equal(await el('[data-queue]').getAttribute('data-closed'),'1')
  const small=(await el('.incidentViewport').boundingBox()).width
  await click('.expandStreet')
  await el('[data-enlarged]').waitFor()
  await save('traffic',820)
  assert((await el('.incidentViewport').boundingBox()).width>small*1.25)
  await click('[data-station=J03]')
  await el('[data-incident=J03]').waitFor()
  const low=Number(await selected.getAttribute('data-water-flow'))
  assert(low<jet&&low>0)
  await save('seep',670)
  await click('[data-next-incident]')
  await el('[data-incident=J07]').waitFor()
  const mid=Number(await selected.getAttribute('data-water-flow'))
  assert(mid>low&&mid<jet)
  discharge=[low,mid,jet]
  await save('spray',730)
  await click('[data-next-incident]')
  await p.keyboard.press('Escape')
  await el('[data-enlarged]').waitFor({state:'detached'})
 }else{
  await click('.expandStreet')
  await el('[data-enlarged]').waitFor()
  await click('[data-compare]')
  await setRange(p,'[data-forecast-time]',480)
  await save('untreated',1800)
  await setRange(p,'[data-forecast-time]',900)
  await save('untreated-high',1850)
  await click('.expandStreet')
  await click('[data-compare]')
 }
 assert.equal(actions.slice(begin+1).every(x=>x.op==='inspect'),true)
 assert.deepEqual(frames,[['city','on','off','off'],['sweep','off','on','on'],['readings','off','on','on'],['network','off','off','on'],['result','on','off','off']])
 await click('[data-job-action=repair]')
 await el('[data-phase=verified]').waitFor({timeout:30000})
 await save(kind+'-restored',1850)
 const restored=await data(endpoint)
 if(water){
   assert(restored.result.correct)
   assert.deepEqual(restored.result.truth.levels,{J03:0,J07:1,J11:2})
   assert.equal(Number(await selected.getAttribute('data-water-flow')),0)
   assert.equal(await el('[data-queue]').getAttribute('data-drivers'),'48')
   assert.equal(await el('[data-queue]').getAttribute('data-closed'),'0')
   await p.waitForFunction(()=>Number(document.querySelector('[data-queue]')?.dataset.departing)>0,null,{timeout:38000})
   release=Number(await el('[data-queue]').getAttribute('data-waiting'))
   assert(release<occupied)
   await click('.expandStreet')
   await save('reopen',1820)
   await click('.expandStreet')
 }else assert(restored.validation.cleared)
 assert.equal(actions.at(-1).op,'repair')
 scenes.push({kind,frames,reads,queue,longest,occupied,release,discharge,primary:ref,visits:actions.length-begin-2})
 await click('[data-home]')
}
try{
 await p.goto(origin)
 await el('.cityStart').waitFor()
 await run('supply')
 await run('drains')
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 fs.writeFileSync(path.join(root,'reports','scene-flow.json'),JSON.stringify({scenes,errors,external},null,2)+'\n')
 console.log('PASS real district values, ordered lens expansion, mixed leaks, traffic, receding water, recheck')
}catch(e){await snap('route-failure',p,190);console.log(errors.slice(0,3),String(await p.locator('body').innerText()).slice(-410));throw e}
finally{await context.close()}