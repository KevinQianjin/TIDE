/** Check every displayed crew schedule and both routes back to the repair study. */
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {launch,origin} from './browser.mjs'

assert(process.env.BBX_TEST_URL)
const data=JSON.parse(readFileSync(new URL('../experiments/crew-order.json',import.meta.url),'utf8'))
const {context,page,errors,external,snap}=await launch(1280,800,{hasTouch:true,reducedMotion:'reduce'})
const el=q=>page.locator(q)
const slider=el('[data-delay]'),duration=el('[data-rain-duration]'),intensity=el('[data-rain-intensity]')
const toggle=el('[data-toggle-order]'),spill=el('[data-toggle-spill]')
const mode=k=>el('[data-crew-plan='+k+']')
const posts=[]
page.on('request',r=>{if(r.method()==='POST')posts.push(r.url())})
const clock=s=>new Date(s*1000).toISOString().slice(15,19)
async function check(row,key,cn=false){
 const actual=await el('[data-crew-study]').evaluate(root=>({
   values:[...root.querySelectorAll('td')].map(td=>td.textContent),
   note:root.querySelector('[data-crew-effect]').textContent,
   times:root.querySelector('[data-crew-window]').textContent,
   plan:root.querySelector('button[aria-pressed=true]').dataset.crewPlan,
   extra:document.querySelector('[data-delay]').value
 }))
 const a=row.together,b=row[key]
 assert.equal(actual.extra,String(row.extraSeconds))
 assert.equal(actual.plan,key)
 assert.deepEqual(actual.values,[
   a.meanSpillM3.toFixed(2)+' m³',b.meanSpillM3.toFixed(2)+' m³',
   a.meanPeakCm.toFixed(3)+' cm',b.meanPeakCm.toFixed(3)+' cm',
   a.worstIncreaseM3.toFixed(3)+' m³',b.worstIncreaseM3.toFixed(3)+' m³',
   String(a.localIncreases),String(b.localIncreases)])
 const waves=data.waves[key]
 assert.ok(actual.times.endsWith(clock(waves[0][0]+row.extraSeconds)+'–'+clock(waves.at(-1)[0]+row.extraSeconds)))
 if(!cn){
   if(b.higherInlets+b.higherTotals+b.higherPeaks===0)assert.match(actual.note,/no storm had a higher peak or total spill/)
   else assert.ok(actual.note.includes(b.higherInlets+' of '+data.cases+' storms had more spill at an inlet, '+b.higherTotals+' had more total spill and '+b.higherPeaks+' had a higher peak'))
 }else assert.match(actual.note,/與同步疏通相比/)
}

async function curves(key){
 const first=data.waves.ready[0][0],last=data.waves.together.at(-1)[0]
 for(const k of ['together',key]){
   const d=await el('[data-wave='+k+']').getAttribute('d')
   const points=[...d.matchAll(/H([\d.]+)V([\d.]+)/g)]
   assert.equal(points.length,data.waves[k].length)
   const total=data.waves[k].reduce((sum,w)=>sum+w[1],0)
   let n=0
   for(const [i,[time,count]] of data.waves[k].entries()){
     n+=count
     assert.ok(Math.abs(Number(points[i][1])*(last-first)/100+first-time)<1e-6)
     assert.ok(Math.abs((100-Number(points[i][2]))*total/100-n)<1e-6)
   }
 }
}
async function fits(){
 const labels=await el('.crewOrder tbody th').allTextContents()
 const cn=labels[0].includes('平均')
 for(const label of labels.slice(-2))assert.ok(label.includes(cn?'相對不疏通':'vs no repair'))
 assert.ok((await el('[data-crew-reference]').innerText()).includes(cn?'相對同步疏通':'vs Together'))
 assert.match(await el('[data-crew-assumptions]').innerText(),cn?/獨立.*行程.*完工時間.*有限車隊/:/assigned target.*Travel, setup.*final finish.*fleet/)
 assert.ok(await el('.sheetBody').evaluate(n=>n.scrollWidth<=n.clientWidth+1))
 assert.ok(await el('.delayNav button').evaluateAll(bs=>bs.every(b=>b.scrollWidth<=b.clientWidth+1)))
}
try{
 page.setDefaultTimeout(20000)
 await page.goto(origin+'/?lang=en&study=crews')
 await slider.waitFor()
 await el('canvas.city[data-city-ready]').waitFor({timeout:75000})
 const base=data.settings[0]
 await check(base.delays[0],'outlet')
 await fits()
 await snap('outlet')
 await mode('ready').click()
 await check(base.delays[0],'ready')
 await snap('ready')
 for(const key of ['outlet','ready']){
   await mode(key).click()
   await curves(key)
   for(const s of data.settings){
     await duration.selectOption(String(s.rainEndSeconds))
     await intensity.selectOption(String(s.intensityPercent))
     await slider.press('Home')
     for(const row of s.delays){
       if(row.extraSeconds)await slider.press('ArrowRight')
       await check(row,key)
     }
   }
 }
 console.log('PASS',data.settings.length*base.delays.length*2,'comparisons, wave times and all outcome cells')
 await spill.click()
 assert.equal(await slider.inputValue(),'120')
 assert.equal(await duration.inputValue(),'330')
 await el('[data-spill-site=D10]').click()
 await toggle.click()
 await check(data.settings.at(-1).delays.at(-1),'ready')
 await toggle.click()
 assert.ok(await el('[data-peak-curve]').isVisible())
 await el('[data-delay-less]').click()
 await toggle.click()
 await check(data.settings.at(-1).delays.at(-2),'ready')
 await spill.click()
 assert.equal(await el('[data-site-name]').textContent(),'D10')
 await toggle.click()
 await el('[data-delay-back]').click()
 assert.ok(await el('[data-open-delay]').evaluate(b=>b===document.activeElement))
 await page.keyboard.press('Escape')
 console.log('PASS chart, map, remembered crew order, inlet, delay, weather and return to Storms')
 await page.setViewportSize({width:375,height:812})
 await page.goto(origin+'/?view=map&study=crews')
 await slider.waitFor()
 await mode('ready').tap()
 await check(base.delays[0],'ready',true)
 await fits()
 await snap('crews-phone')
 await page.setViewportSize({width:320,height:568})
 await mode('outlet').tap()
 await el('[data-delay-more]').tap()
 await check(base.delays[1],'outlet',true)
 await el('[data-crew-study] summary').tap()
 await fits()
 await page.setViewportSize({width:640,height:360})
 await fits()
 await el('[data-close]').tap()
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 assert.deepEqual(posts,[])
 console.log('PASS Chinese map mode, touch, narrow portrait and landscape, zero submissions')
}finally{await context.close()}
