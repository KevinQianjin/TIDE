/** Exercise every displayed layout through the same controls as a visitor. */
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {launch,origin} from './browser.mjs'

assert(process.env.BBX_TEST_URL)
const data=JSON.parse(readFileSync(new URL('../experiments/crew-layouts.json',import.meta.url),'utf8'))
const other=JSON.parse(readFileSync(new URL('../experiments/crew-other-jets.json',import.meta.url),'utf8'))
const {context,page,errors,external,snap}=await launch(1280,900,{hasTouch:true,reducedMotion:'reduce'})
const el=q=>page.locator(q)
const grid=el('[data-layout-study]')
const choose=key=>el('[data-layout-plan='+key+']')
const width=mm=>el('[data-outlet-mm="'+mm+'"]')
const recovery=pct=>el('[data-recovery="'+pct+'"]')
const code=i=>i===12?'OUT':'D'+String(i+1).padStart(2,'0')
const redirect=i=>el('[data-redirect='+code(i)+']')
const posts=[]
page.on('request',r=>{if(r.method()==='POST')posts.push(r.url())})

async function check(row,plan,cn=false,pct=100){
 const state=await grid.evaluate(node=>{
   const all=q=>[...node.querySelectorAll(q)]
   return {
     plan:node.querySelector('[data-layout-plan][aria-pressed=true]').dataset.layoutPlan,
     width:node.querySelector('[data-outlet-mm][aria-pressed=true]').dataset.outletMm,
     recovery:Number(node.querySelector('[data-recovery][aria-pressed=true]').dataset.recovery),
     separate:all('[data-jet-check] dd').map(n=>Number(n.textContent)),
     risk:node.querySelector('[data-jet-check]')?.dataset.risk,
     changes:all('[data-recovery]').map(b=>[Number(b.dataset.recovery),b.querySelector('strong').textContent,
       b.dataset.more,parseFloat(b.querySelector('span').style.height)]),
     early:all('[data-early]').map(b=>[b.firstChild.textContent,Number(b.dataset.early)]),
     gauges:all('.layoutCapacity strong').map(n=>n.textContent),
     limited:node.querySelector('.layoutCapacity')?.dataset.insufficient,
     tradeoff:node.querySelector('[data-tradeoff]')?.textContent,
     earlyList:node.querySelector('[data-early-list] b')?.textContent,
     links:all('[data-layout-pipe]').map(g=>g.dataset.layoutPipe),
     counts:all('[data-rise-at]').map(b=>[b.dataset.riseAt,Number(b.textContent)]),
     cells:all('td').map(td=>td.textContent),
     finding:node.querySelector('[data-layout-finding]').textContent,
     signed:node.querySelector('[data-layout-delta]').textContent,
     frequency:node.querySelector('[data-layout-frequency]').textContent,
     warning:node.querySelector('[data-layout-finding]').dataset.rise
   }
 })
 assert.equal(state.recovery,pct)
 const levels=[...row.partial,row].sort((a,b)=>(a.recoveredPct??100)-(b.recoveredPct??100))
 const group=levels.find(r=>(r.recoveredPct??100)===pct)
 const base=group.together,result=group[plan]
 if(row.to.every((d,i)=>d===data.layouts[0].to[i])){
   const runs=other.layouts.find(value=>value.outletMm===row.outletMm)
   const comparison=(pct===100?runs:runs.partial.find(r=>r.recoveredPct===pct))[plan]
   const risks=[comparison.higherPeaks,comparison.higherTotals,comparison.higherInlets]
   assert.deepEqual(state.separate,risks)
   assert.equal(state.risk,String(risks.some(n=>n>0)))
 }else{
   assert.deepEqual(state.separate,[])
   assert.equal(state.risk,undefined)
 }
 const delta=levels.map(r=>r[plan].meanSpillM3-r.together.meanSpillM3)
 const peak=Math.max(...delta.map(Math.abs))
 assert.equal(state.changes.length,levels.length)
 state.changes.forEach(([percent,label,more,height],i)=>{
   assert.equal(percent,levels[i].recoveredPct??100)
   const displayed=Number(label.replace('−','-'))
   assert.equal(Math.sign(displayed),Math.sign(delta[i]))
   assert.ok(Math.abs(displayed-delta[i])<=.000500001)
   assert.equal(more,String(delta[i]>0))
   assert.ok(Math.abs(height-50*Math.abs(delta[i])/peak)<.001)
 })
 const cheaper=plan==='capacity'&&(group.outlet.meanPeakCm<result.meanPeakCm||group.outlet.meanSpillM3<result.meanSpillM3)
 assert.equal(!!state.tradeoff,cheaper)
 if(cheaper)assert.equal(Number(state.tradeoff.match(/\d+/)[0]),group.outlet.higherInlets)
 assert.equal(state.plan,plan)
 const name=cn?{capacity:'按容量',outlet:'下游優先',ready:'就緒即開'}:{capacity:'Capacity',outlet:'Outlet first',ready:'As ready'}
 assert.ok(state.signed.startsWith(name[plan]+(cn?' 相對同步疏通':' vs Together')))
 const signed=[...state.signed.matchAll(/([+−]?\d+\.\d+) (m³|mm)/g)]
 assert.deepEqual(signed.map(m=>m[2]),['m³','mm'])
 for(const [i,d] of [result.meanSpillM3-base.meanSpillM3,10*(result.meanPeakCm-base.meanPeakCm)].entries()){
   const num=signed[i][1]
   assert.equal(num.startsWith('+'),d>0)
   assert.equal(num.startsWith('−'),d<0)
   assert.equal(Math.sign(Number(num.replace('−','-'))),Math.sign(d))
   assert.ok(Math.abs(d-Number(num.replace('−','-')))<=.000500001)
 }
 if(!cn&&plan==='outlet'&&row.outletMm===650&&pct===100){
   assert.match(state.frequency,/32 of 64 layouts.*8 had a higher mean peak/)
 }
 if(plan==='capacity'){
   const design=row.capacity
   assert.deepEqual(state.gauges,[design.outletCapacityM3s,design.outletBoundM3s].map(v=>v.toFixed(3)+' m³/s'))
   assert.equal(state.limited,String(design.outletCapacityM3s<design.outletBoundM3s))
   const early=design.earlyByInlet.flatMap((v,i)=>v?[[code(i),v]]:[])
   assert.deepEqual(state.early,early)
   assert.equal(state.earlyList,early.map(([label])=>label).join(' · '))
 }else{
   assert.deepEqual(state.early,[])
   assert.deepEqual(state.gauges,[])
   assert.equal(state.earlyList,undefined)
 }
 assert.equal(state.width,String(row.outletMm))
 assert.deepEqual(state.links,row.to.map((j,i)=>code(i)+'-'+code(j)))
 assert.deepEqual(state.cells,[base.meanSpillM3.toFixed(2)+' m³',result.meanSpillM3.toFixed(2)+' m³',
   base.meanPeakCm.toFixed(3)+' cm',result.meanPeakCm.toFixed(3)+' cm'])
 assert.deepEqual(state.counts,result.byInlet.flatMap((n,i)=>n?[[code(i),n]]:[]))
 const numbers=[result.higherPeaks,result.higherTotals,result.higherInlets]
 assert.equal(state.warning,String(numbers.some(n=>n>0)))
 if(!cn)numbers.splice(1,0,data.cases)
 if(result.lowerTotalWithRise)numbers.push(result.lowerTotalWithRise)
 assert.deepEqual(state.finding.match(/\d+/g).map(Number),numbers)
}
async function fixedScenario(cn){
 const notice=el('[data-layout-scenario]')
 assert.ok(await notice.isVisible())
 assert.equal(await notice.evaluate(n=>n.closest('details')),null)
 const text=await notice.innerText()
 assert.match(text,cn?/原降雨.*0 秒.*原定疏通目標.*D11 是唯一出水口.*不模擬回水.*不重新診斷/:
   /Original rain.*0 s extra delay.*recorded targets.*D11 is the only outlet.*No backwater.*Diagnosis stays fixed/)
 assert.ok(await el('[data-storm-sample]').isVisible())
}
async function fits(){
 assert.ok(await el('.sheetBody').evaluate(n=>n.scrollWidth<=n.clientWidth+1))
 assert.ok(await grid.evaluate(n=>[...n.querySelectorAll('.studyMetrics button,.delayNav button,[data-recovery],td')].every(b=>b.scrollWidth<=b.clientWidth+1)))
 // Count badges intentionally sit across the edges of their parent buttons.
 // Check their actual bounds against the clipping container and the text.
 assert.ok(await el('.pipeGrid').evaluate(map=>{
   const box=map.getBoundingClientRect()
   return [...map.querySelectorAll('button,span,b')].every(el=>{
     const rect=el.getBoundingClientRect()
     const range=document.createRange()
     range.selectNode(el.firstChild)
     const label=range.getBoundingClientRect()
     return rect.left>=box.left&&rect.right<=box.right&&rect.top>=box.top&&rect.bottom<=box.bottom&&
       label.left>=rect.left&&label.right<=rect.right
   })
 }))
 const selected=el('[data-outlet-mm][aria-pressed=true]')
 assert.ok(await selected.evaluate(b=>{
   const css=getComputedStyle(b)
   return css.backgroundColor!=='rgba(0, 0, 0, 0)'&&css.backgroundColor!==css.color
 }))
}
try{
 page.setDefaultTimeout(20000)
 await page.goto(origin+'/?lang=en&study=layouts')
 await grid.waitFor()
 await el('canvas.city[data-city-ready]').waitFor({timeout:90000})
 const [original,narrow]=data.layouts
 const reset=el('[data-layout-reset]')
 await check(original,'outlet')
 await fits()
 assert.ok(await reset.isDisabled())
 await snap('original')
 await width(narrow.outletMm).press('Space')
 await check(narrow,'outlet')
 assert.match(await el('[data-layout-delta]').innerText(),/Outlet first vs Together[\s\S]*−0\.629 m³[\s\S]*\+0\.264 mm/)
 await snap('narrow')
 await recovery(0).press('Space')
 await check(narrow,'outlet',false,0)
 assert.equal(await recovery(0).getAttribute('data-more'),'true')
 await snap('failed-outlet')
 await recovery(100).click()
 await choose('capacity').click()
 await check(narrow,'capacity')
 assert.match(await el('[data-layout-delta]').innerText(),/Capacity vs Together[\s\S]*−0\.742 m³[\s\S]*−1\.611 mm/)
 await fits()
 await snap('capacity')
 await recovery(0).click()
 await check(narrow,'capacity',false,0)
 assert.match(await el('[data-repair-effect]').innerText(),/both plans match/)
 await recovery(50).click()
 await check(narrow,'capacity',false,50)
 await snap('partial')
 await reset.click()
 await check(original,'capacity')
 await recovery(0).click()
 await check(original,'capacity',false,0)
 await el('[data-jet-check]').scrollIntoViewIfNeeded()
 await snap('separate')
 await reset.click()
 await check(original,'capacity')
 await redirect(5).press('Enter')
 await snap('redirected')
 await reset.click()
 const editable=data.options.flatMap((opts,i)=>opts.length===2?[i]:[])
 assert.deepEqual(await el('[data-redirect]').evaluateAll(bs=>bs.map(b=>b.dataset.redirect)),editable.map(code))
 const visited=new Set()
 let comparisons=0
 // Gray code visits each layout once, changing one direction at a time.
 const to=[...original.to]
 for(let i=0;i<2**editable.length;i++){
   if(i){
     const site=editable[Math.log2(i&-i)]
     await redirect(site).press('Enter')
     to[site]=data.options[site].find(j=>j!==to[site])
   }
   for(const mm of [original.outletMm,narrow.outletMm]){
     await width(mm).press('Space')
     const row=data.layouts.find(r=>r.outletMm===mm&&r.to.every((j,k)=>j===to[k]))
     assert.ok(row)
     visited.add(row)
     for(const plan of ['outlet','capacity','ready']){
       await choose(plan).press('Enter')
       for(const pct of [0,25,50,75,100]){
         await recovery(pct).evaluate(b=>b.click())
         await check(row,plan,false,pct)
         comparisons++
       }
     }
   }
 }
 assert.equal(visited.size,data.layouts.length)
 console.log('PASS',visited.size,'configurations and',comparisons,'paired outcomes, recovery bars, capacity, early openings, all links and local rises')
 await reset.click()
 await check(original,'ready')
 await choose('capacity').click()
 await el('[data-layout-back]').click()
 assert.equal(await el('[data-crew-plan=ready]').getAttribute('aria-pressed'),'true')
 assert.ok(await el('[data-open-layouts]').evaluate(n=>n===document.activeElement))
 await el('[data-rain-duration]').selectOption('330')
 await el('[data-rain-intensity]').selectOption('50')
 await el('[data-delay]').press('End')
 await el('[data-open-layouts]').click()
 await grid.waitFor()
 await fixedScenario(false)
 await check(original,'ready')
 await choose('outlet').click()
 await el('[data-layout-back]').click()
 assert.equal(await el('[data-delay]').inputValue(),'120')
 assert.equal(await el('[data-rain-duration]').inputValue(),'330')
 assert.equal(await el('[data-rain-intensity]').inputValue(),'50')
 assert.equal(await el('[data-crew-plan=outlet]').getAttribute('aria-pressed'),'true')
 await el('[data-delay-back]').click()
 assert.ok(await el('[data-open-delay]').evaluate(n=>n===document.activeElement))
 console.log('PASS return focus, repair order, independent rain and delay')
 await page.setViewportSize({width:375,height:812})
 await page.goto(origin+'/?view=map&study=crews')
 await el('[data-rain-duration]').selectOption('330')
 await el('[data-rain-intensity]').selectOption('50')
 await el('[data-delay]').press('End')
 await el('[data-open-layouts]').tap()
 await grid.waitFor()
 await fixedScenario(true)
 await fits()
 await el('[data-layout-back]').tap()
 assert.equal(await el('[data-delay]').inputValue(),'120')
 assert.equal(await el('[data-rain-duration]').inputValue(),'330')
 assert.equal(await el('[data-rain-intensity]').inputValue(),'50')
 console.log('PASS fixed-scenario notices in both languages, signed changes and restored weather')
 await page.goto(origin+'/?view=map&study=layouts&plan=capacity&outlet=650&recovery=0')
 await grid.waitFor()
 await check(narrow,'capacity',true,0)
 await recovery(50).tap()
 await check(narrow,'capacity',true,50)
 await fits()
 await snap('repair-phone')
 await recovery(100).tap()
 await check(narrow,'capacity',true)
 await fits()
 await snap('capacity-phone')
 await redirect(0).tap()
 await choose('ready').tap()
 await check(data.layouts.find(r=>r.outletMm===650&&r.to[0]===1),'ready',true)
 await snap('phone')
 await fits()
 await page.setViewportSize({width:320,height:568})
 await fits()
 await recovery(75).tap()
 await fits()
 await reset.tap()
 await check(original,'ready',true)
 await choose('capacity').tap()
 await redirect(5).tap()
 await check(data.layouts.find(r=>r.outletMm===870&&r.to[5]===6&&r.to.every((j,i)=>i===5||j===original.to[i])),'capacity',true)
 await fits()
 await page.setViewportSize({width:640,height:360})
 await fits()
 await el('[data-close]').tap()
 // An invalid aggregate must leave the rest of the preview usable.
 const asset=/\/static\/crew-layouts-[\w-]+\.json$/
 let requests=0
 await page.route(asset,route=>{requests++;return route.fulfill({json:{layouts:[]}})})
 await page.goto(origin+'/?view=map&lang=en&study=crews')
 await el('[data-open-layouts]').waitFor()
 assert.equal(requests,0)
 await el('[data-open-layouts]').click()
 await el('[data-retry-layouts]').waitFor()
 assert.equal(requests,1)
 await page.unroute(asset)
 await el('[data-retry-layouts]').click()
 await grid.waitFor()
 await check(original,'outlet')
 await page.goto(origin+'/?view=map&lang=en&study=layouts&outlet=650&recovery=123')
 await grid.waitFor()
 await check(narrow,'outlet')
 console.log('PASS on-demand loading, retry, recovery link and invalid percentage fallback')
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 assert.deepEqual(posts,[])
 console.log('PASS Chinese map, touch, portrait, landscape and no submissions')
}finally{await context.close()}
