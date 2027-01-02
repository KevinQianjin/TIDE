/** Exercise the published spill counts without sending a live drain action. */
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {launch,origin} from './browser.mjs'

assert(process.env.BBX_TEST_URL)
const json=path=>JSON.parse(readFileSync(new URL(path,import.meta.url),'utf8'))
const data=json('../experiments/spill-map.json')
const network=json('../app/harbour/flood/network.json')
const {context,page,errors,external,snap}=await launch(1280,800,{hasTouch:true,reducedMotion:'reduce'})
const el=q=>page.locator(q)
const slider=el('[data-delay]'),toggle=el('[data-toggle-spill]')
const sites=el('[data-spill-site]')
const mode=m=>el('[data-spill-mode='+m+']')
const duration=el('[data-rain-duration]'),intensity=el('[data-rain-intensity]')
const posts=[]
page.on('request',r=>{if(r.method()==='POST')posts.push(r.url())})

async function fits(){
 assert.ok(await el('.sheetBody').evaluate(body=>body.scrollWidth<=body.clientWidth+1))
 const boxes=await sites.evaluateAll(nodes=>nodes.map(n=>{
   const r=n.getBoundingClientRect()
   return [r.left,r.right,r.top,r.bottom,r.width,r.height,n.scrollWidth<=n.clientWidth+1]
 }))
 for(const [i,[left,right,top,bottom,w,h,fitsText]] of boxes.entries()){
   assert.ok(left>=0&&w>=44&&h>=44&&fitsText)
   for(const [l,r,t,b] of boxes.slice(i+1))assert.ok(right<=l||left>=r||bottom<=t||top>=b)
 }
}
async function detail(s,row,i){
 const basis=await el('[data-spill-basis]').innerText()
 assert.match(basis,/30-minute pipe spill vs no repair|30 分鐘管道溢流量 · 與不疏通比較/)
 assert.match(await el('[data-spill-limit]').innerText(),/0\.01 m³.*10 L/)
 assert.equal(await el('[data-site-max]').textContent(),row.maxRiseM3[i].toFixed(3)+' m³')
 assert.equal(await el('[data-site-name]').textContent(),data.inlets[i])
 assert.equal(await el('[data-site-control]').textContent(),s.noRepair[i].toFixed(3)+' m³')
 assert.equal(await el('[data-site-jet]').textContent(),row.meanSpillM3[i].toFixed(3)+' m³')
 for(const [key,value] of [['more',row.more[i]],['less',row.less[i]],['tied',data.cases-row.more[i]-row.less[i]]]){
   const label=await el('[data-count-'+key+']').textContent()
   assert.equal(Number(label.match(/\d+$/)[0]),value)
 }
}
async function check(row,m){
 assert.equal(await slider.inputValue(),String(row.extraSeconds))
 const values=await sites.evaluateAll(nodes=>nodes.map(n=>[n.dataset.spillSite,Number(n.querySelector('b').textContent),n.hasAttribute('data-affected')]))
 assert.deepEqual(values,data.inlets.map((id,i)=>[id,row[m][i],row[m][i]>0]))
 const summary=await el('[data-spill-shift]').textContent()
 assert.ok(summary.startsWith(row.lessTotalWithIncrease?row.lessTotalWithIncrease+' of '+data.cases+' simulated storms':'No storm'))
}

try{
 page.setDefaultTimeout(20000)
 await page.goto(origin+'/?lang=en&study=spill')
 await sites.first().waitFor()
 await el('canvas.city[data-city-ready]').waitFor({timeout:75000})
 const base=data.settings[0]
 await check(base.delays[0],'more')
 await detail(base,base.delays[0],4)
 await fits()
 await snap('inlet-map')
 assert.deepEqual(await el('[data-spill-pipe]').evaluateAll(lines=>lines.map(l=>l.dataset.spillPipe)),
   network.to.map((dest,i)=>data.inlets[i]+'-'+(data.inlets[dest]??'OUT')))
 for(const [i,id] of data.inlets.entries()){
   const site=el('[data-spill-site='+id+']')
   await site.press('Enter')
   assert.equal(await site.getAttribute('aria-pressed'),'true')
   await detail(base,base.delays[0],i)
 }
 await sites.nth(4).click()
 for(const s of data.settings){
   await duration.selectOption(String(s.rainEndSeconds))
   await intensity.selectOption(String(s.intensityPercent))
   for(const m of ['more','less']){
     await mode(m).click()
     await slider.press('Home')
     for(const row of s.delays){
       if(row.extraSeconds)await slider.press('ArrowRight')
       await check(row,m)
     }
     await detail(s,s.delays.at(-1),4)
   }
 }
 console.log('PASS',data.settings.length*base.delays.length,'settings in both directions, all inlet counts, pipe destinations and case totals')
 await snap('less-spill')
 await sites.nth(9).click()
 await toggle.click()
 assert.equal(await duration.inputValue(),'330')
 assert.equal(await slider.inputValue(),'120')
 await el('[data-spill-curve]').click()
 await slider.press('Home')
 await intensity.selectOption('75')
 await toggle.click()
 const s=data.settings.find(v=>v.rainEndSeconds===330&&v.intensityPercent===75)
 assert.equal(await mode('less').getAttribute('aria-pressed'),'true')
 await detail(s,s.delays[0],9)
 await mode('more').click()
 await check(s.delays[0],'more')
 await el('[data-delay-more]').click()
 await check(s.delays[1],'more')
 await toggle.click()
 assert.equal(await el('[data-spill-curve]').getAttribute('aria-pressed'),'true')
 assert.equal(await slider.inputValue(),'5')
 await toggle.click()
 await el('[data-delay-back]').click()
 assert.ok(await el('[data-open-delay]').evaluate(n=>document.activeElement===n))
 await page.keyboard.press('Escape')
 console.log('PASS retained weather, extra delay, chart metric, inlet, direction and return to Storms')
 await page.setViewportSize({width:375,height:812})
 await page.goto(origin+'/?view=map&study=spill')
 await sites.first().waitFor()
 await detail(base,base.delays[0],4)
 await el('[data-spill-site=D10]').tap()
 await mode('less').tap()
 await detail(base,base.delays[0],9)
 await fits()
 await snap('inlet-phone')
 await page.setViewportSize({width:320,height:568})
 await slider.press('End')
 await detail(base,base.delays.at(-1),9)
 await el('.spillMap summary').tap()
 await fits()
 await page.setViewportSize({width:640,height:360})
 await fits()
 await el('[data-close]').tap()
 assert.deepEqual(posts,[])
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 console.log('PASS Traditional Chinese, touch, narrow portrait and landscape, no submissions')
}finally{await context.close()}
