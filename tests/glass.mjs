/** Verify the glass shaders on the actual city background across both languages. */
import {launch,origin,root} from './browser.mjs'
import {textBounds} from './text-bounds.mjs'
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'
const {context,page:p,errors,external,snap}=await launch(1440,900,{hasTouch:true})
const el=q=>p.locator(q).first()
const escape=()=>p.keyboard.press('Escape')
const wait=ms=>p.waitForTimeout(ms)
const log=[]
async function glass(){
  return p.locator('.harbourGlass').evaluateAll(list=>list.map(card=>{
    const r=card.getBoundingClientRect()
    const c=card.querySelector('canvas')
    const edge=getComputedStyle(card,':after')
    return {ready:card.hasAttribute('data-glass-ready'),canvas:c?[c.width,c.height]:null,
       glassColor:getComputedStyle(card).backgroundColor,bezel:edge.backgroundImage.includes('gradient'),
       rect:[r.x,r.y,r.width,r.height].map(Math.round)}
  }))
}
const save=async name=>{await p.mouse.move(1,1);await wait(410)
 await p.screenshot({path:path.join(root,'reports','gallery','glass-'+name+'.png')})}
try{
 p.setDefaultTimeout(20000)
 await p.goto(origin)
 await el('.cityStart').waitFor()
 for(const [w,h,i] of [[1440,900,1],[1440,900,2],[1440,900,3],[390,844,1],[320,568,3],[568,320,0],[1024,768,1]]){
  await p.setViewportSize({width:w,height:h})
  await wait(290)
  await el('.cityClock').tap()
  await p.locator('.dayChoices button').nth(i).tap()
  await escape()
  if(w===390||w===1024)await el('.language').tap()
  await wait(1310)
  const lang=await el('html').getAttribute('lang')
  assert.deepEqual(await p.locator('[data-dock]').evaluateAll(xs=>xs.map(x=>x.dataset.dock)),['supply','drains','city'])
  const a=await el('.launchItems').evaluate(textBounds)
  await save('dock-'+w+'-'+i)
  await el('[data-menu]').tap()
  await el('#moreMenu').waitFor()
  await save('menu-'+w+'-'+i)
  const b=await el('.sceneRows').evaluate(textBounds)
  const exposed=await glass()
  const row={w,h,i,lang,exposed,overflow:[...a,...b]}
  console.log(JSON.stringify(row))
  log.push(row)
  assert.equal(exposed.length,5)
  assert.equal(await p.locator('.sceneRows [data-flow]').count(),0)
  assert.equal(await p.locator('.sceneRows [data-motion]').count(),1)
  await p.touchscreen.tap(50,h/2)
  await el('#moreMenu').waitFor({state:'hidden'})
 }
 await p.setViewportSize({width:1440,height:900})
 await el('[data-menu]').click()
 await el('[data-motion]').click()
 assert.equal(await el('[data-motion]').getAttribute('aria-checked'),'false')
 await el('[data-motion]').click()
 await escape()
 await el('[data-dock=city]').click()
 await el('main.photoMode').waitFor()
 await escape()
 await el('.launchItems').waitFor()
 fs.writeFileSync(path.join(root,'reports','glass.json'),JSON.stringify({log,errors,external},null,2)+'\n')
 assert.deepEqual(errors,[]);assert.deepEqual(external,[])
 assert(log.every(r=>!r.overflow.length&&r.exposed.every(x=>x.ready&&x.bezel)))
 console.log('PASS three glass buttons and one transparent glass menu across lighting and touch sizes')
}catch(e){await snap('glass-error');throw e}finally{await context.close()}
