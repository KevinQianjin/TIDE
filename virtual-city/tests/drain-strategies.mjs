/** Read-only comparison of the published localisation trials in both views. */
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import {launch,origin,root} from './browser.mjs'
import {setRange} from './ui-steps.mjs'

assert(process.env.BBX_TEST_URL)
const {light}=JSON.parse(fs.readFileSync(path.join(root,'reports/economy-holdout.json'),'utf8'))
const {context,page,errors,external,snap}=await launch(1280,800,{hasTouch:true,reducedMotion:'reduce'})
const posts=[]
page.on('request',r=>{if(r.method()==='POST')posts.push(r.url())})
const el=q=>page.locator(q)
const click=q=>el(q).click()
const cases=['all','4-12',...Array.from({length:12},(_,i)=>(i+1)+'-'+(i+1))]
const num=n=>n.toLocaleString('en-US')
const policies=['pulsed','limited','previous']
async function open(){
 await click('[data-menu]')
 await click('[data-strategies]')
 await el('[data-strategy-study]').waitFor()
}
async function inspect(count,metric){
 const expected=policies.map(id=>{
   const row=count==='all'?light[id]:light[id].count[count]
   const score=metric==='visits'?(row.visits/row.n).toFixed(2):num(100*row[metric]/row.n)+'%'
   return {id,score,counts:[row.exact,row.wrong,row.abstain].map(num)}
 })
 const actual=await el('[data-policy]').evaluateAll(nodes=>nodes.map(node=>({
   id:node.dataset.policy,score:node.querySelector('[data-score]').textContent,
   counts:[...node.querySelectorAll('.studyCounts span')].map(s=>s.textContent.split(' ')[0])
 })))
 assert.deepEqual(actual,expected,count+' '+metric)
 // Measure the rendered length. CSS serializes percentage styles with
 // fewer digits than the original calculation.
 const widths=await el('.studyTrack').evaluateAll(tracks=>tracks.map(track=>
   [track.getBoundingClientRect().width,track.firstElementChild.getBoundingClientRect().width]))
 assert.equal(widths.length,policies.length)
 widths.forEach(([track,bar],i)=>{
   const data=light[policies[i]]
   const row=count==='all'?data:data.count[count]
   const ratio=row[metric]/row.n/(metric==='visits'?light.previous.max:1)
   assert.ok(track>0&&Math.abs(track*ratio-bar)<0.1,[count,metric,policies[i],track,bar,ratio].join(' '))
 })
 const full=light.pulsed
 assert.ok((await el('[data-cases]').innerText()).includes(num(count==='all'?full.n:full.count[count].n)))
}
async function fits(){
 assert.deepEqual(await el('.sheetBody').evaluate(body=>{
   const r=body.getBoundingClientRect()
   return [body.scrollWidth<=body.clientWidth+1,r.left>=0,r.right<=innerWidth+1,r.top>=-1,r.bottom<=innerHeight+1]
 }),[true,true,true,true,true])
}
try{
 page.setDefaultTimeout(18000)
 await page.goto(origin+'/?lang=en')
 await el('canvas.city[data-city-ready]').waitFor({timeout:75000})
 await open()
 await page.getByRole('dialog',{name:'Drain strategies'}).waitFor()
 await fits()
 await snap('strategies-all')
 await click('[data-study-jump]')
 await click('[data-metric=exact]')
 await inspect('4-12','exact')
 await snap('strategies-dense')
 await click('[data-study-jump]')
 assert.equal(await el('[data-cohort]').inputValue(),'all')
 for(const metric of ['visits','exact','abstain']){
   await click('[data-metric='+metric+']')
   for(const count of cases){
     await el('[data-cohort]').selectOption(count)
     await inspect(count,metric)
   }
 }
 await page.keyboard.press('Escape')
 await el('[data-strategy-study]').waitFor({state:'detached'})
 assert.deepEqual(posts,[])
 console.log('PASS all',cases.length,'case groups and all metrics match the three published strategy summaries')
 await page.setViewportSize({width:375,height:812})
 await page.goto(origin+'/?view=map&study=drains')
 await page.getByRole('dialog',{name:'雨水渠檢查策略'}).waitFor()
 await inspect('all','visits')
 await el('[data-close]').tap()
 assert.deepEqual(posts,[])
 await page.goto(origin+'/?view=map')
 await el('[data-dock=drains]').tap()
 await el('[data-rain]:enabled').waitFor()
 await el('[data-manhole=D10]').tap()
 await setRange(page,'[data-clog]',64)
 const setup=await el('[data-clog]').inputValue()
 assert.equal(setup,'64')
 const before=posts.slice()
 await open()
 await page.getByRole('dialog',{name:'雨水渠檢查策略'}).waitFor()
 assert.equal(await el('[data-cohort]').inputValue(),'all')
 await el('[data-cohort]').selectOption('10-10')
 await el('[data-metric=abstain]').tap()
 await inspect('10-10','abstain')
 await fits()
 await snap('strategies-phone')
 await page.setViewportSize({width:320,height:568})
 await el('.studySource summary').tap()
 await fits()
 await page.setViewportSize({width:640,height:360})
 await fits()
 await el('[data-close]').tap()
 await el('[data-manhole=D10][data-configured]').waitFor()
 assert.equal(await el('[data-clog]').inputValue(),setup)
 assert.deepEqual(posts,before)
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 console.log('PASS Chinese mobile map, compact viewports, unchanged drain setup and no comparison requests')
}finally{await context.close()}
