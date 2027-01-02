/** Run after experiments/crew_weather.py --demo. No server or internet needed. */
import {launch,root} from './browser.mjs'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import path from 'node:path'
import {pathToFileURL} from 'node:url'

const file=path.join(root,'.work','TIDE-crew-weather.html')
const csv=readFileSync(new URL('../experiments/crew-weather.csv',import.meta.url),'utf8').trim().split(/\r?\n/)
const keys=csv.shift().split(',')
const records=csv.map(line=>Object.fromEntries(line.split(',').map((s,i)=>[keys[i],s])))
const {context,page,errors,external}=await launch(1240,940,{hasTouch:true})
try{
 await context.setOffline(true)
 await page.goto(pathToFileURL(file).href)
 const el=id=>page.locator('#'+id)
 await page.locator('#policies tr').first().waitFor()
 const data=JSON.parse(await el('data').textContent())
 assert.equal(data.results.length,records.length)
 for(const [i,row] of records.entries()){
  for(const [key,value] of Object.entries(row)){
   const actual=data.results[i][key]
   assert.ok(typeof actual==='number'?actual===+value:actual===value,key+' changed at row '+i)
  }
 }
 assert.equal(await page.locator('#pipes path').count(),data.links.filter(j=>j<data.links.length).length)
 assert.match(await el('station').innerText(),/D10/)
 assert.equal(await el('meanValue').innerText(),'0.00 L/s')
 assert.ok(parseFloat(await el('localValue').innerText())>0)
 const east=page.locator('[data-load=east]')
 await east.press('Enter')
 assert.ok(await east.evaluate(b=>document.activeElement===b&&b.ariaPressed==='true'))
 assert.match(await el('station').innerText(),/D11/)
 assert.equal(await el('localValue').innerText(),'0.00 L/s')
 const conditions=await el('conditions').innerText()
 await page.locator('[data-capacity="35"]').tap()
 assert.equal(await el('conditions').innerText(),conditions)
 assert.ok(parseFloat(await el('localValue').innerText())>0)
 const metrics=await el('spill').innerText()
 await page.locator('[data-site=D03]').tap()
 assert.match(await el('station').innerText(),/D03/)
 assert.equal(await el('spill').innerText(),metrics)
 await el('orders').selectOption('onRoute')
 await el('lang').tap()
 assert.equal(await el('orders').inputValue(),'onRoute')
 assert.match(await el('station').innerText(),/D03/)
 assert.match(await el('title').innerText(),/雨量/)
 await el('lang').tap()
 await el('question').tap()
 assert.equal(await el('omit').isVisible(),true)
 let states=0
 for(const width of [1240,320]){
  await page.setViewportSize({width,height:900})
  for(const lang of ['zh-Hant','en']){
   await el('lang').tap()
   assert.equal(await page.locator('html').getAttribute('lang'),lang)
   states+=await page.evaluate(records=>{
    const get=id=>document.getElementById(id)
    const value=node=>Number(node.textContent.replaceAll(',','').replace('−','-'))
    const percentage=(n,total)=>n===0?'0%':n*1000<total?'<0.1%':(100*n/total).toFixed(1)+'%'
    function check(actual,expected,label){
     if(actual!==expected)throw Error(label+' '+actual+' vs '+expected)
    }
    function metric(node,x){
     const rounded=Number(Math.abs(x).toFixed(Math.abs(x)<.0001?6:4))*Math.sign(x)
     check(value(node),rounded,node.id||'mean')
    }
    let count=0
    for(const row of records.filter(r=>r.baseline.startsWith('mean'))){
     const p=row.policy.slice('local'.length)
     document.querySelector('[data-load="'+row.load+'"]').click()
     document.querySelector('[data-capacity="'+p+'"]').click()
     get('orders').value=row.group
     get('orders').dispatchEvent(new Event('change'))
     metric(get('spill'),+row.meanDeltaM3)
     metric(get('peak'),+row.meanDeltaMm)
     const numbers=id=>get(id).textContent.match(/[−+]?\d+(?:\.\d+)?/g).map(s=>Number(s.replace('−','-')))
     function series(id,keys){
      const values=numbers(id)
      check(values.length,keys.length,id)
      keys.forEach((key,i)=>metric({textContent:String(values[i]),id},+row[key]))
     }
     series('equal',['plans','equalPlanM3','equalPlanMm'])
     series('omit',['omitMinM3','omitMaxM3','omitMinMm','omitMaxMm'])
     const n=+row.trials
     const counts=[+row.bothLower,n-row.bothLower-row.bothHigher,+row.bothHigher]
     const shares=get('shares').querySelectorAll('b')
     check(shares.length,counts.length,'outcomes')
     shares.forEach((b,i)=>check(value(b),counts[i],'outcome'))
     const table=get('policies').rows
     check(table.length,4,'controls')
     for(const [i,key] of ['first','wait',row.baseline,row.policy].entries()){
      const r=records.find(r=>r.load===row.load&&r.group===row.group&&r.policy===key&&r.baseline==='depot')
      const cells=table[i].cells
      check(table[i].dataset.key,key,'policy')
      check(cells[1].textContent,percentage(+r.loaded,n),'carried')
      metric(cells[2],+r.meanDeltaM3)
      metric(cells[3],+r.meanDeltaMm)
      check(cells[4].textContent,percentage(+r.higherTotals,n),'worse')
     }
     if(document.documentElement.scrollWidth>innerWidth)throw Error('Viewport overflow')
     for(const cell of document.querySelectorAll('.metrics b,td'))
      if(cell.scrollWidth>cell.clientWidth+1)throw Error('Cell overflow '+cell.textContent)
     count++
    }
    return count
   },records)
  }
 }
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 console.log('PASS',records.length,'CSV rows,',states,'rendered states, keyboard, touch, offline')
}finally{await context.close()}
