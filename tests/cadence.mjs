/** Empty tab control. Never inject FPS updates, device emulation or page timers. */
import {launch,root} from './browser.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
const engines={chrome:'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',edge:'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe'}
const report={}
for(const [key,exe] of Object.entries(engines)){
 if(!fs.existsSync(exe))continue
 const {context,page,errors,external}=await launch(1440,900,{executablePath:exe})
 try{
   await page.goto('about:blank')
   const out=await page.evaluate(async()=>{
     const t=[]
     const start=performance.now()
     while(performance.now()-start<7400)t.push(await new Promise(r=>requestAnimationFrame(r)))
     const ms=t.at(-1)-t[0]
     const values=t.slice(1).map((v,i)=>v-t[i]).sort((a,b)=>a-b)
     const p=q=>+values[Math.floor(q*(values.length-1))].toFixed(2)
     return {ticks:t.length-1,ms,meanHz:+((t.length-1)*1000/ms).toFixed(2),p05:p(.05),p50:p(.5),p95:p(.95),p99:p(.99),
       visibility:document.visibilityState}
   })
   report[key]={version:context.browser()?.version(),...out}
   assert.deepEqual(errors,[]);assert.deepEqual(external,[])
   console.log(key,out.meanHz,'rAF/s',out.p50,'ms median')
 }finally{await context.close()}
}
assert(Object.keys(report).length)
fs.writeFileSync(path.join(root,'reports','empty-tabs.json'),JSON.stringify(report,null,2)+'\n')
