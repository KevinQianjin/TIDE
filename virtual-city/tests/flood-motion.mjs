import {build} from '../frontend/node_modules/esbuild/lib/main.js'
import path from 'node:path'
import {pathToFileURL} from 'node:url'
import {writeFile,mkdir} from 'node:fs/promises'
import assert from 'node:assert/strict'
const script=path.resolve('.work','flood-road.mjs')
await mkdir(path.dirname(script),{recursive:true})
await build({stdin:{contents:`
 import {residents,signals,traffic} from './mobility'
 import {waterfront} from './harbour'
 export {links} from './floodRoutes'
 export {paved,xs,zs} from './road'
 export {sprayField} from './leaks'
 import {atmosphere} from './atmosphere'
 import {sunlight} from './solar'
 import * as T from 'three'
 const clip=new T.Plane(new T.Vector3(0,0,-1),250)
 const sky=atmosphere()
 export {T,sunlight,sky}
 export const ferry=waterfront(clip), walkers=residents(clip,sky), cars=traffic(clip,sky), lamps=signals(clip)
`,resolveDir:path.resolve('frontend/src/scene'),loader:'ts'},bundle:true,format:'esm',platform:'node',outfile:script})
const {links,ferry,walkers,cars,lamps,T,sunlight,paved,xs,zs,sky,sprayField}=await import(pathToFileURL(script))
const round=n=>Math.round(10000*n)/10000
const matrix=new T.Matrix4(),xyz=new T.Vector3()
const positions=(root,name,n)=> {
 const mesh=root.children.find(o=>o.name.endsWith('· '+name))
 assert.ok(mesh)
 return Array.from({length:Math.min(n??mesh.count,mesh.count)},(_,i)=>{
   mesh.getMatrixAt(i,matrix)
   return xyz.setFromMatrixPosition(matrix).toArray().map(round)
 })
}
import {execFileSync} from 'node:child_process'
const py=path.resolve('runtime/python/python.exe')
const data=JSON.parse(execFileSync(py,['-I','-B','-X','utf8','-c',`
from harbour.flood.dispatch import DrainJob
from harbour.flood.hydro import Pulse,Case
import json
s=DrainJob(Pulse(140),Case(9,82),seed=26)
while s.pending:s.inspect()
s.predict()
print(json.dumps(s.snapshot()))
`],{encoding:'utf8',maxBuffer:6e6}))
const bytes=Buffer.from(data.scene.depths,'base64')
const {nx,nz,dx,dz,cells,closed,wet,affected}=data.geometry
function snapshot(index){
 const depth=new Float32Array(nx*nz)
 if(index>=0)for(let i=0;i<cells.length;i++)depth[cells[i]]=bytes.readUInt16LE((cells.length*index+i)*2)/1000
 return {nx,nz,dx,dz,depth,closed,wet,affected,sample:(x,z)=>{
  const i=Math.floor(x/dx+nx/2),j=Math.floor(z/dz+nz/2)
  return (i>=0&&i<nx&&j>=0&&j<nz)?depth[i+j*nx]:0
 }}
}
for(const link of links.flat()){
 const end=link.at(link.length)
 assert(Math.hypot(end.x-link.to.stop.x,end.z-link.to.stop.z)<1e-5)
 const start=link.at(0)
 assert(Math.hypot(start.x-link.from.stop.x,start.z-link.from.stop.z)<1e-5)
}
const measures=[],queues=[]
const net={nodes:zs.flatMap(z=>xs.map(x=>({x,z})))}
const closures=[...Array.from({length:12},(_,i)=>[i]),[1,5,9],[0,2,5,7,8,10],net.nodes.map((_,i)=>i)]
for(const index of [-1,0,10,20,30,60,...closures]){
 const supply=Array.isArray(index)
 const ticks=supply?280:1120
 let travelling=0,stopped=0
 const velocities=[]
 cars.trafficPlan.reset()
 const field=supply?sprayField(net,net.nodes.map((_,i)=>index.includes(i)?6.65:2.35)):snapshot(index)
const obbs=cars.root.children.find(c=>c.name.endsWith('· shadow'))
let collisions=0,gap=Infinity,clearance=Infinity,wrongLights=0,crossings=0
let maxCarStep=0,maxWalkerStep=0,nearestPair=999
let lastRoad,lastWalk,curbGap=100,footpathGap=100
for(let i=0;i<=ticks;i++){
 const t=i*.1
 cars.update(t,{field,episode:'example'})
 const routes=cars.trafficPlan
 walkers.update(t,routes.crossing)
 const current=positions(cars.root,'shadow')
 const people=positions(walkers.root,'coat')
 const onStreet=current.flatMap(([x,y,z],k)=>y>-10?[k]:[])
 assert.equal(onStreet.length,routes.stats.drivers)
 const poses=onStreet.map(index=>{
  obbs.getMatrixAt(index,matrix)
  let m=matrix.elements,R=Math.hypot(m[0],m[2]),length=R>6?5.59:2.34
  return {x:m[12],z:m[14],c:m[0]/R,s:m[2]/R,h:length,w:length>5?1.61:1.14}
 })
 const project=(a,c,s)=>Math.abs(c*a.c+s*a.s)*a.h+Math.abs(c*a.s-s*a.c)*a.w
 for(let j=0;j<poses.length;j++){
  const a=poses[j]
  // Conservative OBB includes extended mirrors. SAT tests all four corners,
  // including rotations through the hairpins, against the pavement rectangles.
  for(const b of paved){
    const dx=b.x-a.x,dz=b.z-a.z
    if(Math.abs(dx)>b.w/2+10||Math.abs(dz)>b.d/2+10)continue
    function gaps(c,s){return Math.abs(dx*c+dz*s)-project(a,c,s)-(Math.abs(c)*b.w+Math.abs(s)*b.d)/2}
    curbGap=Math.min(curbGap,Math.max(gaps(a.c,a.s),gaps(a.s,-a.c),gaps(1,0),gaps(0,1)))
  }
  curbGap=Math.min(curbGap,103.1-Math.abs(a.z)-project(a,0,1),147-Math.abs(a.x)-project(a,1,0))
  for(let k=0;k<j;k++){
   const b=poses[k],dx=b.x-a.x,dz=b.z-a.z
   if(dx*dx+dz*dz>180)continue
   function separation(c,s){return Math.abs(dx*c+dz*s)-project(a,c,s)-project(b,c,s)}
   const d=Math.max(separation(a.c,a.s),separation(a.s,-a.c),separation(b.c,b.s),separation(b.s,-b.c))
   if(d<0){
      if(!collisions)console.log('CONTACT',index,i,j,k,round(d),JSON.stringify([k,j].map(ix=>{const car=routes.drivers[ix];return [car.node.key,car.trip?.link.to.key,car.back,car.roll,car.pose]})))
      collisions++
    }
   gap=Math.min(gap,d)
  }
 }
 for(const w of walkers.crossing){
   const [x,_,z]=xyz.setFromMatrixPosition(w.root).toArray()
   const along=w.cross.axis?Math.abs(z-w.z):Math.abs(x-w.x)
   const phase=((t+2.5)/14+(w.cross.axis?.5:0))%1
   if(along<=4.4){
      crossings++
      if(phase>=.478||phase<=.021)wrongLights++
   }
   if(routes.crossing[w.cross.index])assert(along>8.5,'must turn back before the crossing')
   for(const car of poses){
     const dx=x-car.x,dz=z-car.z
     if(Math.abs(dx)>9||Math.abs(dz)>9)continue
     const dend=Math.max(0,Math.abs(dx*car.c+dz*car.s)-car.h)
     const dside=Math.max(0,Math.abs(dx*car.s-dz*car.c)-car.w)
     clearance=Math.min(clearance,Math.hypot(dend,dside))
   }
 }
 const active=poses.map(p=>[p.x,p.z])
 if(supply){
   assert.equal(routes.stats.closed,index.length)
   if(!i){
     for(const car of routes.drivers)if(car.roll?.arriving)velocities.push({id:car.id,speed:60,s:0})
     travelling=velocities.length
     assert(travelling>0)
   }
   for(const v of velocities){
     const car=routes.drivers[v.id]
     const speed=(car.distance-v.s)*10
     if(i)assert(speed>=-1e-6&&speed<=v.speed+.0001&&speed<6)
     assert(!car.trip)
     assert(index.includes(car.node.i+4*car.node.j))
     if(i===ticks&&!car.roll&&speed<1e-5)stopped++
     if(i)v.speed=speed
     v.s=car.distance
     const [x,z]=active[car.id]
     assert(Math.hypot(car.pose.x-x,car.pose.z-z)<.001)
   }
   if(i===ticks){
     assert.equal(stopped,travelling)
     assert(routes.stats.held>=stopped+2*index.length)
     assert(routes.stats.longest>=2)
   }
 }
 if(lastRoad)for(let k=0;k<active.length;k++)maxCarStep=Math.max(maxCarStep,Math.hypot(active[k][0]-lastRoad[k][0],active[k][1]-lastRoad[k][1]))
 lastRoad=active
 for(const [x,_,z] of people)for(const car of poses){
    const dx=x-car.x,dz=z-car.z
    if(Math.abs(dx)>9||Math.abs(dz)>9)continue
    const dend=Math.max(0,Math.abs(dx*car.c+dz*car.s)-car.h)
    const dside=Math.max(0,Math.abs(dx*car.s-dz*car.c)-car.w)
    footpathGap=Math.min(footpathGap,Math.hypot(dend,dside))
 }
}
 const m={second:supply?null:index<0?'dry':index*30,...cars.trafficPlan.stats,secondsTested:ticks/10,maxCarStep:round(maxCarStep),
   gap:round(gap),curb:round(curbGap),closestWalker:round(footpathGap),wrongLights,collisions}
 console.log(JSON.stringify(m))
 if(supply)queues.push({...m,sites:index,travelling,stopped,congested:cars.trafficPlan.stats.held})
 else measures.push(m)
}
assert([...measures,...queues].every(v=>v.curb>0&&v.gap>0&&v.wrongLights===0&&v.collisions===0&&v.closestWalker>.32&&v.maxCarStep<2.6))
assert(measures.some(v=>v.detours>0&&v.slow>0&&v.crossings>0))
assert.equal(queues.length,15)
await writeFile('reports/supply-traffic.json',JSON.stringify(queues,null,2)+'\n')
await writeFile('reports/flood-traffic.json',JSON.stringify(measures,null,2)+'\n')
