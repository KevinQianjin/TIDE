/** Run after crew_rechecks.py --demo or use --limits after crew_limits.py --demo. */
import {launch,root} from './browser.mjs'
import {pathToFileURL} from 'node:url'
import path from 'node:path'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const limits=process.argv.includes('--limits')
const file=path.join(root,'.work',limits?'TIDE-crew-limits.html':'TIDE-rechecks.html')
const expected=JSON.parse(readFileSync(new URL('../experiments/crew-rechecks.json',import.meta.url),'utf8'))
const {context,page,errors,external}=await launch(1280,960,{hasTouch:true})
try{
 await context.setOffline(true)
 await page.goto(pathToFileURL(file).href)
 await page.locator('#values tr.active').waitFor()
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
         for(const indices of t.index??[Array.from(d.rules.keys())])for(const j of indices){
           if(t.spill[j].length!==12||!t.spill[j].every(Number.isFinite)||!Number.isFinite(t.peak[j]))throw Error('invalid metrics')
           if(t.seconds[j].some((s,i)=>s>=0&&t.seconds[indices[0]][i]<0&&!t.flags.includes(i)))throw Error('unrequested job')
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
 assert.equal(await el('constraints').isVisible(),limits)
 assert.equal(await el('staffed').isVisible(),limits)
 assert.match(await el('lines').innerText(),/55 → 100 s/)
 await page.locator('[data-rule="addOnly"]').tap()
 assert.equal(await el('focus').inputValue(),'addOnly')
 assert.match(await el('bill').innerText(),/6.8 \+ extra jet cost 2/)
 assert.match(await el('lines').innerText(),/New → 70 s/)
 assert.match(await page.locator('#values tr.active').innerText(),/173.249/)
 await el('reverse').tap()
 assert.match(await page.locator('#values tr.active').innerText(),/180.97/)
 if(limits){
   await el('staff').selectOption('reuse')
   assert.match(await el('lines').innerText(),/New → 125 s/)
   await el('focus').selectOption('overlap')
   assert.equal(await page.locator('.time').count(),3)
   assert.equal(await el('fallback').isVisible(),false)
   await el('staffed').tap()
   assert.equal(await el('staffed').getAttribute('aria-pressed'),'true')
   assert.equal(await el('staff').inputValue(),'onsite')
   assert.equal(await page.locator('.time').count(),1)
   assert.match(await el('lines').innerText(),/New → 125 s/)
   assert.match(await el('fallback').innerText(),/no crew/)
   assert.equal(await el('fallback').isVisible(),true)
   assert.match(await page.locator('#values tr.active').innerText(),/234.46/)
   await el('lag').selectOption('60')
   assert.equal(await el('staffed').getAttribute('aria-pressed'),'false')
   assert.equal(await el('fallback').isVisible(),false)
   await el('focus').selectOption('serial')
   assert.equal(await el('fallback').isVisible(),true)
   await el('focus').selectOption('overlap')
   assert.match(await el('arrival').innerText(),/Report at 70 s/)
   assert.match(await el('lines').innerText(),/New → 135 s/)
   assert.equal(await page.locator('.time').count(),1)
   await page.locator('[data-lag="120"]').tap()
   assert.equal(await el('lag').inputValue(),'120')
   // Check the displayed averages against the independently calculated CSV.
   const csv=readFileSync(new URL('../experiments/crew-limits.csv',import.meta.url),'utf8').trim().split(/\r?\n/)
   const fields=csv.shift().split(',')
   const records=csv.map(line=>Object.fromEntries(line.split(',').map((value,i)=>[fields[i],value])))
   let checked=0
   for(const [group,order] of [['complete','23/-1'],['elsewhere','23/2'],['onRoute','250/9']]){
     await el('order').selectOption(order)
     for(const load of Object.keys(expected.loads))for(const staff of ['reuse','reserve','onsite']){
       await el('load').selectOption(load)
       await el('staff').selectOption(staff)
       assert.equal(await el('fallbackCount').isVisible(),staff==='onsite')
       if(staff==='onsite')for(const lag of ['0','30','60','120']){
         await el('lag').selectOption(lag)
         const expectedRow=rule=>records.find(r=>r.load===load&&r.crews===staff&&r.group===group&&r.reportLagS===lag&&r.rule===rule)
         const serial=expectedRow('serial'),overlap=expectedRow('overlap')
         const numbers=(await el('fallbackCount').innerText()).replaceAll(',','').match(/\d+/g)
         assert.deepEqual(numbers,[lag,serial.fallbackTrials,serial.trials,overlap.fallbackTrials])
       }
       const cells=await page.locator('#sensitivity tr').evaluateAll(rows=>rows.flatMap(row=>
         [...row.querySelectorAll('td')].map((td,j)=>({lag:row.querySelector('button').dataset.lag,
           rule:['overlap','addOnly'][j],...td.dataset}))))
       for(const cell of cells){
         const s=records.find(r=>r.load===load&&r.crews===staff&&r.group===group&&r.reportLagS===cell.lag&&r.rule===cell.rule)
         assert.ok(Math.abs(Number(s.meanDeltaMm)-Number(cell.peak))<1e-6)
         assert.ok(Math.abs(Number(s.meanDeltaM3)-Number(cell.spill))<1e-6)
         checked++
       }
     }
   }
   assert.equal(checked,records.filter(r=>['overlap','addOnly'].includes(r.rule)).length)
   console.log('PASS',checked,'paired means against CSV')
 }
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
         if(limits){
           const index=Object.keys(expected.loads).indexOf(load)
           await el('lag').selectOption(String([0,30,60,120][index]))
           await el('staff').selectOption(width===320?'onsite':zh?'reuse':'reserve')
         }
         for(const focus of ['together','delayOnly','serial','overlap','addOnly']){
           await el('focus').selectOption(focus)
           const ok=await page.evaluate(({zh,focus,load})=>{
             const d=window.replayData,key=document.getElementById('order').value
             const t=[...d.cases[load][key].outcomes].sort((a,b)=>b.count-a.count).at(-1)
             const lag=Number(document.getElementById('lag').value)
             const staff=document.getElementById('staff').value
             const setting=d.settings?.findIndex(([s,p])=>s===lag&&p===staff)
             const indices=t.index?t.index[setting]:Array.from(d.rules.keys())
             const j=indices[d.rules.indexOf(focus)],text=document.querySelector('tr.active').innerText
             const changed=t.seconds[j].filter((v,i)=>v!==t.seconds[indices[0]][i]).length
             if(document.getElementById('fallback').hidden===Boolean(t.fallback?.[setting].includes(focus)))return false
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
 if(limits){
   await page.goto('about:blank')
   await page.goto(pathToFileURL(file).href+'#staffed')
   await el('fallback').waitFor()
   assert.equal(await el('staffed').getAttribute('aria-pressed'),'true')
 }
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 console.log('PASS',count,'schedule results,',states,'rendered states, no errors or external requests')
}finally{await context.close()}
