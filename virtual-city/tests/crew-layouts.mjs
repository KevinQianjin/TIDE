/** Exercise every displayed layout through the same controls as a visitor. */
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {launch,origin} from './browser.mjs'

assert(process.env.BBX_TEST_URL)
const data=JSON.parse(readFileSync(new URL('../experiments/crew-layouts.json',import.meta.url),'utf8'))
const {context,page,errors,external,snap}=await launch(1280,900,{hasTouch:true,reducedMotion:'reduce'})
const el=q=>page.locator(q)
const grid=el('[data-layout-study]')
const choose=key=>el('[data-layout-plan='+key+']')
const width=mm=>el('[data-outlet-mm="'+mm+'"]')
const code=i=>i===12?'OUT':'D'+String(i+1).padStart(2,'0')
const redirect=i=>el('[data-redirect='+code(i)+']')
const posts=[]
page.on('request',r=>{if(r.method()==='POST')posts.push(r.url())})

async function check(row,plan,cn=false){
 const state=await grid.evaluate(node=>{
   const all=q=>[...node.querySelectorAll(q)]
   return {
     plan:node.querySelector('[data-layout-plan][aria-pressed=true]').dataset.layoutPlan,
     width:node.querySelector('[data-outlet-mm][aria-pressed=true]').dataset.outletMm,
     early:all('[data-early]').map(b=>[b.firstChild.textContent,Number(b.dataset.early)]),
     gauges:all('.layoutCapacity strong').map(n=>n.textContent),
     limited:node.querySelector('.layoutCapacity')?.dataset.insufficient,
     tradeoff:node.querySelector('[data-tradeoff]')?.textContent,
     earlyList:node.querySelector('[data-early-list] b')?.textContent,
     links:all('[data-layout-pipe]').map(g=>g.dataset.layoutPipe),
     counts:all('[data-rise-at]').map(b=>[b.dataset.riseAt,Number(b.textContent)]),
     cells:all('td').map(td=>td.textContent),
     finding:node.querySelector('[data-layout-finding]').textContent,
     warning:node.querySelector('[data-layout-finding]').dataset.rise
   }
 })
 const base=row.together,result=row[plan]
 const cheaper=plan==='capacity'&&(row.outlet.meanPeakCm<result.meanPeakCm||row.outlet.meanSpillM3<result.meanSpillM3)
 assert.equal(!!state.tradeoff,cheaper)
 if(cheaper)assert.equal(Number(state.tradeoff.match(/\d+/)[0]),row.outlet.higherInlets)
 assert.equal(state.plan,plan)
 if(plan==='capacity'){
   assert.deepEqual(state.gauges,[result.outletCapacityM3s,result.outletBoundM3s].map(v=>v.toFixed(3)+' m³/s'))
   assert.equal(state.limited,String(result.outletCapacityM3s<result.outletBoundM3s))
   const early=result.earlyByInlet.flatMap((v,i)=>v?[[code(i),v]]:[])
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
async function fits(){
 assert.ok(await el('.sheetBody').evaluate(n=>n.scrollWidth<=n.clientWidth+1))
 assert.ok(await grid.evaluate(n=>[...n.querySelectorAll('.studyMetrics button,.delayNav button,td')].every(b=>b.scrollWidth<=b.clientWidth+1)))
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
 await snap('narrow')
 await choose('capacity').click()
 await check(narrow,'capacity')
 await fits()
 await snap('capacity')
 await reset.click()
 await check(original,'capacity')
 await redirect(5).press('Enter')
 await snap('redirected')
 await reset.click()
 const editable=data.options.flatMap((opts,i)=>opts.length===2?[i]:[])
 assert.deepEqual(await el('[data-redirect]').evaluateAll(bs=>bs.map(b=>b.dataset.redirect)),editable.map(code))
 const visited=new Set()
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
       await check(row,plan)
     }
   }
 }
 assert.equal(visited.size,data.layouts.length)
 console.log('PASS',visited.size,'configurations and',visited.size*3,'paired outcomes, capacity, early openings, all links and local rises')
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
 await page.goto(origin+'/?view=map&study=layouts&plan=capacity&outlet=650')
 await grid.waitFor()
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
 await reset.tap()
 await check(original,'ready',true)
 await choose('capacity').tap()
 await redirect(5).tap()
 await check(data.layouts.find(r=>r.outletMm===870&&r.to[5]===6&&r.to.every((j,i)=>i===5||j===original.to[i])),'capacity',true)
 await fits()
 await page.setViewportSize({width:640,height:360})
 await fits()
 await el('[data-close]').tap()
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 assert.deepEqual(posts,[])
 console.log('PASS Chinese map, touch, portrait, landscape and no submissions')
}finally{await context.close()}
