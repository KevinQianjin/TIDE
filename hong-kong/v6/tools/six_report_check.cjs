/* Exercise the standalone report over file: with no local server. */
const { chromium } = require('playwright-core')
const fs = require('node:fs'), path=require('node:path'), {pathToFileURL}=require('node:url')
const assert=require('node:assert/strict')
const root=path.resolve(__dirname,'..')
const draft=process.argv.includes('--draft')
const name=draft?'draft':'release'
const report=path.join(root,draft?'.work/report-stage.html':'docs/v6-results.html')
const tmp=path.join(root,'.work')
const browserPath=process.env.TIDE_BROWSER
const widths=[[1440,970],[960,900],[760,935],[390,850],[320,710]]
async function run(){
  assert(fs.existsSync(report))
  fs.mkdirSync(tmp,{recursive:true})
  const chrome=await chromium.launch({headless:true,executablePath:browserPath,args:['--disable-background-networking','--disable-sync','--no-first-run','--disable-component-update']})
  const errors=[]
  let checks=0, outcomes=0, comparisons=0
  try{
    const p=await chrome.newPage({offline:true,reducedMotion:'reduce'})
    p.setDefaultTimeout(45000)
    p.on('pageerror',e=>errors.push(e.message))
    p.on('request',q=>{if(!q.url().startsWith('file:')&&!q.url().startsWith('data:'))errors.push('Not offline')})
    await p.goto(pathToFileURL(report).href)
    await p.evaluate(()=>document.fonts.ready)
    for(const [width,height] of widths){
      await p.setViewportSize({width,height})
      for(const en of [false,true]){
        const isEn=(await p.locator('html').getAttribute('lang'))==='en'
        if(isEn!==en)await p.locator('#lang').click()
        for(const gap of [false,true]){
          if(width===1440){
            await p.locator('#source').selectOption(en?'old':'fresh')
            await p.locator('#net [data-key="'+(en?'supply':'drain')+'"]').click()
          }
          await p.locator('#task [data-key="'+(gap?'network':'stress')+'"]').click()
          let buttons=await p.locator('#picks button').count()
          assert.equal(buttons,3)
          for (let i=0;i<3;i++){
            await p.locator('#picks button').nth(i).click()
            const all=await p.evaluate(()=>({
              width:document.documentElement.clientWidth,
              scroll:document.documentElement.scrollWidth,
              leaks:[...document.querySelectorAll('.stage *, th, td, nav, select')].filter(t=>t.clientWidth && t.scrollWidth>t.clientWidth+4 && getComputedStyle(t).display!=='inline'&&!t.matches('.axis')).map(t=>[t.tagName,t.className,t.clientWidth,t.scrollWidth]),
              empty:/NaN|undefined|null/.test(document.body.innerText),
              ticks:document.querySelectorAll('.line').length,rows:document.querySelectorAll('#split tbody tr').length,allRows:document.querySelectorAll('tbody tr').length
            }))
            assert.equal(all.width,all.scroll,JSON.stringify({all,en,gap,width}))
            assert(!all.empty)
            assert.equal(all.ticks,gap?6:5)
            assert.equal(all.rows,gap?9:5)
            assert(all.allRows>all.rows)
            assert.equal(all.leaks.length,0,JSON.stringify({all,en,gap,width}))
            checks++
          }
          if(width===1440 || width===390 || width===320){
            if(gap)await p.locator('#picks button').first().click()
            await p.screenshot({path:path.join(tmp,'evaluation-'+name+'-'+width+'-'+(en?'en':'zh')+'-'+(gap?'partial':'full')+'.png'),fullPage:true,timeout:60000})
          }
          if (gap){
            await p.locator('#outcome summary').click()
            const table=p.locator('#options')
            await table.waitFor({state:'visible'})
            for(const network of ['supply','drain']){
              await p.locator('#net [data-key="'+network+'"]').click()
              for(const coverage of ['100','37']){
                await p.locator('#respond [data-key="'+coverage+'"]').click()
                const bad=await p.evaluate(({network,coverage,draft})=>{
                  const checks=[]
                  const picker=document.getElementById('incident')
                  const trials=JSON.parse(document.getElementById('data').textContent).impact[network+'-'+coverage]
                  if((!draft&&trials.length!==24)||!trials.length||picker.options.length!==trials.length)checks.push('case count')
                  const adverse=trials.filter(x=>{
                    const wait=x.plans.find(y=>y.id==='wait')
                    const chosen=x.plans.find(y=>y.id===x.selected)
                    return x.selected!=='wait'&&(chosen.result<0||chosen.after>wait.after)
                  }).map(x=>x.index)
                  const links=()=>[...document.querySelectorAll('#outcomeBalance button')]
                  if(JSON.stringify(links().map(x=>Number(x.dataset.index)))!==JSON.stringify(adverse))checks.push('exception list')
                  for(const i of adverse){
                    const btn=()=>links().find(x=>Number(x.dataset.index)===i)
                    btn().click()
                    if(picker.value!==String(i)||btn()?.getAttribute('aria-current')!=='true'||document.getElementById('trailID').innerText!==trials.find(x=>x.index===i).commitment)checks.push(['exception',i])
                  }
                  for(const row of trials){
                    picker.value=row.index
                    picker.dispatchEvent(new Event('change'))
                    const current=document.getElementById('outcomeData')
                    const selected=current.querySelectorAll('tr.chosen')
                    const plans=current.querySelectorAll('tbody tr')
                    const spills=[...current.querySelectorAll('th,td,.phase p,.phase b')].filter(e=>e.clientWidth&&e.scrollWidth>e.clientWidth+3)
                    if (document.documentElement.clientWidth!==document.documentElement.scrollWidth||spills.length)
                      checks.push(['width',row.index,document.documentElement.scrollWidth,spills.map(e=>e.textContent)])
                    if(/NaN|undefined|null/.test(current.innerText)||selected.length!==1||selected[0].dataset.plan!==row.selected||plans.length!==row.plans.length||document.getElementById('trailID').innerText!==row.commitment)
                      checks.push(['record',row.index])
                    for(const r of plans){
                      const expected=row.plans.find(x=>x.id===r.dataset.plan)
                      const vals=[...r.querySelectorAll('td')].map(e=>Number(e.textContent.replaceAll(',','')))
                      if (vals[0]!==expected.estimate || vals[1]!==expected.result || vals[2]!==expected.cost || Math.abs(vals[3]-expected.before)>.00006 || vals[4]!==expected.after)checks.push(['metric',row.index,r.dataset.plan])
                    }
                  }
                  return {checks,n:trials.length}
                },{network,coverage,draft})
                assert.equal(bad.checks.length,0,JSON.stringify({network,coverage,width,en,errors:bad.checks.slice(0,3)}))
                outcomes+=bad.n
              }
            }
            if(width===1440||width===390||width===320){
              await p.locator('#respond [data-key="100"]').click()
              const items=await p.locator('#incident option').count()
              await p.locator('#incident').selectOption({index:Math.min(items-1,19)})
              await p.locator('#outcome').screenshot({path:path.join(tmp,'evaluation-'+name+'-'+width+'-'+(en?'en':'zh')+'-outcome.png'),timeout:60000})
            }
            await p.locator('#outcome summary').click()
          }
        }
        const matrix = await p.evaluate(() => {
          const pick=(key, id)=>document.querySelector('#'+key+' [data-key="'+id+'"]').click()
          const cases=JSON.parse(document.getElementById('data').textContent).trials
          const source=document.getElementById('source')
          const fmt=x=>x==null?'—':(x*100).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})+'%'
          const n=(x,k=0)=>x==null?'—':x.toLocaleString('en-US',{minimumFractionDigits:k,maximumFractionDigits:k})
          const errors=[]
          let count=0
          for (const network of ['supply','drain']){
            pick('net',network)
            for (const origin of ['fresh','old']){
              source.value=origin
              source.dispatchEvent(new Event('change'))
              for (const group of ['stress','network']){
                pick('task',group)
                const full=group==='stress'
                const suite=origin==='fresh'?group:full?'regression':'placed'
                const inputs=cases[suite].networks[network]
                const choices=full?[100,150,200]:['partial','partial-cluster','partial-scattered']
                for(const choice of choices){
                  pick('picks',choice)
                  const k=full?'noise-'+choice:choice
                  const expected=full?[k,...['1-4','5-9','10-14','15+'].map(s=>k+'-weakest-'+s)].map(id=>['v5','v6'].map(a=>fmt(inputs[id].arms[a].strictRate)))
                    :[1,2,4,8,12,24].map(i=>['v5','v6'].map(a=>fmt(inputs[k].arms[a].hiddenAt[i])))
                  const actual=[...document.querySelectorAll('#plot .values')].map(x=>[...x.children].map(q=>q.textContent))
                  const keys=full?[0,1,2,3,4].map(x=>k+'-count-'+x):[1,5,10,20,37,50,75,90,99].map(x=>'pct-'+x+choice.slice('partial'.length))
                  const table=[...document.querySelectorAll('#split tbody tr')]
                  const mismatches=keys.filter((key,i)=>{
                    const a=inputs[key].arms.v5, b=inputs[key].arms.v6
                    const j=full?'strictRate':'recall'
                    const row=table[i]
                    if(!row)return true
                    const text=[...row.querySelectorAll('td')].map(x=>x.firstChild.textContent)
                    const mobile=[...row.querySelectorAll('.mobile-visits')].map(x=>x.textContent)
                    return [n(b.n),fmt(a[j]),fmt(b[j]),n(a.visits,2),n(b.visits,2),n(b.false)].join('|')!==text.join('|')||
                      [n(a.visits,2),n(b.visits,2)].join('|')!==mobile.join('|')
                  })
                  const overflow=document.documentElement.scrollWidth>document.documentElement.clientWidth
                  const spill=[...document.querySelectorAll('.stage *, #split th, #split td')].some(e=>e.clientWidth && e.scrollWidth>e.clientWidth+4 && getComputedStyle(e).display!=='inline' && !e.matches('.axis'))
                  if(JSON.stringify(actual)!==JSON.stringify(expected)||mismatches.length||overflow||spill||table.length!==keys.length)
                    errors.push({network,origin,choice,mismatches,actual,expected,overflow,spill})
                  count++
                }
              }
            }
          }
          return {count,errors}
        })
        assert.deepEqual(matrix.errors,[])
        assert.equal(matrix.count,24)
        comparisons+=matrix.count
      }
    }
    assert.equal(comparisons,240)
    if(!draft)assert.equal(outcomes,960)
    assert.deepEqual(errors,[])
    console.log(checks,'walkthrough states,',comparisons,'full chart and table checks,',outcomes,'outcome checks passed',name)
  }finally{await chrome.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
