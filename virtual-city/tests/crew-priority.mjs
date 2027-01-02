/** Run after experiments/crew_priority.py --demo. Offline browser verification. */
import {launch,root} from './browser.mjs'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import path from 'node:path'
import {pathToFileURL} from 'node:url'

const csv=readFileSync(new URL('../experiments/crew-priority.csv',import.meta.url),'utf8').trim().split(/\r?\n/)
const fields=csv.shift().split(',')
const rows=csv.map(line=>Object.fromEntries(line.split(',').map((v,i)=>[fields[i],v])))
const file=path.join(root,'.work','TIDE-crew-priority.html')
const {context,page,errors,external}=await launch(1240,940,{hasTouch:true})
try{
 await context.setOffline(true)
 await page.goto(pathToFileURL(file).href)
 const el=id=>page.locator('#'+id)
 await page.locator('#timeline span').first().waitFor()
 const count=await page.evaluate(records=>{
  const data=JSON.parse(document.getElementById('data').textContent)
  if(data.rows.length!==records.length)throw Error('Incomplete export')
  let checked=0
  for(const [j,row] of records.entries()){
   for(const [key,x] of Object.entries(data.rows[j])){
    const expected=row[key]
    if(typeof x==='number'?x!==+expected:x!==expected)throw Error('CSV mismatch '+j+' / '+key)
   }
   const k=data.rules.indexOf(row.rule)
   let n=0,changed=0,rejected=0,late=0,max=0,volume=0,depth=0,lower=0,higher=0
   for(const c of data.cases[row.load]){
    if(c.percent!==+row.remaining||(c.group==='pair')!==(row.cohort==='pair'))continue
    n+=c.count
    const delta=c.hits.map(i=>c.clocks[k][i]-c.clocks[0][i])
    const extra=Math.max(0,...delta)
    if(row.capS!=='none'&&extra>+row.capS){
     rejected+=c.count
     continue
    }
    if(extra>0)late+=c.count
    if(delta.some(x=>x!==0))changed+=c.count
    max=Math.max(max,extra)
    const v=c.volume[k]-c.volume[0],p=c.peak[k]-c.peak[0]
    volume+=c.count*v
    depth+=c.count*p
    if(v< -1e-8&&p< -1e-6)lower+=c.count
    if(v>1e-8&&p>1e-6)higher+=c.count
   }
   if(n!==+row.multi||changed!==+row.changed||late!==+row.later||max!==+row.maxDelayS||
      rejected!==+row.fallback||lower!==+row.bothLower||higher!==+row.bothHigher)
    throw Error('Queue totals changed '+j)
   for(const [prefix,denom,tol] of [['multi',n,5.1e-7],['all',+row.trials,5.1e-10]]){
    if(Math.abs(volume/denom-row[prefix+'DeltaM3'])>tol||Math.abs(depth/denom-row[prefix+'DeltaMm'])>tol)
     throw Error('Paired mean changed '+j)
   }
   checked++
  }
  return checked
 },rows)
 assert.match(await el('caseNote').innerText(),/D11 \/ D09/)
 assert.match(await el('schedule').innerText(),/D05 → D11.*D05 → D09/)
 assert.equal(await el('volume').innerText(),'11.538 → 6.404')
 await el('limit').selectOption('45')
 assert.match(await el('status').innerText(),/Original queue kept/)
 assert.equal(await el('volume').innerText(),'11.538 → 11.538')
 await el('limit').selectOption('60')
 assert.equal(await el('volume').innerText(),'11.538 → 6.404')
 await page.locator('[data-rule=feeder]').press('Enter')
 assert.ok(await page.evaluate(()=>document.activeElement.dataset.rule==='feeder'))
 await el('example').selectOption({index:1})
 await el('lang').tap()
 assert.equal(await el('example').inputValue(),'1')
 assert.equal(await el('limit').inputValue(),'60')
 assert.match(await el('caseTitle').innerText(),/報告/)
 let states=0
 for(const width of [320,1240]){
  await page.setViewportSize({width,height:880})
  for(const lang of ['en','zh-Hant']){
   await el('lang').tap()
   assert.equal(await page.locator('html').getAttribute('lang'),lang)
   states+=await page.evaluate(records=>{
    const get=id=>document.getElementById(id)
    const num=x=>Number(x.textContent.replaceAll(',','').replace('−','-'))
    let count=0
    for(const row of records){
     let reset=false
     for(const [id,value] of [['orders',row.cohort],['storm',row.load],['capacity',row.remaining],['limit',row.capS]]){
      const item=get(id)
      if(item.value===value)continue
      item.value=value
      if(id!=='limit')reset=true
     }
     if(reset)get('orders').dispatchEvent(new Event('change'))
     const choice=document.querySelector('[data-rule="'+row.rule+'"]')
     choice.click()
     if(choice.ariaPressed!=='true')throw Error('Wrong selection')
     const values=choice.querySelectorAll('strong')
     for(const [i,x] of [+row.multiDeltaM3,+row.multiDeltaMm].entries()){
      const precision=Math.abs(x)<.001?6:3
      if(num(values[i])!==Math.sign(x)*Number(Math.abs(x).toFixed(precision)))throw Error('Wrong displayed mean')
     }
     const effects=get('effects').querySelectorAll('b')
     for(const [i,key] of ['bothLower','bothHigher','later'].entries())
      if(num(effects[i])!==+row[key])throw Error('Wrong count '+key)
     if(parseInt(effects[3].textContent)!==+row.maxDelayS)throw Error('Delay mismatch')
     if(document.documentElement.scrollWidth>innerWidth)throw Error('Page overflow')
     for(const node of document.querySelectorAll('strong,#choices button,#event')){
      if(node.scrollWidth>node.clientWidth+1)throw Error('Overflow '+node.textContent)
     }
     count++
    }
    return count
   },rows)
  }
 }
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 console.log('PASS',count,'recomputed CSV comparisons,',states,'rendered states, keyboard, touch, offline')
}finally{await context.close()}
