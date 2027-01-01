/** Recover from an unavailable graphics device without reloading the console. */
import {launch,origin} from './browser.mjs'
import assert from 'node:assert/strict'

const {context,page,errors,external,snap}=await launch(375,812,{hasTouch:true,reducedMotion:'reduce'})
const writes=[],warnings=[],loads=[],surfaces=[]
page.on('request',r=>{
 if(r.method()==='POST')writes.push(r.url())
 if(r.isNavigationRequest())loads.push(r.url())
 if(r.url().includes('/static/surface/'))surfaces.push(r.url())
})
page.on('console',m=>{if(m.type()==='warning'&&/WebGL: INVALID|TypeError/.test(m.text()))warnings.push(m.text())})
const canvas=page.locator('canvas.city'),ready=page.locator('canvas.city[data-city-ready]')
const retry=page.locator('[data-retry-city]')
async function lose(){
 await ready.evaluate(c=>{
   const ext=c.getContext('webgl2').getExtension('WEBGL_lose_context')
   window.loss={canvas:c,restore:()=>ext.restoreContext()}
   c.addEventListener('webglcontextrestored',()=>window.loss.restored=true,{once:true})
   ext.loseContext()
 })
 await ready.waitFor({state:'detached'})
 assert.equal(await retry.count(),0,'An ordinary reset should first wait for the browser')
 await retry.waitFor({timeout:10000})
}
async function accessible(width,height){
 await page.setViewportSize({width,height})
 await retry.tap({trial:true,timeout:4000})
 await snap('city-retry-'+width+'x'+height,page,100)
}
try{
 page.setDefaultTimeout(30000)
 await page.addInitScript(()=>{
   const get=HTMLCanvasElement.prototype.getContext
   window.denyDevice=true
   HTMLCanvasElement.prototype.getContext=function(type,...args){
     if(type==='webgl2'&&window.denyDevice)return null
     return get.call(this,type,...args)
   }
 })
 await page.goto(origin+'/?lang=en')
 await page.locator('.cityStart').waitFor()
 await retry.waitFor({timeout:5000})
 await accessible(320,568)
 assert.deepEqual(surfaces,[],'A failed device should not load city textures')
 await page.locator('.language').tap()
 assert.equal(await retry.innerText(),'重啟三維畫面')
 await page.evaluate(()=>window.denyDevice=false)
 await retry.press('Enter')
 await ready.waitFor()
 assert.ok(surfaces.length>0)
 assert.equal(await retry.count(),0)
 await page.locator('.cityStart').tap()
 await page.locator('[data-station=J03]').tap()
 await page.locator('[data-severity]').selectOption('2')
 await page.locator('[data-load]').selectOption('1.12')
 await lose()
 await accessible(568,320)
 await page.locator('.language').tap()
 assert.equal(await retry.innerText(),'Restart 3D')
 await accessible(375,812)
 // Force the first replacement to fail as well, then permit a fresh canvas.
 await page.evaluate(()=>window.denyDevice=true)
 await retry.tap()
 await page.getByText(/WebGL 2/).waitFor()
 assert.equal(await page.locator('[data-station=J03]').isVisible(),false)
 await page.evaluate(()=>window.denyDevice=false)
 await retry.tap()
 await ready.waitFor()
 assert.equal(await canvas.count(),1)
 assert.equal(await canvas.evaluate(c=>c!==window.loss.canvas&&!window.loss.canvas.isConnected),true)
 // A delayed restoration of the abandoned canvas cannot take control back.
 await page.evaluate(()=>window.loss.restore())
 await page.waitForFunction(()=>window.loss.restored)
 assert.equal(await page.locator('[data-severity]').inputValue(),'2')
 assert.equal(await page.locator('[data-load]').inputValue(),'1.12')
 assert.equal(await page.locator('[data-configured] [data-station=J03]').isVisible(),true)
 await page.locator('[data-station=J03]').tap()
 assert.equal(await page.locator('[data-configured]').count(),0)
 console.log('PASS failed startup, repeated failure, mobile restart and late restoration with an unchanged supply draft')
 await page.keyboard.press('3')
 await page.locator('[data-rain]:enabled').waitFor()
 await page.locator('[data-manhole=D10]').tap()
 await lose()
 await page.evaluate(()=>window.loss.restore())
 await ready.waitFor()
 assert.equal(await canvas.evaluate(c=>c===window.loss.canvas),true)
 assert.equal(await retry.count(),0)
 await page.locator('[data-configured] [data-manhole=D10]').tap()
 assert.equal(await page.locator('[data-configured]').count(),0)
 assert.deepEqual(writes,[]);assert.equal(loads.length,1)
 assert.deepEqual(warnings,[]);assert.deepEqual(external,[])
 assert.deepEqual(errors,[])
 console.log('PASS delayed automatic recovery, drain draft, one page load, no submissions or invalid WebGL operations')
}finally{await context.close()}
