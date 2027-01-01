/** Hold renderer completion pending; use real controls before releasing it. */
import {launch,origin,root} from './browser.mjs'
import assert from 'node:assert/strict'
import path from 'node:path'
const {context,page,errors,external}=await launch(1440,900,{hasTouch:true})
const posts=[]
page.on('request',request=>{if(request.method()==='POST')posts.push(request.url())})
try{
 page.setDefaultTimeout(27000)
 await page.addInitScript(()=>{
   window.__glassReleased=false
   window.__prematureGlassLinks=0
   const original=WebGL2RenderingContext.prototype.getProgramParameter
   WebGL2RenderingContext.prototype.getProgramParameter=function(program,parameter){
     if(!this.canvas.className&&!window.__glassReleased){
       if(parameter===0x91B1)return false
       if(parameter===this.LINK_STATUS)window.__prematureGlassLinks++
     }
     return original.call(this,program,parameter)
   }
 })
 await page.goto(origin)
 await page.locator('.cityStart').waitFor()
 assert.equal(await page.locator('.harbourGlass[data-glass-ready]').count(),0)
 for(const [label,width,height] of [['desktop',1440,900],['mobile',320,568]]){
   await page.setViewportSize({width,height})
   const before=await page.locator('html').getAttribute('lang')
   await page.locator('.language').tap()
   await page.waitForFunction(before=>document.documentElement.lang!==before,before)
   assert.deepEqual(await page.locator('.launchItems>button,.utilityGroup button').evaluateAll(nodes=>nodes.flatMap(node=>{
     const rect=node.getBoundingClientRect(),hit=document.elementFromPoint(rect.x+rect.width/2,rect.y+rect.height/2)
     return rect.width>0&&rect.height>0&&rect.left>=0&&rect.right<=innerWidth&&rect.top>=0&&rect.bottom<=innerHeight&&node.contains(hit)?[]:[node.outerHTML.slice(0,100)]
   })),[])
   await page.screenshot({path:path.join(root,`.work/glass-startup-fallback-${label}.png`)})
 }
 assert.equal(await page.evaluate(()=>window.__prematureGlassLinks),0)
 await page.evaluate(()=>{window.__glassReleased=true})
 await page.waitForFunction(()=>[...document.querySelectorAll('.harbourGlass')].every(node=>node.hasAttribute('data-glass-ready')))
 assert.equal(await page.locator('.language').evaluate(node=>getComputedStyle(node).color),'rgb(255, 255, 255)')
 await page.screenshot({path:path.join(root,'.work/glass-startup-ready-mobile.png')})
 assert.deepEqual(posts,[])
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 console.log('PASS responsive bilingual controls before compilation, bounded touch targets, no premature link query, final glass, no setup submissions or external requests')
}finally{await context.close()}
