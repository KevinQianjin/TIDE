/** Check every timing point and the route back to the selected storm. */
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {launch,origin} from './browser.mjs'

assert(process.env.BBX_TEST_URL)
const result=JSON.parse(readFileSync(new URL('../experiments/dispatch-delay.json',import.meta.url),'utf8'))
const {delays,noRepair}=result
const {context,page,errors,external,snap}=await launch(1280,800,{hasTouch:true,reducedMotion:'reduce'})
const el=q=>page.locator(q)
const slider=el('[data-delay]')
const posts=[]
page.on('request',r=>{if(r.method()==='POST')posts.push(r.url())})
const clock=s=>new Date(s*1000).toISOString().slice(15,19)
async function fits(){
 assert.ok(await el('.sheetBody').evaluate(body=>{
   const r=body.getBoundingClientRect()
   return body.scrollWidth<=body.clientWidth+1&&r.left>=-1&&r.right<=innerWidth+1&&r.top>=-1&&r.bottom<=innerHeight+1
 }))
}
async function check(i,cn=false){
 const row=delays[i],s=row.extraSeconds,drop=noRepair.meanPeakCm-row.meanPeakCm
 assert.equal(await slider.inputValue(),String(s))
 assert.equal(await el('[data-extra]').textContent(),s+(cn?' 秒':' s'))
 assert.equal(await el('[data-reduction]').textContent(),drop.toFixed(3)+' cm')
 assert.equal(await el('[data-finish]').textContent(),clock(result.firstFinishSeconds+s)+'–'+clock(result.lastFinishSeconds+s))
 assert.deepEqual(await el('.delayStudy td').allTextContents(),[
   noRepair.meanPeakCm.toFixed(3)+' cm',row.meanPeakCm.toFixed(3)+' cm',
   noRepair.meanSpillM3.toFixed(2)+' m³',row.meanSpillM3.toFixed(2)+' m³',
   String(noRepair.clogsLeft),String(row.clogsLeft)])
 const note=await el('[data-effect]').textContent()
 if(!row.lowerPeaks)assert.ok(note.includes(cn?'沒有一場':'None of these storms'))
 else assert.ok(note.includes(cn?'有 '+row.lowerPeaks+' 場':row.lowerPeaks+' of '+result.cases))
 const plot=await el('.delayArea').evaluate((box,i)=>{
   const dot=box.querySelector('.delayCursor i').getBoundingClientRect()
   const svg=box.querySelector('svg').getBoundingClientRect()
   const pt=box.querySelector('polyline').points.getItem(i)
   return [(dot.left+dot.width/2-svg.left)/svg.width,(dot.top+dot.height/2-svg.top)/svg.height,pt.x/100,pt.y/100]
 },i)
 const scale=Number(await el('.delayScale span').first().textContent())
 for(const k of [0,2]){
   assert.ok(Math.abs(plot[k]-s/delays.at(-1).extraSeconds)<.003)
   assert.ok(Math.abs(plot[k+1]-(1-drop/scale))<.003)
 }
 await fits()
}
try{
 page.setDefaultTimeout(20000)
 await page.goto(origin+'/?lang=en&study=delay')
 await slider.waitFor()
 await el('canvas.city[data-city-ready]').waitFor({timeout:75000})
 await check(12)
 await snap('delay')
 await slider.press('Home')
 assert.ok(await el('[data-delay-less]').isDisabled())
 for(let i=0;i<delays.length;i++){
   if(i)await slider.press('ArrowRight')
   await check(i)
 }
 assert.ok(await el('[data-delay-more]').isDisabled())
 await el('[data-delay-less]').click()
 await check(delays.length-2)
 await el('[data-delay-more]').click()
 await check(delays.length-1)
 console.log('PASS',delays.length,'delay settings, each mean and count, graph positions, clock and endpoints')
 const box=await slider.boundingBox()
 await page.mouse.move(box.x+box.width-1,box.y+box.height/2)
 await page.mouse.down()
 await page.mouse.move(box.x+box.width*2/3,box.y+box.height/2,{steps:6})
 await page.mouse.up()
 await check(16)
 await snap('rain-end')
 await el('[data-delay-back]').click()
 await el('[data-cohort]').selectOption('11-11')
 await el('[data-storm-next]').click()
 const scores=await el('[data-storm-policy]').allTextContents()
 await el('[data-open-delay]').click()
 await check(12)
 await el('[data-delay-back]').click()
 assert.equal(await el('[data-cohort]').inputValue(),'11-11')
 assert.equal(await el('[data-storm-rank]').inputValue(),'2')
 assert.deepEqual(await el('[data-storm-policy]').allTextContents(),scores)
 assert.ok(await el('[data-open-delay]').evaluate(b=>document.activeElement===b))
 await page.keyboard.press('Escape')
 await el('[data-strategy-study]').waitFor({state:'detached'})
 console.log('PASS drag and return to the same ranked storm, filter, focus and outcomes')
 await page.setViewportSize({width:375,height:812})
 await page.goto(origin+'/?view=map&study=delay')
 await slider.waitFor()
 await check(12,true)
 const touch=await slider.boundingBox()
 await page.touchscreen.tap(touch.x+touch.width*.625,touch.y+touch.height/2)
 await check(15,true)
 await snap('delay-phone')
 await page.setViewportSize({width:320,height:568})
 await el('[data-delay-more]').tap()
 await check(16,true)
 await el('.delayStudy summary').tap()
 await fits()
 await page.setViewportSize({width:640,height:360})
 await fits()
 await el('[data-close]').tap()
 assert.deepEqual(posts,[])
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 console.log('PASS Chinese map, touch, narrow portrait and landscape, no task submissions')
}finally{await context.close()}
