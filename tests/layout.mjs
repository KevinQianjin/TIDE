/** Check actual controls, ink, hit tests, and primary actions in both languages. */
import {textBounds} from './text-bounds.mjs'
import {setRange} from './ui-steps.mjs'
import {launch,origin,root} from './browser.mjs'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
assert(process.env.BBX_TEST_URL)
const {context,page:p,errors,external,snap}=await launch(1440,900,{hasTouch:true})
const el=s=>p.locator(s).first()
const click=s=>el(s).tap()
const wait=ms=>p.waitForTimeout(ms)
const action=id=>click('[data-job-action='+id+']')
const phase=k=>el('[data-phase='+k+']').waitFor({timeout:90000})
const findings=[],cases=[]
const sizes=[[1440,900],[1024,768],[768,1024],[844,390],[667,375],[568,320],[390,844],[360,740],[320,568]]
async function group(label,photos=false){
 await wait(450)
 for(const lang of ['zh-Hant','en']){
   if(await el('html').getAttribute('lang')!==lang)await click('.language')
   for(const [width,height] of sizes){
     await p.setViewportSize({width,height})
     await wait(315)
     const d=await p.evaluate(()=>{
       const box=q=>document.querySelector(q)?.getBoundingClientRect()
       const show=r=>r&&r.width>0&&r.height>0
       const clash=(a,b)=>show(a)&&show(b)&&Math.min(a.right,b.right)-Math.max(a.left,b.left)>2&&Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)>2
       const zones=['.launchStrip','.topActions','.brand','.island','.incidentWindow','.sweepStatus']
       const issues=[]
       const mode=document.querySelector('main').dataset.route
       if(document.querySelector('.views,.layerToggle,.cameraTools,.cut,.layerChoices,[data-layer=pipes],[data-layer=cut],[data-lab-back],[data-reveal],[data-setup]'))issues.push('duplicated navigation')
       if(mode==='city'?document.querySelectorAll('[data-dock]').length!==3:document.querySelectorAll('[data-job-action]').length!==1)issues.push('unexpected action count')
       if(/實驗|experiment|挑戰|challenge/i.test(document.body.innerText))issues.push('legacy experiment visible')
       for(const [i,a] of zones.entries())for(const b of zones.slice(i+1)){
         if(clash(box(a),box(b)))issues.push(a+' overlaps '+b)
       }
       const meters=Array.from(document.querySelectorAll('.meterPair'))
       for(const [i,e] of meters.entries()){
         const r=e.getBoundingClientRect()
         if(meters.slice(0,i).some(a=>clash(r,a.getBoundingClientRect())))issues.push('overlapping pair '+i)
         if(r.left<0||r.right>innerWidth||r.top<0||r.bottom>innerHeight)issues.push('clipped pair '+i)
         if(zones.some(q=>clash(r,box(q))))issues.push('covered pair '+i)
       }
       const buttons=[]
       for(const e of document.querySelectorAll('.topActions button,.launchStrip button,.island button,.island input,.island select,.incidentWindow button')){
         const r=e.getBoundingClientRect()
         if(!show(r)||e.disabled)continue
         const name=e.getAttribute('aria-label')||e.innerText.trim().slice(0,24)
         const hit=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2)
         if(!e.contains(hit))issues.push('occluded '+name)
         if(e.tagName==='BUTTON'&&(r.width<23.5||r.height<23.5))issues.push('small '+name+' '+Math.round(r.width)+'x'+Math.round(r.height))
         if(r.left< -1.5||r.right>innerWidth+1.5||r.top< -1.5||r.bottom>innerHeight+1.5)issues.push('clipped '+name)
         buttons.push(name)
       }
       return {issues,mode,buttons,readings:document.querySelectorAll('[data-meter-reading]').length}
     })
     const ink=await el('.launchItems,.island').evaluate(textBounds)
     const row={label,width,height,lang,...d,ink}
     cases.push(row)
     if(ink.length||d.issues.length){
       findings.push(row)
       console.log('CHECK',label,width,lang,JSON.stringify([...ink,...d.issues]).slice(0,300))
       if(findings.length<=15)await snap('bounds-'+label+'-'+lang+'-'+width,p,70)
     }else if(photos&&width===390){
       await wait(1050)
       await p.screenshot({path:path.join(root,'reports','gallery','phone-'+label+'-'+lang+'.png')})
     }
   }
 }
 await p.setViewportSize({width:1440,height:900})
 await wait(400)
 console.log('Checked',label,cases.length,'states',findings.length,'issues')
}
try{
 p.setDefaultTimeout(29000)
 await p.goto(origin)
 await el('.cityStart').waitFor()
 await click('[data-menu]')
 await click('[data-motion]')
 await p.keyboard.press('Escape')
 await group('city',true)
 await click('[data-dock=supply]')
 await phase('setup')
 await group('supply')
 for(const [i,id] of ['J02','J07','QB'].entries()){
   await click('[data-station='+id+']')
   await el('[data-severity]').selectOption(String(i))
 }
 await group('leaks',true)
 await action('start')
 await phase('checking')
 await el('main[data-shot=readings]').waitFor()
 await action('pause')
 await phase('paused')
 await group('supply-paused',true)
 assert(cases.slice(-18).every(c=>c.readings===7))
 await action('resume')
 await phase('located')
 await group('located',true)
 await click('.expandStreet')
 await group('leak-large',true)
 await click('.expandStreet')
 await action('repair')
 await phase('verified')
 await group('supply-verified')
 await click('[data-home]')
 await click('[data-dock=drains]')
 await el('[data-rain]:enabled').waitFor()
 await group('drains')
 for(const [site,rain,loss] of [[1,147,82],[5,93,71],[10,112,47]]){
   await el('[data-rain-centre]').selectOption(String(site))
   await setRange(p,'[data-rain]',rain)

   if(loss){await click('[data-manhole=D'+String(site+1).padStart(2,'0')+']');await setRange(p,'[data-clog]',loss)}
 }
 await group('cells',true)
 await action('start')
 await phase('checking')
 await el('main[data-shot=readings]').waitFor()
 await action('pause')
 await el('[data-running=no]').waitFor()
 await group('drain-paused',true)
 assert(cases.slice(-18).every(c=>c.readings===6))
 await action('resume')
 await phase('located')
 await group('drain-located',true)
 await setRange(p,'[data-forecast-time]',900)
 await group('forecast',true)
 await click('.expandStreet')
 await group('inlet-large',true)
 await click('.expandStreet')
 await click('[data-manhole=D02]')
 await el('[data-street-focus=D02]').waitFor()
 await group('street',true)
 await click('[data-overview-back]')
 await el('[data-overview]').waitFor()
 await click('[data-methods]')
 await click('[data-option=mechanical]')
 await el('[data-job-action=repair]:enabled').waitFor()
 await click('[data-compare]')
 await group('compare')
 await click('[data-compare]')
 await action('repair')
 await phase('verified')
 await group('drain-verified',true)
 await click('[data-before]')
 await group('drain-before')
 await click('[data-before]')
 fs.writeFileSync(path.join(root,'reports','layout.json'),JSON.stringify({cases,findings,errors,external},null,2)+'\n')
 assert.deepEqual(errors,[]);assert.deepEqual(external,[])
 assert.equal(findings.length,0,JSON.stringify(findings.slice(0,2)))
 assert.equal(cases.length,306)
 console.log('PASS',cases.length,'real viewport states, English and Chinese')
}catch(e){await snap('layout-failure',p,200);throw e}finally{await context.close()}
