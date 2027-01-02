/** Run after crew_rechecks.py --demo. Check the offline timeline and repeated alarms. */
import {launch,root} from './browser.mjs'
import {pathToFileURL} from 'node:url'
import path from 'node:path'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const file=path.join(root,'.work','TIDE-rechecks.html')
const expected=JSON.parse(readFileSync(new URL('../experiments/crew-rechecks.json',import.meta.url),'utf8'))
const {context,page,errors,external}=await launch(1280,960,{hasTouch:true})
try{
 await context.setOffline(true)
 await page.goto(pathToFileURL(file).href)
 await page.locator('tr.active').waitFor()
 const count=await page.evaluate(ref=>{
   const d=JSON.parse(document.getElementById('data').textContent)
   window.replayData=d
   let n=0
   for(const [load,cases] of Object.entries(d.cases)){
     const totals={complete:0,onRoute:0,elsewhere:0},recovered={...totals},unnecessary={...totals}
     if(Object.keys(cases).length!==ref.orders)throw Error('missing orders')
     for(const [key,v] of Object.entries(cases)){
       const site=Number(key.split('/')[1])
       const group=site<0?'complete':v.checks.includes(site)?'onRoute':'elsewhere'
       if(v.outcomes.reduce((s,t)=>s+t.count,0)!==ref.inputs.repeats)throw Error('missing draws')
       for(const t of v.outcomes){
         if(t.flags.some(i=>!v.checks.includes(i)))throw Error('unpaid reading')
         totals[group]+=t.count
         if(t.flags.includes(site))recovered[group]+=t.count
         unnecessary[group]+=t.flags.filter(i=>i!==site).length*t.count
         for(const j of d.rules.keys()){
           if(t.spill[j].length!==12||!t.spill[j].every(Number.isFinite)||!Number.isFinite(t.peak[j]))throw Error('invalid metrics')
           if(t.seconds[j].some((s,i)=>s>=0&&t.seconds[0][i]<0&&!t.flags.includes(i)))throw Error('unrequested job')
           n++
         }
       }
     }
     for(const group in totals){
       const v=ref.loads[load][group]
       if(totals[group]!==v.trials||recovered[group]!==v.recovered||unnecessary[group]!==v.unnecessaryJobs)throw Error('counts drift')
     }
   }
   return n
 },expected)
 const el=id=>page.locator('#'+id)
 assert.match(await el('lines').innerText(),/55 → 100 s/)
 await page.locator('[data-rule="addOnly"]').tap()
 assert.equal(await el('focus').inputValue(),'addOnly')
 assert.match(await el('bill').innerText(),/6.8 \+ extra jet cost 2/)
 assert.match(await el('lines').innerText(),/New → 70 s/)
 assert.match(await page.locator('tr.active').innerText(),/173.249/)
 await el('reverse').tap()
 assert.match(await page.locator('tr.active').innerText(),/180.97/)
 await el('shift').tap()
 let states=0
 for(const width of [1280,375,320]){
   await page.setViewportSize({width,height:920})
   for(const zh of [false,true]){
     if(zh)await el('lang').tap()
     for(const id of ['shift','reverse','outlet','clear']){
       await el(id).tap()
       for(const load of Object.keys(expected.loads)){
         await el('load').selectOption(load)
         const n=await page.locator('#outcome option').count()
         await el('outcome').selectOption(String(n-1))
         for(const focus of ['together','delayOnly','serial','overlap','addOnly']){
           await el('focus').selectOption(focus)
           const ok=await page.evaluate(({zh,focus,load})=>{
             const d=window.replayData,key=document.getElementById('order').value
             const t=[...d.cases[load][key].outcomes].sort((a,b)=>b.count-a.count).at(-1)
             const j=d.rules.indexOf(focus),text=document.querySelector('tr.active').innerText
             const changed=t.seconds[j].filter((v,i)=>v!==t.seconds[0][i]).length
             return document.documentElement.scrollWidth<=innerWidth&&document.documentElement.lang===(zh?'zh-Hant':'en')&&
               document.querySelectorAll('.time').length===changed&&text.includes(t.peak[j].toFixed(2))&&
               text.includes(t.spill[j].reduce((a,b)=>a+b,0).toFixed(3))
           },{zh,focus,load})
           assert.ok(ok,[width,id,load,focus,zh].join(' '))
           states++
         }
       }
     }
     await el('order').selectOption('126/8')
     await el('shift').tap()
     if(zh)await el('lang').tap()
   }
 }
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 console.log('PASS',count,'schedule results,',states,'rendered states, no errors or external requests')
}finally{await context.close()}
