/** Perform the identical user gestures on both networks. Only the physical
 * settings, measurement count and optional drainage timeline may differ. */
import {launch,origin,root} from './browser.mjs'
import {setRange,space} from './ui-steps.mjs'
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'
const {context,page:p,errors,external,snap}=await launch(1280,800,{hasTouch:true})
const el=q=>p.locator(q).first(),tap=q=>el(q).tap()
const wait=ms=>p.waitForTimeout(ms)
const requests=[],result={}
p.on('request',r=>{if(r.method()==='POST')requests.push(r.postDataJSON())})
const entry=async kind=>{
 await tap('[data-dock='+kind+']')
 await el('[data-mode='+kind+']').waitFor()
}
async function run(kind){
 const water=kind==='supply',before=requests.length
 const site=k=>'[data-'+(water?'station=J':'manhole=D')+k+']'
 const phase=async (step,action)=>{
   const target=el('[data-mode='+kind+'][data-phase='+step+'] [data-job-action='+action+']')
   await target.waitFor({timeout:98000})
   assert.equal(await p.locator('[data-job-action]').count(),1)
   assert.equal(await p.locator('[data-home]').count(),1)
   assert.equal(await p.locator('[data-dock]').count(),0)
   return [step,action]
 }
 const flow=[]
 await entry(kind)
 await el(water?'[data-load]:enabled':'[data-rain]:enabled').waitFor()
 flow.push(await phase('setup','start'))
 assert(await el('[data-job-action]').isDisabled())
 await wait(1900)
 if(water){
   await el('[data-severity]').selectOption('1')
   await el('[data-load]').selectOption('1.12')
 }else{
   await setRange(p,'[data-clog]',82)
   await setRange(p,'[data-rain]',124)
   assert.equal(await p.locator('[data-configured]').count(),0)
 }
 const pin=async k=>{await tap(site(k));await wait(100)}
 await pin('02');await pin('07')
 assert.equal(await p.locator('[data-configured]').count(),2)
 assert.equal(await el(site('02')).getAttribute('aria-pressed'),'true')
 await pin('02')
 assert.equal(await el(site('02')).getAttribute('aria-pressed'),'false')
 assert.equal(await p.locator('[data-configured]').count(),1)
 await pin('02')
 if(water){
   await el('[data-severity-target]').selectOption('14')
   await el('[data-severity]').selectOption('2')
   for(const k of ['1','6']){
     await el('[data-severity-target]').selectOption(k)
     assert.equal(await el('[data-severity]').inputValue(),'2')
   }
   await el('[data-severity]').selectOption('0')
   await el('[data-severity-target]').selectOption('1')
   assert.equal(await el('[data-severity]').inputValue(),'2')
   await el('[data-severity-target]').selectOption('14')
   assert.equal(await el('[data-severity]').inputValue(),'mixed')
 }else{
   await el('[data-clog-target]').selectOption('12')
   await setRange(p,'[data-clog]',87)
   for(const k of ['1','6']){
     await el('[data-clog-target]').selectOption(k)
     assert.equal(await el('[data-clog]').inputValue(),'87')
   }
   await setRange(p,'[data-clog]',73)
   await el('[data-clog-target]').selectOption('1')
   assert.equal(await el('[data-clog]').inputValue(),'87')
 }
 assert.equal(requests.length,before)
 await space(p)
 flow.push(await phase('checking','pause'))
 await space(p)
 flow.push(await phase('paused','resume'))
 const paused=requests.length
 assert.equal(await p.locator('[data-configured],[data-load],[data-rain],[data-severity],[data-clog]').count(),0)
 await tap('.language')
 await wait(2300)
 assert.equal(requests.length,paused)
 await tap('[data-home]')
 await el('.cityStart').waitFor()
 await entry(kind)
 await phase('paused','resume')
 await tap('[data-job-action=resume]')
 flow.push(await phase('checking','pause'))
 flow.push(await phase('located','repair'))
 assert.equal(await el('main').getAttribute('data-surface-active'),'on')
 assert.equal(await p.locator('[data-missed],[data-verified],[data-repair-check],[data-before]').count(),0)
 const located=requests.length
 await wait(2500)
 assert.equal(requests.length,located)
 if(!water){
   assert.equal(await el('[data-offset]').getAttribute('data-offset'),'0')
   assert.equal(await p.locator('[data-report]').count(),2)
   await tap(site('02'))
   await el('[data-street-focus=D02]').waitFor()
   await tap('[data-next-site]')
   await el('[data-street-focus=D07]').waitFor()
   await tap('[data-overview-back]')
   await el('[data-overview]').waitFor()
   await tap('[data-switch-ground]')
   await el('main[data-surface-active=off]').waitFor()
 }
 await tap('[data-details]')
 await el('dialog[open]').waitFor()
 await tap('[data-close]')
 await wait(400)
 assert.equal(requests.length,located)
 await tap('[data-job-action=repair]')
 flow.push(await phase('verified','restart'))
 assert.equal(await el('main').getAttribute('data-surface-active'),'on')
 await tap('[data-before]')
 assert.equal(await p.locator('[data-missed]').count(),2)
 await tap('[data-before]')
 assert.equal(await p.locator('[data-missed]').count(),0)
 await tap('[data-job-action=restart]')
 flow.push(await phase('setup','start'))
 assert.equal(await p.locator('[data-configured]').count(),0)
 assert(await el('[data-job-action]').isDisabled())
 const sent=requests.slice(before)
 assert.equal(sent[0].op,kind)
 if(water)assert.deepEqual(sent[0].settings.levels,{J02:2,J07:0})
 assert.equal(sent.at(-1).op,'repair')
 assert(sent.length>3&&sent.slice(1,-1).every(r=>r.op==='inspect'))
 for(const r of sent.slice(1)){
   assert.deepEqual(Object.keys(r).sort(),water?['expected','op']:['episode','expected','op'])
 }
 result[kind]={flow,ops:sent.map(r=>r.op),checks:sent.length-2}
 await tap('[data-home]')
 await el('.cityStart').waitFor()
 console.log('PASS identical start, toggle, interruption, location, confirmation, before / after and restart',kind)
}
try{
 p.setDefaultTimeout(44000)
 await p.goto(origin)
 await run('supply')
 await run('drains')
 assert.deepEqual(result.supply.flow,result.drains.flow)
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 fs.writeFileSync(path.join(root,'reports','parity.json'),JSON.stringify({...result,errors,external},null,2)+'\n')
}catch(e){
 await snap('parity-failure',p,200)
 console.log((await el('body').innerText()).slice(-350))
 throw e
}finally{await context.close()}
