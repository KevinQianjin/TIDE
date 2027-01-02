// Offline coverage for each public comparison and both translations.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import path from 'node:path'
import {pathToFileURL} from 'node:url'
import {launch, root} from './browser.mjs'

const file=path.join(root,'.work','TIDE-priority-holdout.html')
const csv=readFileSync(path.join(root,'experiments','priority-holdout.csv'),'utf8')
const [header,...lines]=csv.trim().split(/\r?\n/)
const fields=header.split(',')
const rows=lines.map(line=>{
  const cells=line.split(',')
  assert.equal(cells.length,fields.length)
  return Object.fromEntries(fields.map((key,i)=>[key,isNaN(+cells[i])?cells[i]:+cells[i]]))
})
assert.equal(rows.length,648)
const {context,page,errors,external}=await launch(1240,940,{hasTouch:true})
try{
  await context.setOffline(true)
  await page.goto(pathToFileURL(file).href)
  assert.deepEqual(await page.evaluate(()=>JSON.parse(document.querySelector('#dataset').textContent).rows),rows)
  const selected=page.locator('td button[aria-pressed=true]')
  await page.locator('#cap').selectOption('0')
  await page.locator('#cap').press('ArrowDown')
  assert.equal(await page.locator('#cap').inputValue(),'15')
  await page.locator('[data-rule=signal][data-loss="20"]').tap()
  await page.locator('#language').tap()
  assert.equal(await selected.getAttribute('data-rule'),'signal')
  assert.equal(await selected.getAttribute('data-loss'),'20')
  assert.equal(await page.locator('#cap').inputValue(),'15')
  assert.equal(await page.locator('html').getAttribute('lang'),'zh-Hant')
  assert.match(await page.locator('#focus').innerText(),/最強警報/)
  await page.locator('#language').press('Enter')
  await page.locator('summary').press('Enter')
  assert.ok(await page.locator('details').evaluate(el=>el.open))

  let checked=0
  for(const width of [1240,320]){
    await page.setViewportSize({width,height:940})
    for(const lang of ['en','zh-Hant']){
      if(await page.locator('html').getAttribute('lang')!==lang)await page.locator('#language').click()
      checked+=await page.evaluate(({rows,lang})=>{
        const el=id=>document.getElementById(id)
        const caution=el('contrast').innerText
        if(!caution.includes('6,549')||!caution.includes('196,608'))throw Error('Missing separate outlet check')
        const input=(id,value)=>{
          el(id).value=value
          el(id).dispatchEvent(new Event('change'))
        }
        const count=n=>n.toLocaleString('en-US')
        const signed=x=>x===0?'0':(x<0?'−':'+')+Number(Math.abs(x).toPrecision(4))
        const check=(ok,what)=>{if(!ok)throw Error(lang+' '+innerWidth+' '+what)}
        let total=0
        for(const mode of document.querySelectorAll('.modes button')){
          mode.click()
          check(mode.ariaPressed==='true'&&document.querySelectorAll('.modes [aria-pressed=true]').length===1,'measure')
          const states=new Set()
          for(const r of rows){
            const key=[r.load,r.remaining,r.capS].join('/')
            if(states.has(key))continue
            states.add(key)
            input('load',r.load)
            input('remaining',r.remaining)
            input('cap',r.capS)
            const buttons=Array.from(document.querySelectorAll('td button'))
            check(buttons.length===12,key+' options')
            const matches=rows.filter(x=>x.load===r.load&&x.remaining===r.remaining&&x.capS===r.capS)
            const highest=Math.max(...matches.map(x=>100*x[mode.dataset.mode]/x.trials))
            const maxScale=highest?10**Math.ceil(Math.log10(highest)):100
            for(const b of buttons){
              const x=matches.find(v=>v.rule===b.dataset.rule&&v.loss===+b.dataset.loss)
              b.click()
              const pct=Number((100*x[mode.dataset.mode]/x.trials).toPrecision(3))+'%'
              check(el('fraction').textContent===pct&&b.textContent===pct,key+' risk')
              check(Math.abs(parseFloat(b.querySelector('i').style.width)-10000*x[mode.dataset.mode]/x.trials/maxScale)<.001,key+' bar')
              check(document.querySelectorAll('td [aria-pressed=true]').length===1&&b.ariaPressed==='true',key+' selection')
              for(const id of ['moreSpill','higherPeak','changed','bothLower']){
                check(el(id).textContent===count(x[id]),id)
              }
              for(const n of [x[mode.dataset.mode],x.trials,x.multi])check(el('counts').textContent.includes(count(n)),key+' count')
              for(const n of [x.minPerStream,x.maxPerStream,x.trials/4])check(el('range').textContent.includes(count(n)),key+' range')
              check(el('spill').textContent===signed(x.allDeltaM3)+' m³',key+' spill')
              check(el('peak').textContent===signed(x.allDeltaMm)+' mm',key+' depth')
              check(el('delay').textContent===x.maxDelayS+' s',key+' delay')
            }
            check(document.documentElement.scrollWidth<=innerWidth,key+' page overflow')
            for(const node of document.querySelectorAll('th,td button,.metrics div,.pair')){
              check(node.scrollWidth<=node.clientWidth+1,key+' overflow in '+node.textContent)
            }
          }
          total+=states.size*12
        }
        check(total===3*rows.length,'coverage')
        return total
      },{rows,lang})
    }
  }
  assert.deepEqual(errors,[])
  assert.deepEqual(external,[])
  console.log('PASS',checked,'offline comparisons, English and Traditional Chinese, touch and keyboard')
}finally{
  await context.close()
}
