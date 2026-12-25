import {build} from '../frontend/node_modules/esbuild/lib/main.js'
import path from 'node:path'
import {pathToFileURL} from 'node:url'
import {writeFile,mkdir} from 'node:fs/promises'
import assert from 'node:assert/strict'
const script=path.resolve('.work','wet-validation.mjs')
await mkdir(path.dirname(script),{recursive:true})
await build({stdin:{contents:`
 import {residents,signals,traffic} from './mobility'
 export {tyreSpray} from './tyreSpray'
 export {FloodRoutes} from './floodRoutes'
 import {waterfront} from './harbour'
 export {paved} from './road'
 import {atmosphere} from './atmosphere'
 import {sunlight} from './solar'
 import * as T from 'three'
 const clip=new T.Plane(new T.Vector3(0,0,-1),250)
 const sky=atmosphere()
 export {T,sunlight,sky}
 export const ferry=waterfront(clip), walkers=residents(clip,sky), cars=traffic(clip,sky), lamps=signals(clip)
`,resolveDir:path.resolve('frontend/src/scene'),loader:'ts'},bundle:true,format:'esm',platform:'node',outfile:script})
const {tyreSpray,FloodRoutes,ferry,walkers,cars,lamps,T,sunlight,paved,sky}=await import(pathToFileURL(script))
const round=n=>Math.round(10000*n)/10000

const [w1,w2,w3]=['canopy','stick','rib'].map(k=>walkers.root.children.find(c=>c.name.endsWith('· '+k)))
assert([w1,w2,w3].every(g=>!g.visible&&g.count===walkers.people))
sky.mode(650,.92,1)
const ref=new T.Vector3(),palm=new T.Vector3(),local=new T.Matrix4(),tip=new T.Vector3(),up=new T.Vector3()
let maxSlip=0,tiltMin=2,tiltMax=0,samples=0
for(let i=0;i<160;i++){
  walkers.update(.088*i)
  for(const a of walkers.crossing){
    const g=a.umbrella
    if(g.staff)palm.set(.144,-.563,.005).applyMatrix4(a.arms[1])
    else palm.set(.016,-.268,-.007).applyMatrix4(a.elbows[1])
    const err=ref.setFromMatrixPosition(g.matrix).distanceTo(palm)
    assert(err<1e-5)
    maxSlip=Math.max(maxSlip,err)
    up.set(0,1,0).transformDirection(g.matrix)
    const tilt=Math.acos(up.y)*180/Math.PI
    tiltMin=Math.min(tiltMin,tilt);tiltMax=Math.max(tiltMax,tilt)
    assert(tilt<26&&tilt>1)
    const inverse=local.copy(a.root).invert()
    tip.set(0,g.staff?1.336:1.254,0).applyMatrix4(g.matrix).applyMatrix4(inverse)
    assert(tip.y>2.09&&Math.hypot(tip.x,tip.z)<.39)
    samples++
  }
}
assert([w1,w2,w3].every(g=>g.visible))
const umbrellas={walkers:walkers.people,canopies:w1.count,ribs:w2.count===w3.count?w3.count:0,
  checkedPositions:samples,maxSlip,tilt:[round(tiltMin),round(tiltMax)]}
sky.mode(650,0,0)
walkers.update(15)
assert([w1,w2,w3].every(g=>!g.visible))
const field=d=>({blocked:Array(12).fill(false),sample:()=>d,closed:.15})
function spray(speed,depth,rain=0){
  const demo=tyreSpray(sky),matrix=new T.Matrix4()
  const car={matrix,wheels:[{x:1.42,z:-1},{x:1.42,z:1},{x:-1.42,z:-1},{x:-1.42,z:1}],bus:false}
  let peak=0,maxContacts=0,drops=0
  sky.mode(680,rain,rain)
  for(let frame=0;frame<=90;frame++){
    const t=frame/60
    matrix.makeTranslation(t*speed,0,0)
    demo.update(t,[car],field(depth),'wet')
    const {largest,contacts}=demo.stats
    drops+=demo.stats.drops
    maxContacts=Math.max(maxContacts,contacts)
    peak=Math.max(peak,largest)
  }
  for(let frame=91;frame<=183;frame++){
    demo.update(frame/60,[car],field(depth),'wet')
    assert.equal(demo.stats.drops,0)
    assert.equal(demo.stats.contacts,0)
  }
  assert(!demo.root.children[1].visible)
  return {speed,depth,rain,maxContacts,peak:round(peak),drops}
}
const tyres=[spray(0,.082),spray(12,0),spray(4,.012),spray(10,.012),spray(10,.068),spray(12,0,.82)]
for(const r of tyres.slice(0,2))assert.equal(r.maxContacts+r.drops,0)
for(const r of tyres.slice(2))assert(r.drops>0&&r.maxContacts===4&&r.peak>0)
assert(tyres[2].peak<tyres[3].peak&&tyres[3].peak<tyres[4].peak)
assert(tyres[2].drops<tyres[3].drops&&tyres[3].drops<tyres[4].drops)
const reopening=[]
for(let node=0;node<12;node++){
  const routes=new FloodRoutes(),wet=field(.038),dry=field(0)
  wet.blocked[node]=true
  const x=new Set()
  let largest=0,held=0,previous
  for(let i=0;i<821;i++){
    const t=i/10
    const cars=routes.update(t,t<27?wet:dry,'check')
    assert.equal(cars.length,48)
    if(!i)previous=cars.slice()
    assert(cars.every((car,k)=>car===previous[k]))
    for(const car of cars){
       if(t<27&&car.node.i+4*car.node.j===node){
         assert(!car.trip)
         if(!car.roll)x.add(car)
       }
    }
    if(i===269){largest=routes.stats.longest;held=x.size}
  }
  const left=[...x].filter(d=>d.node.i+4*d.node.j!==node||d.trip||d.distance>14).length
  assert(held>=3&&largest>=2&&left>=2)
  reopening.push({site:node,held,largest,left,population:routes.drivers.length})
}
const result={umbrellas,tyres,reopening}
await writeFile('reports/weather-motion.json',JSON.stringify(result,null,2)+'\n')
console.log(JSON.stringify(result))
