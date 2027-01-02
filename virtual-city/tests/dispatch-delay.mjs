/** Check every timing point and the route back to the selected storm. */
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {launch,origin} from './browser.mjs'

assert(process.env.BBX_TEST_URL)
const result=JSON.parse(readFileSync(new URL('../experiments/dispatch-delay.json',import.meta.url),'utf8'))
const {variants}=JSON.parse(readFileSync(new URL('../experiments/dispatch-rain.json',import.meta.url),'utf8'))
const {delays}=result
const {context,page,errors,external,snap}=await launch(1280,800,{hasTouch:true,reducedMotion:'reduce'})
const el=q=>page.locator(q)
const slider=el('[data-delay]')
const duration=el('[data-rain-duration]'),intensity=el('[data-rain-intensity]'),reset=el('[data-rain-reset]')
const posts=[]
page.on('request',r=>{if(r.method()==='POST')posts.push(r.url())})
const clock=s=>new Date(s*1000).toISOString().slice(15,19)
async function verifySample(cn){
 const sample=el('[data-storm-sample]')
 assert.ok(await sample.isVisible())
 const description=await sample.innerText()
 assert.match(description,cn?/固定樣本.*篩選和即時檢查/:/Fixed sample.*Filters and the live inspection/)
 assert.deepEqual(description.match(/\d+/g).map(Number),cn?[256,15,8,10,3,11,4,12]:[15,256,8,10,3,11,4,12])
 return description
}
async function checkFilters(cn){
 const sample=await verifySample(cn)
 for(const key of ['1-1','11-11']){
   await el('[data-delay-back]').click()
   await el('[data-cohort]').selectOption(key)
   await el('[data-open-delay]').click()
   await slider.waitFor()
   assert.equal(await verifySample(cn),sample)
   await el('[data-delay-back]').click()
   assert.equal(await el('[data-cohort]').inputValue(),key)
   await el('[data-open-delay]').click()
   await slider.waitFor()
 }
}
async function fits(){
 assert.ok(await el('.sheetBody').evaluate(body=>{
   const r=body.getBoundingClientRect()
   return body.scrollWidth<=body.clientWidth+1&&r.left>=-1&&r.right<=innerWidth+1&&r.top>=-1&&r.bottom<=innerHeight+1
 }))
}
async function check(i,cn=false,scenario=result){
 const {delays,noRepair}=scenario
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
 const magnitude=await el('[data-magnitude]').innerText()
 assert.ok(magnitude.includes((drop*10).toFixed(3)+' mm'))
 assert.ok(magnitude.includes(cn?'有 '+row.lowerByOneMm+' 場下降至少 1 mm':row.lowerByOneMm+' of '+result.cases+' fell by at least 1 mm'))
 const timing=await el('[data-timing]').innerText()
 assert.match(timing,cn?/預先模擬.*實際派工時限/:/precomputed.*real dispatch deadline/)
 const edge=scenario.rainEndSeconds-result.firstFinishSeconds
 const expected=[delays[1].extraSeconds,result.firstFinishSeconds]
 if(delays.some(r=>r.extraSeconds===edge))expected.push(edge)
 expected.push(scenario.rainEndSeconds)
 assert.deepEqual(timing.match(/\d+/g).map(Number),expected)
 if(!row.lowerPeaks){
   assert.ok(note.includes(cn?'沒有一場':'None of these storms'))
   assert.equal(note.includes(cn?'雨停時或之後':'at or after the rain ended'),result.firstFinishSeconds+s>=scenario.rainEndSeconds)
   if(noRepair.meanSpillM3>row.meanSpillM3)assert.ok(note.includes((noRepair.meanSpillM3-row.meanSpillM3).toFixed(2)+' m³'))
 }
 else assert.ok(note.includes(cn?'有 '+row.lowerPeaks+' 場':row.lowerPeaks+' of '+result.cases))
 if(row.higherPeaks)assert.ok(note.includes(cn?row.higherPeaks+' 場較高':row.higherPeaks+' had a higher peak'))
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
async function checkSpill(scenario,i){
 await el('[data-spill-curve]').click()
 assert.equal(await el('[data-spill-curve]').getAttribute('aria-pressed'),'true')
 const spill=r=>scenario.noRepair.meanSpillM3-r.meanSpillM3
 assert.equal(await el('[data-reduction]').textContent(),spill(scenario.delays[i]).toFixed(2)+' m³')
 const scale=Number(await el('.delayScale span').first().textContent())
 const points=await el('.delayArea polyline').evaluate(line=>Array.from(line.points,p=>p.y))
 assert.equal(points.length,delays.length)
 for(const [index,row] of scenario.delays.entries()){
   assert.ok(Math.abs(points[index]/100-(1-spill(row)/scale))<.00001)
 }
 await fits()
 await el('[data-peak-curve]').click()
 assert.equal(await slider.inputValue(),String(scenario.delays[i].extraSeconds))
 return scale
}
try{
 page.setDefaultTimeout(20000)
 await page.goto(origin+'/?lang=en&study=delay')
 await slider.waitFor()
 await el('canvas.city[data-city-ready]').waitFor({timeout:75000})
 await checkFilters(false)
 await check(12)
 assert.equal(await duration.inputValue(),String(result.rainEndSeconds))
 assert.equal(await intensity.inputValue(),'100')
 assert.ok(await reset.isDisabled())
 const axis=await el('.delayScale').innerText()
 await snap('delay')
 const spillScale=await checkSpill(result,12)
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
 for(const variant of variants){
   await duration.selectOption(String(variant.rainEndSeconds))
   await intensity.selectOption(String(variant.intensityPercent))
   assert.equal(await el('.delayScale').innerText(),axis)
   assert.ok((await el('.delayTimes').textContent()).includes(clock(variant.rainEndSeconds)))
   assert.ok(await reset.isEnabled())
   await check(16,false,variant)
   assert.equal(await checkSpill(variant,16),spillScale)
   if(variant.rainEndSeconds===330&&variant.intensityPercent===100)await snap('long-rain')
   await slider.press('Home')
   if(variant.delays[0].higherPeaks)await snap('mixed-peaks')
   for(let i=0;i<delays.length;i++){
     if(i)await slider.press('ArrowRight')
     await check(i,false,variant)
   }
   for(let i=delays.length-1;i>16;i--)await slider.press('ArrowLeft')
 }
 await reset.click()
 await check(16)
 assert.ok(await reset.isDisabled())
 console.log('PASS',(variants.length+1)*delays.length,'rain and delay combinations, shared axis and resetting only the rain')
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
 await checkFilters(true)
 console.log('PASS fixed cohort, both filters and restored selection in English and Chinese')
 await check(12,true)
 await slider.scrollIntoViewIfNeeded()
 const touch=await slider.boundingBox()
 await page.touchscreen.tap(touch.x+touch.width*.625,touch.y+touch.height/2)
 await check(15,true)
 await snap('delay-phone')
 await page.setViewportSize({width:320,height:568})
 await el('[data-delay-more]').tap()
 await check(16,true)
 const lighter=variants.find(v=>v.intensityPercent===50&&v.rainEndSeconds===330)
 await intensity.selectOption('50')
 await duration.selectOption('330')
 await check(16,true,lighter)
 assert.equal(lighter.delays[16].meanPeakCm,lighter.noRepair.meanPeakCm)
 assert.ok(lighter.delays[16].meanSpillM3<lighter.noRepair.meanSpillM3)
 await checkSpill(lighter,16)
 await snap('light-phone')
 await reset.tap()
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
