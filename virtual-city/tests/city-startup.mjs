/** Keep real scene controls usable while the first Three.js programs link. */
import {launch,origin,root} from './browser.mjs'
import assert from 'node:assert/strict'
import path from 'node:path'

for(const mode of ['pending','restore','unsupported','timeout']){
 const {context,page,errors,external}=await launch(1440,900,{hasTouch:true})
 const posts=[]
 const warnings=[]
 page.on('console',m=>{if(m.type()==='warning'&&m.text().includes('WebGL: INVALID'))warnings.push(m.text())})
 page.on('request',r=>{if(r.method()==='POST')posts.push(r.url())})
 try{
   page.setDefaultTimeout(27000)
   await page.addInitScript(mode=>{
     const proto=WebGL2RenderingContext.prototype
     const extension=proto.getExtension,query=proto.getProgramParameter,log=proto.getProgramInfoLog
     window.cityTest={polls:0,logs:0,release:false}
     proto.getExtension=function(name){
       if(mode==='unsupported'&&this.canvas.className==='city'&&name==='KHR_parallel_shader_compile')return null
       return extension.call(this,name)
     }
     proto.getProgramParameter=function(program,parameter){
       if(this.canvas.className==='city'&&parameter===0x91B1&&!window.cityTest.release){
         window.cityTest.polls++
         return false
       }
       return query.call(this,program,parameter)
     }
     proto.getProgramInfoLog=function(program){
       if(this.canvas.className==='city')window.cityTest.logs++
       return log.call(this,program)
     }
   },mode)
   await page.goto(origin+'/?lang=en')
   const ready=page.locator('canvas.city[data-city-ready]')
   if(mode==='pending'){
     await page.waitForFunction(()=>window.cityTest.polls>0)
     await page.locator('.language').tap()
     await page.waitForFunction(()=>document.documentElement.lang==='zh-Hant')
     assert.equal(await page.locator('.cityLoading').innerText(),'正在載入海隅灣…')
     assert.equal(await page.evaluate(()=>window.cityTest.logs),0)
     assert.equal(await ready.count(),0)
     await page.screenshot({path:path.join(root,'.work/city-preparing.png')})
     await page.evaluate(()=>{window.cityTest.release=true})
   }
   if(mode==='restore'){
     await page.waitForFunction(()=>window.cityTest.polls>0)
     await page.locator('canvas.city').evaluate(canvas=>{
       const lost=canvas.getContext('webgl2').getExtension('WEBGL_lose_context')
       canvas.addEventListener('webglcontextlost',()=>window.cityTest.lost=true,{once:true})
       canvas.addEventListener('webglcontextrestored',()=>window.cityTest.restored=true,{once:true})
       window.cityTest.restore=()=>lost.restoreContext()
       lost.loseContext()
     })
     await page.waitForFunction(()=>window.cityTest.lost)
     await page.setViewportSize({width:375,height:812})
     await page.locator('.cityStart').tap()
     await page.locator('[data-route=supply]').waitFor()
     assert.equal(await ready.count(),0)
     assert.equal(await page.locator('[data-station=QA]').first().isVisible(),false)
     await page.evaluate(()=>{window.cityTest.release=true;window.cityTest.restore()})
     await page.waitForFunction(()=>window.cityTest.restored)
   }
   await ready.waitFor()
   assert.equal(await page.locator('.cityLoading').isVisible(),false)
   const {polls,logs}=await page.evaluate(()=>window.cityTest)
   assert.equal(polls>0,mode!=='unsupported')
   assert.ok(logs>0,'Shader diagnostics must run on the first draw')
   if(mode==='pending')await page.screenshot({path:path.join(root,'.work/city-first.png')})
   if(mode!=='restore')await page.locator('.cityStart').tap()
   await page.locator('[data-route=supply]').waitFor()
   await page.locator('[data-station=QA]').tap()
   assert.equal(await page.locator('[data-configured]').count(),1)
   assert.deepEqual(posts,[]);assert.deepEqual(errors,[]);assert.deepEqual(external,[]);assert.deepEqual(warnings,[])
   console.log('PASS city startup, diagnostics, and tap on projected map',mode)
 }finally{await context.close()}
}
