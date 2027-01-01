/** Compare the rendered storm chart and table with the public service exports. */
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {launch,origin} from './browser.mjs'
import {setRange} from './ui-steps.mjs'

assert(process.env.BBX_TEST_URL)
const policies=['pulsed','limited','previous']
const data=new Map()
for(const file of ['service.csv','economy-service.csv']){
 const [head,...rows]=readFileSync(new URL('../reports/'+file,import.meta.url),'utf8').trim().split(/\r?\n/)
 const keys=head.split(',')
 for(const line of rows){
   const fields=line.split(','),read=k=>fields[keys.indexOf(k)]
   if(read('task')!=='light')continue
   const id=Number(read('id'))
   const storm=data.get(id)??{id,clogs:+read('count')}
   storm[read('policy')??'previous']={visits:+read('visits'),left:+read('remaining'),peak:+read('afterCm'),method:read('option')}
   data.set(id,storm)
 }
}
const storms=[...data.values()].sort((a,b)=>b.limited.peak-a.limited.peak||a.pulsed.peak-b.pulsed.peak||a.id-b.id)
const waits=storms.filter(r=>r.limited.method==='wait')
const {context,page,snap,errors,external}=await launch(1280,800,{hasTouch:true,reducedMotion:'reduce'})
const posts=[]
page.on('request',r=>{if(r.method()==='POST')posts.push(r.url())})
const el=q=>page.locator(q)
const slider='[data-storm-rank]',only='[data-waits-only]'
const select=el('[data-cohort]')
async function fits(){
 assert.ok(await el('.sheetBody').evaluate(body=>{
   const r=body.getBoundingClientRect()
   return body.scrollWidth<=body.clientWidth+1&&r.left>=-1&&r.right<=innerWidth+1&&r.top>=-1&&r.bottom<=innerHeight+1
 }))
}
async function chart(rows){
 const result=await el('.stormPlot').evaluate(p=>{
   const bars=Array.from(p.querySelectorAll('span'))
   const total=p.querySelector('.stormColumns').getBoundingClientRect().height
   return bars.map(b=>[b.dataset.waited,b.firstElementChild.getBoundingClientRect().height/total])
 })
 assert.equal(result.length,rows.length)
 const top=Math.max(2,Math.ceil(rows[0].limited.peak/2)*2)
 result.forEach(([wait,h],i)=>{
   assert.equal(wait,String(rows[i].limited.method==='wait'))
   assert.ok(Math.abs(h-rows[i].limited.peak/top)<.0004)
 })
}
async function inspect(rows,i,cn=false){
 const row=rows[i],labels=cn?{wait:'暫不疏通',jet:'高壓沖洗',pump:'清淤加抽水'}:{wait:'Wait',jet:'Jet flushing',pump:'Clear + pump'}
 const actual=await el('.stormStudy').evaluate(s=>{
   const rank=s.querySelector('input')
   return {rank:+rank.value,max:+rank.max,depth:s.querySelector('[data-storm-depth]').textContent,
     index:[...s.querySelectorAll('.stormColumns span')].findIndex(b=>b.dataset.current==='true'),
     clogs:parseInt(s.querySelector('[data-storm-clogs]').textContent),
     table:[...s.querySelectorAll('tbody tr')].map(r=>[r.dataset.stormPolicy,r.querySelector('small').textContent,
       ...[...r.querySelectorAll('td')].map(c=>c.textContent)])}
 })
 const expected=policies.map(p=>[p,labels[row[p].method],String(row[p].visits),String(row[p].left),row[p].peak.toFixed(3)])
 assert.deepEqual(actual,{rank:i+1,max:rows.length,index:i,clogs:row.clogs,depth:row.limited.peak.toFixed(3)+' cm',table:expected})
}
async function pick(rows,i){
 const box=await el(slider).boundingBox()
 await page.touchscreen.tap(box.x+box.width*(i+.5)/rows.length,box.y+box.height/2)
 assert.equal(await el(slider).inputValue(),String(i+1))
}
try{
 page.setDefaultTimeout(16000)
 await page.goto(origin+'/?lang=en&study=storms')
 await el('[data-study=storms][aria-pressed=true]').waitFor()
 await el('canvas.city[data-city-ready]').waitFor({timeout:75000})
 await fits()
 await chart(waits)
 await inspect(waits,0)
 assert.ok(await el(only).isChecked())
 assert.ok(await el('[data-storm-prev]').isDisabled())
 await snap('storms')
 await el(slider).focus()
 await page.keyboard.press('ArrowRight')
 await inspect(waits,1)
 await page.keyboard.press('End')
 await inspect(waits,waits.length-1)
 assert.ok(await el('[data-storm-next]').isDisabled())
 assert.match(await el('[data-storm-finding]').textContent(),/peaks tied.*inlets clogged/)
 await snap('tied')
 await page.keyboard.press('Home')
 await inspect(waits,0)
 await el('[data-storm-next]').click()
 await inspect(waits,1)
 await el('[data-storm-prev]').click()
 await inspect(waits,0)
 await pick(waits,7)
 await inspect(waits,7)
 const box=await el(slider).boundingBox()
 await page.mouse.move(box.x+box.width/2,box.y+box.height/2)
 await page.mouse.down()
 await page.mouse.move(box.x+box.width-2,box.y+box.height/2,{steps:5})
 await page.mouse.up()
 await inspect(waits,waits.length-1)
 console.log('PASS direct entry, arrows, Home, End, touch, drag, tied peaks and remaining clogs')
 await el(only).uncheck()
 await chart(storms)
 await inspect(storms,storms.indexOf(waits.at(-1)))
 await el(only).check()
 await inspect(waits,waits.length-1)
 await el(only).uncheck()
 await el(slider).press('Home')
 await inspect(storms,0)
 assert.notEqual(storms[0].limited.method,'wait')
 await el(only).check()
 await inspect(waits,0)
 await el(only).uncheck()
 await inspect(storms,storms.indexOf(waits[0]))
 await el(slider).press('Home')
 await snap('all')
 for(let i=1;i<storms.length;i++){
   await setRange(page,slider,i+1)
   await inspect(storms,i)
 }
 console.log('PASS all',storms.length,'ranked storms, method, visits, clogs left and peak for each policy')
 await el(only).check()
 for(const key of ['4-12',...Array.from({length:12},(_,i)=>(i+1)+'-'+(i+1))]){
   const [lo,hi]=key.split('-').map(Number)
   const group=storms.filter(r=>lo<=r.clogs&&r.clogs<=hi)
   const subset=group.filter(r=>r.limited.method==='wait')
   const shown=subset.length?subset:group
   await select.selectOption(key)
   assert.equal(await el(only).isDisabled(),!subset.length)
   assert.equal(await el(only).isChecked(),!!subset.length)
   await chart(shown)
   await inspect(shown,0)
   await pick(shown,shown.length-1)
   await inspect(shown,shown.length-1)
 }
 await el('[data-study=repairs]').click()
 assert.equal(await select.inputValue(),'12-12')
 await el('[data-metric=peak]').click()
 await el('[data-study=storms]').click()
 const dozen=waits.filter(r=>r.clogs===12)
 await inspect(dozen,dozen.length-1)
 await el('[data-study=repairs]').click()
 await el('[data-metric=peak][aria-pressed=true]').waitFor()
 await page.keyboard.press('Escape')
 await el('[data-strategy-study]').waitFor({state:'detached'})
 console.log('PASS wait filters, empty wait groups, rank reset and return to the selected repair metric')
 await page.setViewportSize({width:375,height:812})
 await page.goto(origin+'/?view=map&study=storms')
 await page.getByRole('dialog',{name:'雨水渠檢查策略'}).waitFor()
 await pick(waits,2)
 await inspect(waits,2,true)
 await fits()
 await snap('phone')
 await page.setViewportSize({width:320,height:568})
 await select.selectOption('11-11')
 const three=waits.filter(r=>r.clogs===11)
 await pick(three,2)
 await inspect(three,2,true)
 await fits()
 await el('.studySource summary').tap()
 await fits()
 await page.setViewportSize({width:640,height:360})
 await fits()
 await el('[data-close]').tap()
 assert.deepEqual(posts,[])
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 console.log('PASS Chinese map, small touch targets, portrait and landscape, no scenario submissions')
}finally{await context.close()}
