/** Record only the isolated loopback browser tab. Audio is never requested. */
import {launch,origin,root} from './browser.mjs'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import {performance} from 'node:perf_hooks'
const [kind='service-zh-Hant']=process.argv.slice(2)
assert(['city','service-zh-Hant','service-en','flood-zh-Hant','flood-en'].includes(kind))
const city=kind==='city'
const flood=kind.startsWith('flood-')
const en=!kind.endsWith('zh-Hant')
const lang=en?'en':'zh-Hant'
const width=1600,height=900,rate=30
const video=city?'harbour':kind
const ffmpeg=process.env.BBX_FFMPEG || path.join(root,'.work','ffmpeg.exe')
assert(fs.existsSync(ffmpeg),'Set BBX_FFMPEG to the local ffmpeg executable.')
const base=path.join(root,'reports')
const out=path.join(root,'.work',video+'-capture.mp4')
const gallery=path.join(base,'gallery')
fs.mkdirSync(gallery,{recursive:true})
// Native refresh for continuous keyboard travel. Isolated UI recordings
// can opt out of a power-saving 24 Hz clock. Encoded timing is wall time.
const independentClock=process.argv.includes('--free')||!city&&!process.argv.includes('--native')
const {context,page:p,errors,external}=await launch(width,height,{independentClock})
const cdp=await context.newCDPSession(p)
const shots=[]; let proc,done,frames=0,delivered=0,dropped=0,active=null
const click=async val=>p.getByText(val,{exact:true}).first().click()
const visible=async sel=>p.locator(sel).first().waitFor({state:'visible'})
const shot=async name=>p.screenshot({path:path.join(gallery,name+'.png'),animations:'allow'})
const wait=ms=>p.waitForTimeout(ms)
const clock=async name=>{
 await p.locator('.cityClock').first().click()
 await click(name)
 await p.keyboard.press('Escape')
 await p.mouse.move(2,2)
 await wait(1600)
}
function begin(){
 proc=spawn(ffmpeg,['-hide_banner','-loglevel','error','-y','-f','image2pipe','-framerate',String(rate),'-vcodec','mjpeg','-i','pipe:0','-an','-c:v','libx264','-threads','5','-preset','faster','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',out],{cwd:root,windowsHide:true,stdio:['pipe','ignore','inherit']})
 done=once(proc,'close')
 proc.stdin.on('error',e=>errors.push(e.message))
}
function encode(target){
 while(active.last && frames<target){
   proc.stdin.write(active.last);frames++
 }
}
cdp.on('Page.screencastFrame',({data,metadata,sessionId})=>{
 cdp.send('Page.screencastFrameAck',{sessionId}).catch(()=>{})
 if(!active)return
 const now=metadata.timestamp ? metadata.timestamp*1000:Date.now()
 if(active.stamp==null)active.stamp=now
 const count=active.start+Math.round((now-active.stamp)*rate/1000)
 if(count<frames){dropped++;return}
 encode(count)
 active.last=Buffer.from(data,'base64')
 active.rx++
 delivered++
 for(const [t,key] of active.cutaways){
   if(now-active.stamp<t*1000 || active.saved.has(key))continue
   fs.writeFileSync(path.join(root,'.work',video+'-'+key+'.jpg'),active.last)
   active.saved.add(key)
 }
})
const start=async(name,cutaways=[])=>{
 active={name,start:frames,rx:0,at:performance.now(),saved:new Set(),cutaways}
 await cdp.send('Page.startScreencast',{format:'jpeg',quality:94,maxWidth:width,maxHeight:height,everyNthFrame:1})
}
const end=async()=>{
 await cdp.send('Page.stopScreencast')
 const secs=(performance.now()-active.at)/1000
 encode(active.start+Math.round(secs*rate))
 shots.push({name:active.name,from:active.start,to:frames,received:active.rx,fps:+(active.rx/secs).toFixed(2)})
 console.log(shots.at(-1))
 assert(active.rx>12,'No live animation capture')
 active=null
}
try{
 p.setDefaultTimeout(18000)
 await p.goto(origin+'/?lang='+lang,{waitUntil:'domcontentloaded'})
 await visible('.cityStart')
 await wait(2300)
 await clock(en?'Dusk':'黃昏')
 begin()
 let trace
 if(!city){
   const {serviceReel}=await import('./service-reel.mjs')
   trace=await serviceReel({p,wait,start,end,lang,flood,origin})
 }else{
   const {cityReel}=await import('./reel.mjs')
   await cityReel({p,click,clock,shot,visible,wait,start,end})
 }
 proc.stdin.end()
 const [code]=await done
 assert.equal(code,0)
 assert.deepEqual(errors,[])
 assert.deepEqual(external,[])
 fs.copyFileSync(out,path.join(base,video+'.mp4'))
 const log={clock:(independentClock?'Vsync off in the isolated capture tab. ':'Default browser clock. ')+'Wall time resampled to 30 fps. See shots for actual acquisition rates.',file:video+'.mp4',width,height,rate,frames,delivered,dropped,seconds:frames/rate,shots,trace,errors,external}
 fs.writeFileSync(path.join(base,video+'.json'),JSON.stringify(log,null,2)+'\n')
 console.log('PASS video',video,log.seconds,'sec',delivered,'source frames')
}finally{
 if(proc && !proc.stdin.writableEnded)proc.stdin.end()
 await context.close()
}
