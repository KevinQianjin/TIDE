/** Read-only comparisons of the published localisation and service studies. */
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
const report=name=>fs.readFileSync(path.join(root,'reports',name),'utf8')
const service={...JSON.parse(report('economy-service.json')),previous:JSON.parse(report('service.json')).light}
// Check filters independently against the flat published exports. For the
// whole cohort, also reconcile with the official JSON service summaries.
function trials(file){
 const [head,...rows]=report(file).trim().split(/\r?\n/)
 const keys=head.split(',')
 return rows.map(line=>{
   const cells=line.split(',')
   const get=k=>cells[keys.indexOf(k)]
   return {task:get('task'),id:get('policy')??'previous',count:+get('count'),complete:+get('remaining')===0,
     caseId:get('id'),wait:get('option')==='wait',
     flag:+get('flag')===1,visits:+get('visits'),peak:+get('afterCm'),before:+get('untreatedCm')}
 }).filter(row=>row.task==='light')
}
const jobs=trials('service.csv').concat(trials('economy-service.csv'))
async function open(){
 await click('[data-menu]')
 await click('[data-strategies]')
 await el('[data-strategy-study]').waitFor()
}
async function inspect(count,metric){
 const ranges=[]
 const expected=policies.map(id=>{
   const row=count==='all'?light[id]:light[id].count[count]
   ranges.push(metric==='visits'?row.mean95:metric==='exact'?row.wilson95:rateBounds(row.abstain,row.n))
   const score=metric==='visits'?(row.visits/row.n).toFixed(2):num(100*row[metric]/row.n)+'%'
   return {id,score,counts:[row.exact,row.wrong,row.abstain].map(num)}
 })
 const fractions=policies.map(id=>{
   const row=count==='all'?light[id]:light[id].count[count]
   return row[metric]/row.n/(metric==='visits'?light.previous.max:1)
 })
 const full=light.pulsed
 await chart(count,metric,expected,fractions,count==='all'?full.n:full.count[count].n,ranges)
}
function rateBounds(k,n){
 const z=1.959963984540054
 const middle=k+z*z/2,delta=z*Math.sqrt(k*(n-k)/n+z*z/4)
 return [middle-delta,middle+delta].map(v=>Number((v/(n+z*z)).toFixed(7)))
}
async function inspectRepairs(count,metric){
 const [lo,hi]=count==='all'?[1,12]:count.split('-').map(Number)
 const rows=jobs.filter(j=>j.count>=lo&&j.count<=hi)
 const n=rows.length/policies.length
 const before=rows.reduce((s,r)=>s+r.before,0)/rows.length
 const fractions=[],ranges=[]
 const scale=parseFloat(await el('.studyAxis span').last().textContent())
 if(metric==='peak')assert.ok(scale>=before)
 const expected=policies.map(id=>{
   const group=rows.filter(j=>j.id===id)
   assert.equal(group.length,n)
   const complete=group.filter(j=>j.complete).length
   const agreed=group.filter(j=>j.complete!==j.flag).length
   const visits=group.reduce((s,r)=>s+r.visits,0)/n
   const peak=group.reduce((s,r)=>s+r.peak,0)/n
   if(count==='all'){
     const summary=service[id]
     assert.deepEqual([n,complete,agreed,visits],[summary.n,summary.complete,summary.postCheckAgreement,summary.meanVisits])
     assert.ok(Math.abs(summary.peakAfter-peak)<1e-7&&Math.abs(summary.peakBefore-before)<1e-7)
   }
   fractions.push(metric==='complete'?complete/n:metric==='peak'?peak/scale:visits/light.previous.max)
   if(metric==='complete')ranges.push(rateBounds(complete,n))
   const score=metric==='complete'?num(100*complete/n)+'%':metric==='peak'?peak.toFixed(2)+' cm':visits.toFixed(2)
   return {id,score,counts:[complete,n-complete,agreed].map(num)}
 })
 if(metric==='peak')assert.ok((await el('.studyNote').innerText()).includes(before.toFixed(2)+' cm'))
 await checkWaiting(rows,metric)
 await chart(count,metric,expected,fractions,n,ranges)
}
async function checkWaiting(rows,metric){
 const limited=rows.filter(j=>j.id==='limited'),waits=limited.filter(j=>j.wait)
 const note=el('[data-wait-comparison]')
 if(metric==='complete'||!waits.length){
   assert.equal(await note.count(),0)
   return
 }
 const full=j=>rows.find(r=>r.id==='pulsed'&&r.caseId===j.caseId)
 const text=await note.textContent()
 const values=text.match(/[+\-]?\d+(?:\.\d+)?/g).map(Number)
 const n=waits.length
 if(metric==='visits'){
   const saved=group=>group.reduce((s,j)=>s+full(j).visits-j.visits,0)
   const mean=Number((saved(limited)/limited.length).toFixed(2))
   const a=saved(waits),b=saved(limited.filter(j=>!j.wait))
   assert.deepEqual(values,text.includes('限額')?[mean,n,a,b]:[mean,a,n,b])
 }else{
   const higher=waits.filter(j=>j.peak>full(j).peak).length
   const mean=Number((waits.reduce((s,j)=>s+(j.peak-full(j).peak),0)/n).toFixed(2))
   assert.deepEqual(values,text.includes('限額')?[n,higher,n,mean]:[higher,n,mean,n])
 }
}
async function chart(count,metric,expected,fractions,n,ranges){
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
   const ratio=fractions[i]
   assert.ok(track>0&&Math.abs(track*ratio-bar)<0.1,[count,metric,policies[i],track,bar,ratio].join(' '))
 })
 assert.equal(await el('[data-cases] b').textContent(),num(n))
 const enabled=await el('[data-ranges]').isChecked()
 if(!enabled){
   assert.equal(await el('.studyWhisker,[data-range]').count(),0)
   return
 }
 const scale=metric==='visits'?light.previous.max:metric==='peak'?parseFloat(await el('.studyAxis span').last().textContent()):1
 const intervals=await el('[data-policy]').evaluateAll(nodes=>nodes.map(node=>{
   const track=node.querySelector('.studyTrack').getBoundingClientRect()
   const whisker=node.querySelector('.studyWhisker')?.getBoundingClientRect()
   return {label:node.querySelector('[data-range]').textContent,
     ends:whisker?[(whisker.left-track.left)/track.width,(whisker.right-track.left)/track.width]:null}
 }))
 intervals.forEach(({label,ends},i)=>{
   const bounds=ranges[i]
   if(!ends){
     assert.equal(metric,'visits')
     if(bounds)assert.equal(bounds[0],bounds[1])
     assert.match(label,/No observed spread|未見變異/)
     return
   }
   assert.ok(ends[0]>=-0.0002&&ends[1]<=1.0002)
   assert.ok(ends[0]<=fractions[i]+0.0002&&ends[1]>=fractions[i]-0.0002)
   const values=label.split('–').map(parseFloat)
   assert.equal(values.length,2)
   for(const j of [0,1]){
     if(bounds)assert.ok(Math.abs(ends[j]-bounds[j]/scale)<0.0002)
     const value=values[j]/(scale===1?100:scale)
     assert.ok(Math.abs(ends[j]-value)<0.0015)
   }
 })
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
 await click('[data-study=repairs]')
 await inspectRepairs('12-12','complete')
 await click('[data-study=locations]')
 await inspect('12-12','abstain')
 await click('[data-study=repairs]')
 for(const metric of ['complete','visits','peak']){
   await click('[data-metric='+metric+']')
   for(const count of cases){
     await el('[data-cohort]').selectOption(count)
     await inspectRepairs(count,metric)
     if(count==='all')await snap(metric==='complete'?'repairs-all':'repairs-'+metric)
   }
 }
 await el('[data-cohort]').selectOption('11-11')
 await click('[data-metric=complete]')
 await inspectRepairs('11-11','complete')
 assert.match(await el('[data-small-sample]').textContent(),/5 cases.*20 percentage points/)
 assert.equal(await el('[data-policy=pulsed] [data-range]').textContent(),'56.552%–100%')
 await snap('repairs-small')
 await el('[data-ranges]').uncheck()
 await inspectRepairs('11-11','complete')
 await click('[data-study=locations]')
 await inspect('11-11','abstain')
 await el('[data-ranges]').focus()
 await page.keyboard.press('Space')
 assert.ok(await el('[data-ranges]').isChecked())
 await inspect('11-11','abstain')
 console.log('PASS interval bounds, small-sample warning and keyboard toggle')
 console.log('PASS matched visits and peak changes for waits, including ties and groups without waits')
 await fits()
 console.log('PASS clearance, rechecks, visits and peak depths across',cases.length,'groups match the service trials')
 await page.keyboard.press('Escape')
 await el('[data-strategy-study]').waitFor({state:'detached'})
 assert.deepEqual(posts,[])
 console.log('PASS all',cases.length,'case groups and all metrics match the three published strategy summaries')
 await page.setViewportSize({width:375,height:812})
 await page.goto(origin+'/?view=map&study=repairs')
 await el('[data-study=repairs][aria-pressed=true]').waitFor()
 await inspectRepairs('all','complete')
 await el('[data-study-jump]').tap()
 await el('[data-metric=peak]').tap()
 await inspectRepairs('4-12','peak')
 await fits()
 await snap('repairs-phone')
 await el('[data-close]').tap()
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
 await el('[data-study=repairs]').tap()
 await inspectRepairs('10-10','complete')
 await el('[data-ranges]').tap()
 await inspectRepairs('10-10','complete')
 await el('[data-ranges]').tap()
 await fits()
 await el('[data-metric=visits]').tap()
 await inspectRepairs('10-10','visits')
 await fits()
 await el('[data-metric=peak]').tap()
 await inspectRepairs('10-10','peak')
 await fits()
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
