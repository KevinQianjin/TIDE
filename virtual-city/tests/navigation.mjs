/** Home, utilities, one entry per task, common material, keyboard and touch. */
import {launch,origin,root} from './browser.mjs'
import {textBounds} from './text-bounds.mjs'
import path from 'node:path'
import fs from 'node:fs'
import assert from 'node:assert/strict'
const {context,page:p,snap,errors,external}=await launch(1440,900,{hasTouch:true})
const el=q=>p.locator(q).first()
const click=q=>el(q).tap()
const wait=ms=>p.waitForTimeout(ms)
const key=async v=>{await p.evaluate(()=>document.activeElement?.blur());await p.keyboard.press(v)}
const report={scenes:[],faces:[]}
const posts=[]
p.on('request',r=>{if(r.method()==='POST')posts.push(r.url())})
async function face(selector){
 const node=el(selector)
 await node.waitFor()
 await el(selector+'[data-glass-ready]').waitFor()
 await wait(550)
 const value=await node.evaluate(e=>{
   const s=getComputedStyle(e)
   return {ready:e.hasAttribute('data-glass-ready'),color:s.color,tint:s.getPropertyValue('--glass-card-tint').trim(),
     blur:s.getPropertyValue('--glass-card-blur').trim(),edge:getComputedStyle(e,':after').backgroundImage,
     shadow:s.boxShadow,overlay:getComputedStyle(e,':before').backgroundImage}
 })
 assert(value.ready)
 assert.equal(value.color,'rgb(255, 255, 255)')
 if(report.faces.length)assert.deepEqual(value,report.faces[0].value,selector)
 report.faces.push({selector,value})
}
async function scene(scene,lang){
 await el('[data-route='+scene+']').waitFor()
 const controls=await p.locator('.utilityGroup button,.launchItems button,.island button').evaluateAll(list=>
    list.filter(e=>e.getBoundingClientRect().width>0).map(e=>e.getAttribute('aria-label')||e.innerText.trim()))
 assert.equal(controls.length,new Set(controls).size)
 assert.equal(await p.locator('[data-dock]').count(),scene==='city'?3:0)
 assert.equal(await p.locator('[data-job-action]').count(),scene==='city'?0:1)
 assert.equal(await p.locator('.views,.cameraTools,.layerChoices,.cut,[data-layer=pipes],[data-layer=cut],[data-reveal],[data-lab-back]').count(),0)
 assert(!/實驗|experiment|挑戰|challenge/i.test(await el('body').innerText()))
 report.scenes.push({scene,lang,buttons:controls})
}
try{
 p.setDefaultTimeout(27000)
 await p.goto(origin)
 await el('.cityStart').waitFor()
 await wait(1200)
 await scene('city','zh-Hant')
 await face('.launchGlass')
 await face('.utilityGroup')
 await click('[data-menu]')
 await face('.menuFace')
 await click('[data-help]')
 await face('.sheetFace')
 await key('Escape')
 await click('.cityClock')
 await face('.timeWindow .sheetFace')
 await p.locator('.dayChoices button').nth(1).tap()
 await key('Escape')
 await click('[data-menu]')
 await click('[data-motion]')
 await key('Escape')
 assert.equal((await el('.cityClock').innerText()).trim(),'11:56')
 for(const lang of ['zh-Hant','en']){
   if(lang==='en'){
    await click('.language')
    await scene('city',lang)
   }
   await key('2')
   await scene('supply',lang)
   await face('.serviceCard')
   await click('[data-station=QA]')
   assert.equal(await p.locator('[data-configured]').count(),1)
   await key('l')
   await el('[data-lens=on]').waitFor()
   await key('l')
   await key('0')
   await click('[data-station=QA]')
   await key('3')
   await scene('drains',lang)
   await face('.serviceCard')
   await click('[data-menu]')
   await face('.menuFace')
   assert.equal(await p.locator('.sceneRows [data-flow]').count(),1)
   assert.equal(await p.locator('.sceneRows [data-motion]').count(),1)
   await key('Escape')
   await key('c')
   await el('.sectionLab').waitFor()
   await key('Escape')
   await key('r')
   await el('main[data-surface-active=on]').waitFor()
   await key('r')
   await el('main[data-surface-active=off]').waitFor()
   await key('1')
   await el('.launchItems').waitFor()
 }
 assert.equal(posts.length,0)
 console.log('PASS keyboard, touch, two languages, single task entry and no setup submissions during navigation')
 await click('[data-dock=city]')
 await face('.followGroup')
 await click('[data-angles]')
 await face('.angleFace')
 await key('Escape')
 await key('Escape')
 await el('.launchItems').waitFor()
 await p.setViewportSize({width:320,height:568})
 await click('.cityClock')
 assert.deepEqual(await el('.sheetBody').evaluate(textBounds),[])
 await key('Escape')
 const engine=await p.evaluate(()=>{
   const gl=document.querySelector('canvas.city').getContext('webgl2')
   const ext=gl.getExtension('WEBGL_debug_renderer_info')
   return {ua:navigator.userAgent,renderer:ext?gl.getParameter(ext.UNMASKED_RENDERER_WEBGL):'WebGL2'}
 })
 assert.deepEqual(errors,[]);assert.deepEqual(external,[])
 const output=path.join(root,'.work','navigation')
 fs.mkdirSync(output,{recursive:true})
 fs.writeFileSync(path.join(output,'navigation.json'),JSON.stringify({...report,errors,external},null,2)+'\n')
 fs.writeFileSync(path.join(output,'browser.json'),JSON.stringify({engine:{version:context.browser()?.version(),...engine},errors,external},null,2)+'\n')
 console.log('PASS shared liquid glass face, tint, blur, bezel, shadow and text colour in',report.faces.length,'views')
}catch(e){await snap('navigation-failure',p,180);throw e}finally{await context.close()}
