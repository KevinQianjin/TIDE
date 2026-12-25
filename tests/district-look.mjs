/**
 * Reproducible views of the local 3D renderer. Runs through the toolbar.
 * These frames deliberately use the browser clock, never use them as FPS.
 */
import {launch,root,origin} from './browser.mjs'
import path from 'node:path'
import assert from 'node:assert/strict'
const [tag='look',scenario='tyres',lang='zh-Hant',device='desktop']=process.argv.slice(2)
assert(/^[a-z0-9-]+$/.test(tag))
const {context,page:p,errors,external,snap}=await launch(...(device==='phone'?[390,844]:[1600,900]))
const el=s=>p.locator(s).first(),step=t=>p.clock.runFor(t)
const tap=async s=>{
 await el(s).waitFor({state:'attached'})
 await el(s).evaluate(x=>{if(x.disabled)throw Error(x.outerHTML);x.click()})
 await p.waitForTimeout(25)
 await step(64)
}
const key=async s=>{
 await p.evaluate(()=>document.activeElement?.blur())
 await p.keyboard.press(s);await step(72)
}
const shoot=async(label,t=0)=>{
 await step(t)
 if(errors.length)throw Error(errors[0])
 await p.screenshot({path:path.join(root,'.work',tag+'-'+label+'.png'),timeout:16000})
 console.log('Captured',label)
}
const clock=async(t,rain=false)=>{
 await tap('.cityClock')
 if(t)await el('input[type=time]').evaluate((v,x)=>{
   Object.getOwnPropertyDescriptor(Object.getPrototypeOf(v),'value').set.call(v,x)
   v.dispatchEvent(new Event('input',{bubbles:true}))
   v.dispatchEvent(new Event('change',{bubbles:true}))
 },t)
 if(rain)await tap('[data-showers]')
 await step(46)
 await key('Escape')
}
const cam=async s=>{
 if(!['bus','walk','ferry'].includes(s))await tap('[data-angles]')
 await tap('[data-camera='+s+']')
}
const angle=async(name,s,delay=1280)=>{await cam(s);await key('h');await shoot(name,delay);await key('h')}
const explore=()=>tap('[data-explore]')
p.on('console',e=>{if(e.type()==='error')console.log('ERR',e.text().slice(0,3800))})
try{
 const start=new Date(2026,5,15,14,10)
 await p.clock.install({time:start})
 await p.clock.pauseAt(start.getTime()+5000)
 await p.goto(origin+'/?lang='+lang,{waitUntil:'domcontentloaded'})
 await el('.cityStart').waitFor({state:'attached'})
 await step(64)
 await p.waitForLoadState('networkidle')
 await p.waitForTimeout(370)
 console.log('Renderer',await el('canvas.city').evaluate(v=>{const gl=v.getContext('webgl2');const d=gl.getExtension('WEBGL_debug_renderer_info');return [v.width,v.height,d&&gl.getParameter(d.UNMASKED_RENDERER_WEBGL)]}))
 if(scenario==='pavement'){
  await clock('14:10',true)
  await explore()
  await cam('walk')
  await key('h')
  await shoot('walk',2350)
  await shoot('kerb',4100)
  await shoot('clear',970)
 }else if(scenario==='tyres'||scenario==='rain'||scenario==='night-rain'){
  await clock(scenario==='night-rain'?'20:10':null,true)
  await explore()
  await cam('bus')
  await key('h')
  await shoot('chase',530)
  await shoot('spray',550)
  await shoot('track',860)
  await key('h')
  await cam('walk')
  await key('h')
  await shoot('crossing',420)
  if(scenario!=='tyres'){
   await shoot('walk',1120)
   await key('h')
   await angle('street','street')
   await angle('rain','cruise',1640)
  }
 }else if(scenario==='sky'){
  await shoot('home',280)
  await explore()
  await angle('bay','cruise')
  for(const [hour,name] of [['06:25','dawn'],['17:13','warm'],['18:06','dusk'],['19:32','night']]){
   await clock(hour)
   await key('h')
   await shoot(name,425)
   await key('h')
  }
 }else if(scenario==='street'||scenario==='night'||scenario==='dusk'){
  await clock(scenario==='night'?'20:20':scenario==='dusk'?'18:03':'15:08')
  await explore()
  await angle('street','street',1560)
  await angle('bus','bus',500)
  await angle('walk','walk',620)
  await angle('ferry','ferry',450)
  await angle('pier','pier',1570)
 }else throw Error('Unsupported scene')
 assert.deepEqual(external,[]);assert.deepEqual(errors,[])
 console.log('PASS',tag,scenario)
}finally{
 await context.close()
}
