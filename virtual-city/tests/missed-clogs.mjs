/** Run after missed_clogs.py --demo. The local viewer needs no web server. */
import {launch,root} from './browser.mjs'
import {pathToFileURL} from 'node:url'
import path from 'node:path'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
const file=path.join(root,'.work','TIDE-missed-clogs.html')
const snapshot=JSON.parse(readFileSync(new URL('../experiments/missed-clogs.json',import.meta.url),'utf8'))
const {context,page,errors,external}=await launch(1350,990,{hasTouch:true})
try {
 await context.setOffline(true)
 await page.goto(pathToFileURL(file).href)
 await page.locator('#stats b').first().waitFor({timeout:10000})
 const aggregate=await page.locator('#data').evaluate(node=>JSON.parse(node.textContent).counts)
 assert.deepEqual(aggregate,snapshot.loads)
 const score=await page.evaluate(()=>{
   const d=JSON.parse(document.getElementById('data').textContent)
   let n=0
   for(const [k,loadName] of d.loads.entries())for(const [j,ruleName] of d.rules.entries()){
     const stats=[0,0,0,0]
     for(const i of d.plan.keys()){
       const m=d.missed[i]
       const t=d.seconds[i][j], base=d.seconds[i][0]
       if(t[m]!==-1||Math.max(...t)>d.finish[i]||t.some((v,z)=>v>base[z]))throw Error('clock error')
       const [v,w]=[d.spill[i][k][j],d.spill[i][k][0]]
       const peak=d.peakMm[i][k][j]-d.peakMm[i][k][0]
       if(v.length!==12||!v.every(Number.isFinite)||!Number.isFinite(peak))throw Error('missing output')
       const delta=v.map((x,z)=>x-w[z])
       if(Math.max(...delta)>=.01)stats[0]++
       if(delta.reduce((x,y)=>x+y,0)>1e-8)stats[1]++
       if(peak>1e-6)stats[2]++
       if(peak>=1)stats[3]++
       n++
     }
     const s=d.counts[loadName][ruleName]
     if([s.higherInlets,s.higherTotals,s.higherPeaks,s.higherByOneMm].some((value,i)=>value!==stats[i]))throw Error('counts differ')
   }
   return n
 })
 assert.equal(score,snapshot.omissions*Object.keys(snapshot.loads).length*Object.keys(snapshot.actions).length)
 const read=async id=>await page.locator('#'+id).innerText()
 assert.match(await read('metrics'),/224.01 mm/)
 await page.locator('#missingScan').tap()
 assert.match(await read('metrics'),/203.91 mm/)
 await page.locator('#shift').tap()
 assert.match(await read('metrics'),/277.11 mm/)
 assert.match(await read('effect'),/3.354/)
 await page.locator('#middle').tap()
 assert.match(await read('metrics'),/139.98 mm/)
 await page.locator('#largest').tap()
 let steps=0
 for (const [w,h] of [[1280,900],[375,820],[320,700]]){
  await page.setViewportSize({width:w,height:h})
  for(const zh of [false,true]){
   if(zh)await page.locator('#lang').tap()
   for(const load of [3,0,1,2]){
    await page.locator('#load').selectOption(String(load))
    for(const rule of ['missingScan','falseClear','path','outletsOnly']){
     await page.locator('#'+rule).tap()
     const ok=await page.evaluate(({rule,load,zh})=>{
       const d=window.replayTestData??=JSON.parse(document.getElementById('data').textContent)
       const i=Number(document.getElementById('pipe').value),j=d.rules.indexOf(rule)
       const peak=d.peakMm[i][load][j],total=d.spill[i][load][j].reduce((v,w)=>v+w,0)
       const metric=document.getElementById('metrics').innerText
       const row=d.counts[d.loads[load]][rule]
       const shown=[...document.querySelectorAll('#stats b')].map(b=>parseInt(b.textContent,10))
       return shown.join() === [row.higherTotals,row.higherInlets,row.higherByOneMm].join()&&
          document.documentElement.scrollWidth<=innerWidth&&document.documentElement.lang===(zh?'zh-Hant':'en')&&
          document.getElementById(rule).getAttribute('aria-pressed')==='true'&&metric.includes(peak.toFixed(2)+' mm')&&metric.includes(total.toFixed(3)+' m³')
     },{rule,zh,load})
     assert.ok(ok,[w,zh,load,rule].join('-'))
     steps++
    }
   }
   await page.locator('#plan').selectOption('23')
   const options=await page.locator('#pipe option').evaluateAll(els=>els.map(e=>e.value))
   assert.equal(options.length,6)
   for(const i of options){
     await page.locator('#pipe').selectOption(i)
     assert.equal(await page.locator('#pipe').inputValue(),i)
     steps++
   }
   await page.locator('#largest').tap()
   if(zh)await page.locator('#lang').tap()
  }
 }
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 console.log('PASS',score,'rule and load comparisons,',steps,'touch and selector checks, no browser errors or external requests')
}finally{await context.close()}
