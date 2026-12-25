/** Can every site still be reached in a fully populated map? */
import {launch,origin,root} from './browser.mjs'
import {setRange} from './ui-steps.mjs'
import {textBounds} from './text-bounds.mjs'
import assert from 'node:assert/strict'
import path from 'node:path'
import fs from 'node:fs'
assert(process.env.BBX_TEST_URL)
const {context,page:p,errors,external,snap}=await launch(1440,900,{hasTouch:true})
const el=s=>p.locator(s).first()
const wait=ms=>p.waitForTimeout(ms)
const go=async key=>{await p.evaluate(()=>document.activeElement?.blur());await p.keyboard.press(key)}
const tap=async sel=>el(sel).tap()
const s=i=>i<13?'J'+('0'+i).slice(-2):i===13?'QA':'QB'
const d=i=>'D'+('0'+i).slice(-2)
const rows=[]
const states=[[1440,900],[1024,768],[844,390],[667,375],[568,320],[390,844],[320,568]]
async function viewport(width,height){
  await p.setViewportSize({width,height})
  await wait(250)
  await go('0')
  await wait(1960)
}
async function audit(label,selector,total,w,h){
  await viewport(w,h)
  const pins=p.locator(selector)
  const result=await pins.evaluateAll(list=>{
    const hidden=[],overlaps=[],labels=[]
    for(const e of list){
      const code=e.dataset.station||e.dataset.manhole
      const r=e.getBoundingClientRect()
      const x=(r.left+r.right)*.5,y=(r.top+r.bottom)*.5
      const receiver=document.elementFromPoint(x,y)
      if(!e.contains(receiver)||r.width===0||r.left<0||r.right>innerWidth||r.top<0||r.bottom>innerHeight)
         hidden.push([code,receiver?.closest('button')?.innerText.substring(0,16)??'-'])
      for(const b of labels){
        const dx=Math.min(r.right,b.r.right)-Math.max(r.left,b.r.left)
        const dy=Math.min(r.bottom,b.r.bottom)-Math.max(r.top,b.r.top)
        if(dx>2&&dy>2)overlaps.push([code,b.code])
      }
      labels.push({code,r})
    }
    const blocked=[]
    const bar=document.querySelector('.island').getBoundingClientRect()
    for(const dot of document.querySelectorAll('.pins .pinSpot .targetDot')){
      const r=dot.getBoundingClientRect(),b=dot.parentElement.querySelector('button')
      if(!r.width||r.top<0||r.bottom>innerHeight||r.left<0||r.right>innerWidth||
        (r.right>bar.left&&r.left<bar.right&&r.bottom>bar.top-2))
        blocked.push([b.dataset.station||b.dataset.manhole,r.y,bar.top])
    }
    return {count:labels.length,hidden,overlaps,blocked}
  })
  const content=await el('.island').evaluate(textBounds)
  const rec={label,w,h,...result,content}
  const ok=result.count===total&&!result.hidden.length&&!result.overlaps.length&&!result.blocked.length&&!content.length
  console.log(ok?'PASS':'CHECK',JSON.stringify(rec))
  rows.push({...rec,ok})
  await snap('density-'+label+'-'+w,p,70)
}
try{
  p.setDefaultTimeout(7000)
  await p.goto(origin)
  await el('.cityStart').waitFor({timeout:30000})
  await go('2')
  await wait(1710)
  await el('[data-phase=setup]').waitFor()
  for(let i=1;i<=14;i++){
    await tap('[data-station='+s(i)+']')
    assert.equal(await p.locator('[data-configured]').count(),i)
  }
  for(const [w,h] of states)await audit('supply','[data-station]',14,w,h)
  for(let i=14;i>=1;i--){
    const sel='[data-station='+s(i)+']'
    await tap(sel)
    assert.equal(await el(sel).getAttribute('aria-pressed'),'false')
    await tap(sel)
    assert.equal(await el(sel).getAttribute('aria-pressed'),'true')
  }
  // Close the seals using the UI. The comparison must keep all actual
  // sites reachable even when 14 repair notes would have overlapped.
  await tap('[data-job-action=start]')
  await el('[data-job-action=repair]').waitFor({timeout:80000})
  await tap('[data-job-action=repair]')
  await el('[data-phase=verified]').waitFor({timeout:24000})
  assert.equal(await p.locator('.pinSpot.truth').count(),14)
  const confirmation=await (await p.request.get(origin+'/api/state')).json()
  assert(confirmation.result.replay&&confirmation.result.truth.sites.length===14)
  assert.deepEqual(confirmation.result.verification.remaining,confirmation.result.truth.sites.filter(i=>!confirmation.result.verification.requested.includes(i)))
  for(const [w,h] of [[320,568],[568,320],[1440,900]])
    await audit('repair','.pinSpot.truth [data-station]',14,w,h)
  await tap('[data-job-action=restart]')
  await p.waitForFunction(()=>document.querySelector('main').dataset.view!=='compare')
  await viewport(1440,900)
  await go('3')
  await el('[data-mode=drains][data-phase=setup]').waitFor()
  await wait(2220)
  for(let i=1;i<=12;i++){
    await tap('[data-manhole='+d(i)+']')
    await el('[data-rain-centre]').selectOption(String(i-1))
    await setRange(p,'[data-rain]',180-i)
    await setRange(p,'[data-clog]',i%2?100:95)
    assert.equal(await p.locator('.drainPin[data-centre]').count(),i)
    assert.equal(await p.locator('.drainPin[data-configured]').count(),i)
  }
  for(const [w,h] of states)await audit('drains','[data-manhole]:not([data-manhole=OUT])',12,w,h)
  await tap('.language')
  await audit('english','[data-manhole]:not([data-manhole=OUT])',12,390,844)
  for(let i=12;i>=1;i--){
    await el('[data-rain-centre]').selectOption(String(i-1))
    assert.equal(await el('[data-rain]').inputValue(),String(180-i))
    await el('[data-clog-target]').selectOption(String(i-1))
    assert.equal(await el('[data-clog]').inputValue(),String(i%2?100:95))
  }
  await tap('[data-job-action=start]')
  await el('[data-phase=located]').waitFor({timeout:100000})
  const diagnosis=await (await p.request.get(origin+'/api/flood')).json()
  assert.equal(diagnosis.validation,null)
  assert.deepEqual(diagnosis.agent.points,Array.from({length:12},(_,i)=>i))
  assert.equal(await p.locator('[data-overview] [data-report]').count(),12)
  for(const [w,h] of states)await audit('district','[data-overview] [data-manhole]',12,w,h)
  if(await p.locator('main[data-surface-active=on]').count())await go('r')
  for(const [w,h] of [[320,568],[568,320],[1440,900]])
    await audit('risk','[data-manhole]:not([data-manhole=OUT])',12,w,h)
  await tap('[data-methods]')
  await tap('[data-option=mechanical]')
  await el('[data-phase=located]').waitFor({timeout:20000})
  await tap('[data-job-action=repair]')
  await el('[data-phase=verified]').waitFor({timeout:30000})
  const after=await (await p.request.get(origin+'/api/flood')).json()
  assert(after.validation.matched&&after.validation.cleared)
  assert.deepEqual(after.validation.clearedSites,diagnosis.agent.points)
  assert.deepEqual(errors,[])
  assert.deepEqual(external,[])
  assert(rows.every(r=>r.ok),JSON.stringify(rows.filter(r=>!r.ok)))
  fs.writeFileSync(path.join(root,'reports','map-density.json'),JSON.stringify({rows,errors,external,
     repaired:confirmation.result.truth.sites,cleared:after.validation.clearedSites},null,2)+'\n')
} catch(e){
  await snap('density-failure',p,300)
  throw e
} finally {await context.close()}
