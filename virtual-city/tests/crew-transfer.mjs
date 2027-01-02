/** Run after experiments/crew_transfer.py --demo. No server or internet needed. */
import {launch,root} from './browser.mjs'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import path from 'node:path'
import {pathToFileURL} from 'node:url'

const file=path.join(root,'.work','TIDE-crew-transfer.html')
const csv=readFileSync(new URL('../experiments/crew-transfer.csv',import.meta.url),'utf8').trim().split(/\r?\n/)
const fields=csv.shift().split(',')
const records=csv.map(line=>Object.fromEntries(line.split(',').map((s,i)=>[fields[i],s])))
const {context,page,errors,external}=await launch(1240,940,{hasTouch:true})
try{
 await context.setOffline(true)
 await page.goto(pathToFileURL(file).href)
 const el=id=>page.locator('#'+id)
 await page.locator('#paired tr').first().waitFor()
 const stats=await page.evaluate(records=>{
   const data=JSON.parse(document.getElementById('data').textContent)
   let alternatives=0
   for(const cases of Object.values(data.cases))for(const order of Object.values(cases)){
     if(order.outcomes.reduce((n,r)=>n+r.draws,0)!==data.repeats)throw Error('Missing alarm outcomes')
     for(const r of order.outcomes)for(const [k,lag] of data.lags.entries()){
       const report=lag+order.sites.length*data.seconds
       for(const [n,job] of order.jobs.entries()){
         const dest=r.direct[k][n],times=r.times[k][n+1],depot=r.times[k][0]
         if(times.length!==r.flags.length||times.some((s,j)=>s>depot[j]||s<=report))throw Error('Bad alarm schedule')
         if(dest>=0){
           if(report>=order.gates[job]||!r.flags.includes(dest))throw Error('Unavailable crew')
           const arrival=order.gates[job]+data.travel[job][dest]+data.setup[dest]
           if(times[r.flags.indexOf(dest)]!==arrival)throw Error('Bad travel time')
         }else if(times.some((s,j)=>s!==depot[j]))throw Error('Unexplained change')
         alternatives++
       }
     }
   }
   // Recompute each public aggregate from the individual selectable routes.
   for(const row of records){
     const k=data.lags.indexOf(+row.lagS)
     let count=0,faster=0,volume=0,peak=0,seconds=0,higher=0,deeper=0
     for(const o of Object.values(data.cases[row.load])){
       if(row.group!=='all'&&o.group!==row.group)continue
       const col=o.jobs.indexOf(o.carriers[row.carrier])+1
       if(!col)throw Error('Missing carrier')
       for(const r of o.outcomes){
         const dt=r.times[k][0].reduce((n,s,i)=>n+s-r.times[k][col][i],0)
         const dv=r.spill[k][col]-r.spill[k][0],dh=r.peak[k][col]-r.peak[k][0]
         if(dt>0)faster+=r.draws
         if(dv>1e-8)higher+=r.draws
         if(dh>1e-6)deeper+=r.draws
         count+=r.draws
         volume+=r.draws*dv
         peak+=r.draws*dh
         seconds+=r.draws*dt
       }
     }
     if(count!==+row.trials||faster!==+row.fasterTrials||higher!==+row.higherTotals||deeper!==+row.higherPeaks||
        Math.abs(volume/count-row.meanDeltaM3)>1e-6||Math.abs(peak/count-row.meanDeltaMm)>1e-6||
        Math.abs(seconds/count-row.meanJobSecondsSaved)>1e-6)throw Error(JSON.stringify(row))
   }
   return {alternatives,comparisons:records.length}
 },records)
 console.log('PASS offline schedules and paired results',stats)
 assert.equal(await el('policy').inputValue(),'lag60')
 assert.match(await el('journey').innerText(),/D11 → D10 · 130 s/)
 await page.locator('#map [data-crew="5"]').tap()
 assert.equal(await el('policy').inputValue(),'crew5')
 assert.match(await el('journey').innerText(),/Refill unused/)
 await page.keyboard.press('Enter')
 await page.locator('[data-delay="0"]').tap()
 assert.equal(await el('policy').inputValue(),'crew5')
 assert.match(await el('journey').innerText(),/D06 → D10 · 120 s/)
 await page.locator('[data-policy="lag60"][data-lag="60"]').tap()
 assert.equal(await el('late').getAttribute('aria-pressed'),'true')
 await el('pool').selectOption('all')
 assert.match(await el('summary').innerText(),/184,508 \/ 1,658,880/)
 await el('pool').selectOption('matching')
 await el('false').tap()
 assert.match(await el('caseNote').innerText(),/Unnecessary/)
 await el('double').tap()
 assert.equal(await page.locator('#paired tr').count(),4)
 await el('alarms').selectOption('0')
 assert.equal(await page.locator('#paired tr').count(),3)
 let views=0,cells=0
 for(const width of [1240,375,320]){
   await page.setViewportSize({width,height:900})
   for(const zh of [false,true]){
     if(zh)await el('lang').tap()
     for(const id of ['late','quick','false','double']){
       await el(id).tap()
       for(const lag of [0,30,60,120]){
         await page.locator('[data-delay="'+lag+'"]').tap()
         const ok=await page.evaluate(zh=>document.documentElement.lang===(zh?'zh-Hant':'en')&&
           document.documentElement.scrollWidth<=innerWidth&&
           document.querySelectorAll('#map [aria-pressed=true]').length===1&&
           document.querySelectorAll('#matrix [aria-pressed=true]').length===1&&
           ![...document.querySelectorAll('#matrix button')].some(b=>b.scrollWidth>b.clientWidth+1),zh)
         assert.ok(ok,[width,zh,id,lag].join(' '))
         views++
       }
     }
     if(zh)await el('lang').tap()
   }
 }
 for(const [group,key] of [['complete','23/-1'],['elsewhere','23/2'],['onRoute','250/9'],['all','251/9']]){
   await el('order').selectOption(key)
   await el('pool').selectOption(group==='all'?'all':'matching')
   for(const load of ['recorded','rainOnly','lossOnly','stress']){
     await el('load').selectOption(load)
     for(const metric of ['meanDeltaM3','meanDeltaMm','meanJobSecondsSaved']){
       await el('metric').selectOption(metric)
       const buttons=await page.locator('#matrix button').evaluateAll(list=>list.map(b=>[b.dataset.policy,b.dataset.lag,+b.textContent]))
       for(const [carrier,lag,value] of buttons){
         const ref=records.find(r=>r.group===group&&r.load===load&&r.carrier===carrier&&r.lagS===lag)
         assert.ok(Math.abs(value-(metric==='meanJobSecondsSaved'?1:-1)*ref[metric])<=.000501)
         cells++
       }
     }
   }
 }
 assert.equal(cells,3*records.length)
 const loading=readFileSync(new URL('../experiments/crew-loading.csv',import.meta.url),'utf8').trim().split(/\r?\n/).slice(1)
 const selected=await el('journey').innerText()
 let checked=0
 for(const seconds of new Set(loading.map(row=>row.split(',')[1]))){
   await page.locator('[data-cost="'+seconds+'"]').tap()
   assert.equal(await el('journey').innerText(),selected)
   for(const row of loading){
     const [group,delay,trials,volume,peak,higher]=row.split(',')
     if(delay!==seconds)continue
     const actual=await page.locator('[data-group="'+group+'"] td').allTextContents()
     const change=x=>(x>0?'+':'')+(+x).toFixed(3)
     assert.deepEqual(actual,[change(volume),change(peak),(100*higher/trials).toFixed(1)+'%'])
     checked++
   }
 }
 assert.equal(checked,loading.length)
 console.log('PASS',checked,'independent loading scenarios')
 // Recover each selective aggregate from the map's individual routes.
 // The carrier must be frozen across all storm and alarm outcomes.
 await page.evaluate(lines=>{
   const data=JSON.parse(document.getElementById('data').textContent)
   for(const line of lines){
     const [group,delay,total,,,,,orders,packed,faster,volume,peak,higher,deeper]=line.split(',')
     let n=0,loaded=0,count=0,early=0,dv=0,dp=0,up=0,deep=0
     for(const [key,o] of Object.entries(data.cases.stress)){
       if(group!=='all'&&o.group!==group)continue
       n++
       const j=o.selective[delay]
       for(const cases of Object.values(data.cases)){
         if(cases[key].selective[delay]!==j)throw Error('Changed carrier after seeing storm')
       }
       if(j!==null){
         if(!o.jobs.includes(j)||o.ready[j]+Number(delay)>o.gates[j])throw Error('Late opening')
         loaded++
       }
       const col=o.jobs.indexOf(j)+1
       for(const r of o.outcomes){
         count+=r.draws
         if(r.times[0][col].some((s,i)=>s<r.times[0][0][i]))early+=r.draws
         const v=r.spill[0][col]-r.spill[0][0],p=r.peak[0][col]-r.peak[0][0]
         dv+=v*r.draws
         dp+=p*r.draws
         if(v>1e-8)up+=r.draws
         if(p>1e-6)deep+=r.draws
       }
     }
     if(n!==+orders||loaded!==+packed||count!==+total||early!==+faster||up!==+higher||deep!==+deeper||
        Math.abs(dv/count-volume)>1e-6||Math.abs(dp/count-peak)>1e-6)throw Error(line)
   }
 },loading)
 await el('spare').tap()
 assert.equal(await el('policy').inputValue(),'wait10')
 assert.match(await el('dispatch').innerText(),/65 s.*10 s.*75 s.*90 s/)
 assert.match(await el('journey').innerText(),/D06 → D11 · 150 s/)
 assert.equal(await el('loadingMode').inputValue(),'selective')
 await el('policy').selectOption('wait30')
 assert.equal(await page.locator('[data-cost="30"]').getAttribute('aria-pressed'),'true')
 assert.match(await el('journey').innerText(),/No refill packed/)
 assert.equal(await page.locator('#map [aria-pressed=true]').count(),0)
 assert.deepEqual(await page.locator('#paired td:last-child').allTextContents(),['—','—','—'])
 for(const seconds of new Set(loading.map(row=>row.split(',')[1]))){
   await page.locator('[data-cost="'+seconds+'"]').tap()
   for(const row of loading){
     const [group,delay,total,,,,,orders,packed,faster,volume,peak,higher]=row.split(',')
     if(delay!==seconds)continue
     const actual=await page.locator('[data-group="'+group+'"] td').allTextContents()
     const change=x=>(x>0?'+':'')+(+x).toFixed(3)
     assert.deepEqual(actual,[change(volume),change(peak),(100*higher/total).toFixed(1)+'%'])
     if(group==='all'){
       const text=(await el('packed').innerText()).replaceAll(',','')
       assert.ok(text.includes(packed+' / '+orders)&&text.includes(faster+' / '+total))
     }
   }
 }
 for(const width of [320,375,1240]){
   await page.setViewportSize({width,height:900})
   for(const zh of [true,false]){
     await el('lang').tap()
     for(const delay of ['wait10','wait30']){
       await el('policy').selectOption(delay)
       assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
       assert.equal(await page.locator('#map [aria-pressed=true]').count(),delay==='wait10'?1:0)
       assert.equal(await page.locator('html').getAttribute('lang'),zh?'zh-Hant':'en')
       views++
     }
   }
 }
 console.log('PASS',loading.length,'selective scenarios against map outcomes')
 await page.goto('about:blank')
 await page.goto(pathToFileURL(file).href+'#spare')
 assert.equal(await el('spare').getAttribute('aria-pressed'),'true')
 assert.equal(await el('loadingMode').inputValue(),'selective')
 assert.match(await el('journey').innerText(),/D06 → D11 · 150 s/)
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 console.log('PASS',views,'rendered states,',cells,'displayed means, no errors or external requests')
}finally{await context.close()}
