/** Lose an already rendered city, preserving local edits across GPU resets. */
import {launch,origin} from './browser.mjs'
import assert from 'node:assert/strict'

assert(process.env.BBX_TEST_URL,'Run with the disposable UI test server')
const {context,page,errors,external}=await launch(1280,800,{hasTouch:true,reducedMotion:'reduce'})
const posts=[],warnings=[]
page.on('request',r=>{if(r.method()==='POST')posts.push(r.url())})
page.on('console',m=>{if(m.type()==='warning'&&m.text().includes('WebGL: INVALID'))warnings.push(m.text())})
const canvas=page.locator('canvas.city')
const ready=page.locator('canvas.city[data-city-ready]')
const selected=()=>page.locator('.pins [data-configured] button').evaluateAll(buttons=>
 buttons.map(b=>b.dataset.station??b.dataset.manhole))

async function recover(target,whileLost){
 await canvas.evaluate(c=>{
   const ext=c.getContext('webgl2').getExtension('WEBGL_lose_context')
   window.reset={restore:()=>ext.restoreContext(),polls:0}
   c.addEventListener('webglcontextlost',()=>window.reset.lost=true,{once:true})
   c.addEventListener('webglcontextrestored',()=>window.reset.restored=true,{once:true})
   ext.loseContext()
 })
 await page.waitForFunction(()=>window.reset.lost)
 const readyAtLoss=await ready.count(),visibleAtLoss=await target.isVisible()
 await whileLost?.()
 assert.equal(readyAtLoss,0,'A lost map must stop accepting input')
 assert.equal(visibleAtLoss,false)
 assert.match(await page.locator('.cityLoading').innerText(),/Restoring|正在恢復/)
 await page.evaluate(()=>window.reset.restore())
 await page.waitForFunction(()=>window.reset.restored&&window.reset.polls>0)
 assert.equal(await ready.count(),0)
 assert.equal(await target.isVisible(),false)
 await page.evaluate(()=>window.reset.release=true)
 await ready.waitFor()
 await target.waitFor()
 assert.deepEqual(warnings,[])
}
async function checkPixels(region){
 // The canvas must have real pixels again even without any motion or input.
 assert.ok(await canvas.evaluate((c,area)=>{
   const sample=document.createElement('canvas')
   sample.width=sample.height=64
   const ctx=sample.getContext('2d')
   const {x,y,width,height}=area??c.getBoundingClientRect()
   const sx=c.width/c.clientWidth,sy=c.height/c.clientHeight
   ctx.drawImage(c,x*sx,y*sy,width*sx,height*sy,0,0,64,64)
   return new Set(new Uint32Array(ctx.getImageData(0,0,64,64).data.buffer)).size>32
 },region),'Restored view is blank')
}
async function edit(site,resize){
 const marker=page.locator(site)
 await marker.tap()
 const draft=await selected()
 assert.equal(draft.length,1)
 const xy=await marker.boundingBox()
 await recover(marker,async()=>{
   await page.touchscreen.tap(xy.x+xy.width/2,xy.y+xy.height/2)
   assert.deepEqual(await selected(),draft,'Tapping a stale marker changed the draft while the city was blank')
   if(resize)await page.setViewportSize({width:375,height:812})
 })
 assert.deepEqual(await selected(),draft)
 await checkPixels()
 await marker.tap()
 assert.deepEqual(await selected(),[])
 assert.deepEqual(warnings,[])
 console.log('PASS restored map, draft and projected tap',site)
}
try{
 page.setDefaultTimeout(30000)
 await page.addInitScript(()=>{
   const proto=WebGL2RenderingContext.prototype,query=proto.getProgramParameter
   proto.getProgramParameter=function(program,parameter){
     if(this.canvas.className==='city'&&parameter===0x91B1&&window.reset&&!window.reset.release){
       window.reset.polls++
       return false
     }
     return query.call(this,program,parameter)
   }
 })
 await page.goto(origin+'/?lang=en')
 await ready.waitFor()
 await page.locator('.cityStart').tap()
 await edit('[data-station=QA]',false)
 await page.keyboard.press('3')
 await page.locator('[data-rain]:enabled').waitFor()
 await edit('[data-manhole=D10]',true)
 await page.keyboard.press('1')
 await page.locator('.cityStart').waitFor()
 await page.setViewportSize({width:1280,height:800})
 await page.locator('.language').tap()
 await page.waitForFunction(()=>document.documentElement.lang==='zh-Hant')
 assert.deepEqual(posts,[]);assert.deepEqual(errors,[]);assert.deepEqual(external,[]);assert.deepEqual(warnings,[])
 console.log('PASS repeated loss with reduced motion, resize, bilingual navigation and no submissions')
 await page.locator('.cityStart').tap()
 for(const [site,level] of [['J03',0],['J07',1],['J11',2]]){
   await page.locator('[data-station='+site+']').tap()
   await page.locator('[data-severity]').selectOption(String(level))
 }
 await page.locator('[data-load]').selectOption('1.12')
 await page.locator('[data-job-action=start]').tap()
 const incident=page.locator('[data-incident=J11]')
 await incident.waitFor({timeout:90000})
 const state=async()=>await (await page.request.get(origin+'/api/state')).json()
 const before=await state(),requests=posts.length
 assert.ok(before.records.length>0&&!before.result)
 await recover(incident)
 await checkPixels(await page.locator('.incidentViewport').boundingBox())
 assert.deepEqual(await state(),before)
 assert.equal(posts.length,requests)
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);assert.deepEqual(warnings,[])
 console.log('PASS restored street camera and unchanged inspection, no repeat measurement or repair')
 // This time the old device never returns. Rebuild only the view.
 await ready.evaluate(c=>c.getContext('webgl2').getExtension('WEBGL_lose_context').loseContext())
 await page.locator('[data-retry-city]').tap()
 await ready.waitFor()
 await incident.waitFor()
 await checkPixels(await page.locator('.incidentViewport').boundingBox())
 assert.deepEqual(await state(),before)
 assert.equal(posts.length,requests)
 assert.deepEqual(errors,[]);assert.deepEqual(external,[]);assert.deepEqual(warnings,[])
 console.log('PASS manual street view restart with identical inspection state and no submissions')
}finally{await context.close()}
