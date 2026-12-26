import {build} from '../frontend/node_modules/esbuild/lib/main.js'
import path from 'node:path'
import {execFileSync} from 'node:child_process'
import {pathToFileURL} from 'node:url'
import fs from 'node:fs'
import assert from 'node:assert/strict'
const out=path.resolve('.work','storm-model.mjs')
fs.mkdirSync(path.dirname(out),{recursive:true})
await build({entryPoints:['frontend/src/storm.ts'],bundle:true,format:'esm',platform:'node',outfile:out})
const {dropRain,setLoss,lossAt,blocked,rainScale,setIntensity,placeRain,rainCells,localRate,peakRain,routeRain,hydraulicSection,conduits,inlets,initialRain,DURATION}=await import(pathToFileURL(out))
assert.equal(inlets.length,13)
assert.equal(conduits.length,12)
let worst=0,samples=0,worlds=0
for(const e of conduits){
 const {diameter:d,full:q,slope}=e
 assert(q>0&&slope>0)
 assert(Math.abs(q-Math.PI*d*d/4*(d/4)**(2/3)*Math.sqrt(slope)/.013)<1e-10)
 assert(Math.abs(hydraulicSection(d,.5,slope).q-.5*q)<1e-10)
 assert.equal(hydraulicSection(d,0,slope).q,0)
 let n=e.a,steps=0
 while(n!==12){
   n=conduits[n].b
   assert(++steps<13)
 }
}
const events=[]
function check(event){
 events.push(event)
 const frames=routeRain(event)
 assert.equal(frames.length,DURATION+1)
 for(const x of frames){
   let delta=Math.abs(x.input-x.output-x.spilled-x.stored)
   worst=Math.max(delta,worst)
   assert(delta<1e-8)
   for(const [i,v] of x.items.entries()){
      assert(v.flow>=0&&v.flow<=v.capacity+1e-9)
      assert(v.ratio>=0&&v.ratio<=1&&v.depth<=inlets[i].depth+1e-8)
      assert(v.spill>=0&&v.stored>=0)
   }
   samples++
 }
 worlds++
 return frames
}
const table=[]
for(const rain of [0,15,35,70,110,140]){
 for(const clog of [0,50,75,100]){
   const frames=check({site:10,rain,clog})
   const m=frames.at(-1)
   if(rain===0)assert.equal(m.input+m.output+m.spilled+m.stored,0)
   if(clog===100)assert.equal(m.output,0)
   assert.equal(frames[481].inflow,0)
   const f=frames[360]
   table.push({rain,clog,outL:Math.round(f.outflow*1000),spillL:Math.round(f.spill*1000),lost6:+f.spilled.toFixed(2),lost15:+m.spilled.toFixed(2),retained:+m.stored.toFixed(2),firstSpill:frames.find(v=>v.spill>0)?.second??null})
 }
}
for(let i=0;i<12;i++){
 const a=check({site:i,rain:105,clog:100})
 assert.equal(a[380].items[i].flow,0)
 assert(a[570].items[i].ratio===1)
}
for(let centre=0;centre<12;centre++){
  let preset={rain:70+5*centre,clog:0,site:centre,centre}
  for(let j=0;j<=centre;j++)preset=setLoss(preset,(j+centre)%12,25+6*j)
  const wet=check(preset)
  assert.equal(blocked(preset).length,centre+1)
  assert.equal(wet[250].items[centre].capacity,conduits[centre].full*.75)
  assert.equal(rainScale(centre,inlets[centre].x,inlets[centre].z),1)
  const clear=setLoss(preset,centre,0)
  assert.equal(blocked(clear).length,centre)
  assert.equal(lossAt(clear,centre),0)
  assert.equal(lossAt(preset,centre),25)
  assert.throws(()=>routeRain({...preset,points:[...preset.points,preset.points[0]]}))
}
for(const event of [{rain:0,clog:-1,site:1},{rain:Infinity,clog:0,site:3},{rain:70,clog:0,site:12}])assert.throws(()=>routeRain(event))
let multiple={site:0,rain:56,clog:38}
for(let i=0;i<12;i++){
 multiple=setLoss(multiple,i,20+4*i)
 multiple=setIntensity(placeRain(multiple,i,'toggle'),(i*53+21)%181)
 const pts=rainCells(multiple)
 assert.equal(pts.length,i+1)
 const rainMax=Math.max(...pts.map(p=>p.rain))
 assert.equal(peakRain(multiple),rainMax)
 const picked=placeRain(multiple,0,'pick')
 const wet=check(picked)
 assert.equal(wet[65].rain,rainMax)
 assert.equal(wet[481].rain,0)
 assert.equal(wet[300].input,routeRain(multiple)[300].input)
 const k=pts.find(p=>p.rain===rainMax).site
 assert.equal(localRate(picked,inlets[k].x,inlets[k].z),rainMax)
 assert(rainCells(placeRain(picked,k,'toggle')).length===i)
 if(i>0)assert.equal(placeRain(picked,i,'move').rain,multiple.rain)
}
assert.throws(()=>routeRain({...multiple,cells:[...multiple.cells,multiple.cells[0]]}))
assert.throws(()=>routeRain({...multiple,centre:12}))
assert.throws(()=>routeRain({...multiple,rain:4}))
const relocated=placeRain({...initialRain,centre:3},4,'move')
assert.deepEqual(rainCells(relocated),[{site:4,rain:initialRain.rain}])
const reset=placeRain(multiple,12,'move')
assert.deepEqual(rainCells(reset),[])
assert.equal(blocked(reset).length,12)
const baseline=routeRain({...initialRain,rain:70})
const flood=routeRain(setLoss({...initialRain,rain:70},10,75))
let custom=initialRain
for(let i=0;i<12;i++){
 const x=inlets[i].x+(i%2?19:-17),z=inlets[i].z+(i%2?24:-18)
 custom=setLoss(setIntensity(dropRain(custom,x,z),i*15+8),i,i*8+5)
 assert.equal(custom.centre,i)
 assert.deepEqual(custom.cells[i].at,[x,z])
 const moved=dropRain(custom,x-3,z-4)
 assert.equal(moved.cells.length,i+1)
 assert.equal(moved.cells[i].rain,i*15+8)
 assert.equal(blocked(moved).length,i+1)
 assert.deepEqual(custom.cells[i].at,[x,z])
 check(moved)
}
for(const at of [[-154,99],[30,50],[0,-120],[-92.2,-84]])assert.throws(()=>routeRain({...custom,cells:[{...custom.cells[0],at},...custom.cells.slice(1)]}))
assert(flood[360].spilled>0&&baseline[360].spilled===0)
console.table(table.filter(r=>r.rain===70))
const data=execFileSync(path.resolve('runtime/python/python.exe'),['-I','-B','-X','utf8','tests/storm_reference.py'],
 {input:JSON.stringify(events),maxBuffer:46*1024*1024})
const fields=['depth','ratio','flow','capacity','spill','stored']
assert.equal(data.length,samples*12*fields.length*8)
const maxDelta=Object.fromEntries(fields.map(k=>[k,0]))
let p=0
for(const event of events)for(const frame of routeRain(event))for(const row of frame.items)for(const name of fields){
 const diff=Math.abs(data.readDoubleLE(p)-row[name]);p+=8
 assert(diff<1e-8,JSON.stringify({name,diff,event,time:frame.second}))
 maxDelta[name]=Math.max(maxDelta[name],diff)
}
console.log('PASS storm routing',{worlds,samples,worst,maxDelta})
fs.writeFileSync('reports/drainage.json',JSON.stringify({worlds,samples,worst,crossCheck:{values:p/8,maxDelta},units:'seconds, mm/h, % capacity removed, instantaneous L/s and cumulative m3',table},null,2)+'\n')
