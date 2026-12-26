/** Withhold a real HTTP response after the measurement is charged. A pause
 * or background event may finish this visit, never authorize the next one. */
import {launch,origin,root} from './browser.mjs'
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'
assert(process.env.BBX_TEST_URL)
const {context,page:p,errors,external,snap}=await launch()
p.setDefaultTimeout(35000)
const el=q=>p.locator(q).first()
const click=q=>el(q).click()
const wait=ms=>p.waitForTimeout(ms)
const action=k=>click('[data-job-action='+k+']')
const read=async kind=>await(await p.request.get(origin+'/api/'+(kind==='supply'?'state':'flood'))).json()
const entries=(k,s)=>k==='supply'?s.records:s.agent.history
const calls=[],proof=[]
const release=[]
async function interrupt(kind,which){
 const endpoint=origin+'/api/'+(kind==='supply'?'op':'flood')
 const pending=Promise.withResolvers(),finish=Promise.withResolvers()
 release.push(finish.resolve)
 let seen=0
 const gate=async route=>{
   const q=route.request()
   if(q.method()!=='POST')return route.fallback()
   const op=q.postDataJSON().op
   calls.push(kind+':'+op)
   if(op!=='inspect'||++seen!==1)return route.fallback()
   const answer=await route.fetch()
   assert(answer.ok())
   pending.resolve(await answer.json())
   await finish.promise
   await route.fulfill({response:answer})
 }
 await p.route(endpoint,gate)
 await action('start')
 await el('[data-running=yes]').waitFor()
 const first=await Promise.race([pending.promise,wait(42000).then(()=>null)])
 assert(first&&entries(kind,first).length===1)
 if(which==='button')await action('pause')
 else await p.evaluate(()=>window.dispatchEvent(new Event('pagehide')))
 await el('[data-running=no]').waitFor()
 finish.resolve()
 await el('[data-job-action=resume]:enabled').waitFor()
 await wait(3210)
 assert.equal(seen,1)
 const stopped=await read(kind)
 assert.deepEqual(stopped,first)
 await click('[data-home]')
 await el('.cityStart').waitFor()
 await wait(570)
 await click('[data-dock='+kind+']')
 await el('[data-job-action=resume]').waitFor()
 assert.deepEqual(await read(kind),first)
 await action('resume')
 await el('[data-running=yes]').waitFor()
 await el('[data-phase=located]').waitFor({timeout:95000})
 const later=await read(kind)
 assert.equal(later.episode,first.episode)
 assert.deepEqual(entries(kind,later)[0],entries(kind,first)[0])
 assert.equal(entries(kind,later).length,seen)
 assert(seen>=2)
 assert(!later.result&&!later.validation)
 await p.unroute(endpoint,gate)
 await click('[data-home]')
 await el('.cityStart').waitFor()
 proof.push({kind,which,visits:seen,paused:entries(kind,stopped).length,restored:true,sameFirstReading:true})
 console.log('PASS',kind,which,'in-flight pause and resume without a duplicate or an automatic repair')
}
try{
 await p.goto(origin)
 await click('[data-dock=supply]')
 await wait(1990)
 await click('[data-station=J03]')
 await click('[data-station=J11]')
 await interrupt('supply','button')
 await click('[data-dock=drains]')
 await el('[data-rain]:enabled').waitFor()
 await wait(2020)
 await click('[data-manhole=D10]')
 await interrupt('drains','pagehide')
 assert.deepEqual(errors,[]);assert.deepEqual(external,[])
 fs.writeFileSync(path.join(root,'reports','pause.json'),JSON.stringify({proof,calls,errors,external},null,2)+'\n')
}catch(e){await snap('pause-error',p,100);throw e}finally{
 for(const done of release)done()
 await context.close()
}
