/** Continuous footage of real interactions, meters and predictions. */
import assert from 'node:assert/strict'
import {setRange} from './ui-steps.mjs'
export async function serviceReel({p,wait,start,end,lang,flood,origin}){
 const el=s=>p.locator(s).first()
 const tap=async(s,ms=730)=>{await el(s).click();await p.mouse.move(1,1);await wait(ms)}
 const phase=name=>el('[data-phase='+name+']').waitFor({timeout:75000})
 const read=async endpoint=>await (await p.request.get(origin+'/api/'+endpoint)).json()
 const action=(name,ms=280)=>tap('[data-job-action='+name+']',ms)
 const key=async ch=>{await p.keyboard.press(ch);await wait(470)}
 const at=async sec=>{await setRange(p,'[data-forecast-time]',sec);await el('[data-offset="'+sec+'"]').waitFor()}
 const trace={}
 const ops=[]
 p.on('request',q=>{if(q.method()==='POST')ops.push(q.postDataJSON().op)})
 assert.equal(await el('html').getAttribute('lang'),lang)
 if(!flood){
   await start('water',[[1,'home'],[6,'marks'],[11,'probe']])
   await wait(2150)
   await tap('[data-dock=supply]',2200)
   for(const [id,l] of [['J03',0],['J07',1],['J11',2]]){
     await tap('[data-station='+id+']',510)
     await el('[data-severity]').selectOption(String(l))
     await wait(790)
   }
   await el('[data-load]').selectOption('1.12')
   await wait(1530)
   await action('start')
   await phase('checking')
   await el('main[data-shot=readings]').waitFor({timeout:30000})
   assert.equal(await p.locator('[data-meter-reading]').count(),7)
   await el('main[data-shot=network]').waitFor()
   await wait(370)
   await action('pause',1680)
   await action('resume')
   await phase('located')
   const locked=await read('state')
   assert(!locked.result&&!locked.config.site)
   await el('[data-incident=J11]').waitFor()
   await wait(3900)
   await tap('[data-station=J03]',2380)
   await el('[data-incident=J03]').waitFor()
   await tap('[data-next-incident]',2180)
   await el('[data-incident=J07]').waitFor()
   await tap('[data-next-incident]',2980)
   await el('[data-incident=J11]').waitFor()
   await action('repair')
   await phase('verified')
   const after=await read('state')
   assert(after.result.correct&&after.result.replay)
   await wait(2450)
   await tap('[data-before]',1850)
   await tap('[data-before]',860)
   await tap('[data-details]',2750)
   await key('Escape')
   await end()
   trace.water={levels:after.result.truth.levels,district:locked.records[0].district,probes:locked.records.map(r=>r.probe),readings:locked.records.map(r=>r.reading),choice:locked.summary.choice,check:after.result.verification}
   await tap('[data-home]',2130)
 }
 const rainStart=ops.length
 await start('rain',[[4,'storm'],[10,'trial'],[14,'control']])
 await wait(1210)
 await tap('[data-dock=drains]',2420)
 await el('[data-rain]:enabled').waitFor()
 if(flood){
   await setRange(p,'[data-rain]',140)
   await wait(840)
   await tap('[data-manhole=D10]')
   await setRange(p,'[data-clog]',82)
 }else for(const [k,v,r] of [[2,82,124],[7,73,95],[12,0,147]]){
   const id='D'+('0'+k).slice(-2)
   await el('[data-rain-centre]').selectOption(String(k-1))
   await setRange(p,'[data-rain]',r)
   await wait(650)
   if(v){
     await tap('[data-manhole='+id+']')
     await setRange(p,'[data-clog]',v)
     await wait(620)
   }
 }
 await wait(1870)
 await action('start',0)
 await el('[data-sector-check]').waitFor()
 const opening=await read('flood')
 assert.equal(opening.pending.kind,'district')
 assert.equal(opening.agent.count,0)
 await el('main[data-shot=readings]').waitFor({timeout:32000})
 assert.equal(await p.locator('[data-meter-reading]').count(),6)
 await el('[data-echo] canvas').waitFor()
 await phase('located')
 const plan=await read('flood')
 assert.equal(plan.selected,flood?'pump':'mechanical')
 assert.deepEqual(plan.agent.points,flood?[9]:[1,6])
 assert(plan.agent.history.some(r=>r.purpose==='control'))
 assert(!plan.validation)
 await wait(2950)
 await tap('[data-compare]',640)
 await at(0)
 await wait(1020)
 await tap('[data-forecast-play]',1800)
 await wait(2300)
 await at(900)
 await wait(1720)
 await tap('[data-manhole='+(flood?'D10':'D02')+']',3390)
 if(!flood)await tap('[data-next-site]',3400)
 await tap('[data-compare]',2780)
 await tap('[data-overview-back]',1970)
 await tap('[data-methods]',3670)
 await key('Escape')
 await wait(980)
 await action('repair')
 await phase('verified')
 const checked=await read('flood')
 const v=checked.validation
 assert(v.matched&&v.cleared&&v.recheck.length===12)
 assert(v.actual.peak<=v.untreated.peak)
 await wait(2350)
 await tap('[data-before]',1550)
 await tap('[data-before]',810)
 await at(900)
 await wait(2810)
 await tap('[data-details]',2450)
 await el('.probeTrail').scrollIntoViewIfNeeded()
 await wait(3210)
 await key('Escape')
 await wait(1900)
 await end()
 const line=scene=>scene.frames.map(({second,maxDepth})=>({second,depth:maxDepth}))
 trace.drain={paired:plan.agent.paired,ops:ops.slice(rainStart),opening:opening.pending.kind,history:plan.agent.history,choice:plan.selected,
  baseline:line(plan.comparison),preview:line(plan.scene),actual:line(checked.scene),confidence:plan.agent.confidence,
  points:plan.agent.points,peak:plan.forecast.options.find(o=>o.id===plan.selected).peak,validation:v}
 return trace
}
