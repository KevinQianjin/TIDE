/** Exercise unsupported-extension and context-loss paths through actual controls. */
import {launch,origin} from './browser.mjs'
import assert from 'node:assert/strict'

for(const mode of ['unsupported','lost']){
 const {context,page,errors,external}=await launch(1440,900,{hasTouch:true})
 try{
   page.setDefaultTimeout(27000)
   await page.addInitScript(mode=>{
     window.__glassLossInjected=false
     const getExtension=WebGL2RenderingContext.prototype.getExtension
     WebGL2RenderingContext.prototype.getExtension=function(name){
       if(mode==='unsupported'&&!this.canvas.className&&name==='KHR_parallel_shader_compile')return null
       return getExtension.call(this,name)
     }
     if(mode==='lost'){
       const link=WebGL2RenderingContext.prototype.linkProgram
       WebGL2RenderingContext.prototype.linkProgram=function(program){
         const result=link.call(this,program)
         if(!this.canvas.className){
           const extension=getExtension.call(this,'WEBGL_lose_context')
           if(extension){extension.loseContext();window.__glassLossInjected=true}
         }
         return result
       }
     }
   },mode)
   await page.goto(origin)
   await page.locator('.cityStart').waitFor()
   if(mode==='unsupported'){
     await page.locator('.launchGlass[data-glass-ready]').first().waitFor()
   }else{
     assert.equal(await page.evaluate(()=>window.__glassLossInjected),true)
     assert.equal(await page.locator('.harbourGlass[data-glass-ready]').count(),0)
   }
   const before=await page.locator('html').getAttribute('lang')
   await page.locator('.language').tap()
   await page.waitForFunction(before=>document.documentElement.lang!==before,before)
   assert.deepEqual(errors,[]);assert.deepEqual(external,[])
   console.log('PASS actual control and renderer fallback path:',mode)
 }finally{await context.close()}
}
