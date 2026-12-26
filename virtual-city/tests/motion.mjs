import {build} from '../frontend/node_modules/esbuild/lib/main.js'
import path from 'node:path'
import {pathToFileURL} from 'node:url'
import {writeFile,mkdir} from 'node:fs/promises'
import assert from 'node:assert/strict'
const script=path.resolve('.work','scene-validation.mjs')
await mkdir(path.dirname(script),{recursive:true})
await build({stdin:{contents:`
 import {residents,signals,traffic} from './mobility'
 import {waterfront} from './harbour'
 export {paved} from './road'
 import {atmosphere} from './atmosphere'
 import {sunlight} from './solar'
 export {TrackingRig} from './tracking'
 import * as T from 'three'
 const clip=new T.Plane(new T.Vector3(0,0,-1),250)
 const sky=atmosphere()
 export {T,sunlight,sky}
 export const ferry=waterfront(clip), walkers=residents(clip,sky), cars=traffic(clip,sky), lamps=signals(clip)
`,resolveDir:path.resolve('frontend/src/scene'),loader:'ts'},bundle:true,format:'esm',platform:'node',outfile:script})
const {ferry,walkers,cars,lamps,T,sunlight,paved,sky,TrackingRig}=await import(pathToFileURL(script))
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
function snapshot(t){
 for(const obj of [cars,walkers,ferry,lamps])obj.update(t)
 return {seconds:t,taxi:positions(cars.root,'body',1)[0],bus:positions(cars.root,'bus',1)[0],
    pedestrian:positions(walkers.root,'coat',1)[0],leg:positions(walkers.root,'arm',1)[0],ferries:ferry.trails.map(v=>v.toArray().map(round)),
    portSignal:[...lamps.root.instanceColor.array.subarray(0,18)].map(round)}
}
const moments=[0,2,5,7,10,13,14,20,25,85].map(snapshot)
for(const key of ['taxi','bus','pedestrian','leg','ferries','portSignal']){
 assert.notDeepEqual(moments[0][key],moments[4][key],key)
 assert.deepEqual(moments[0][key],snapshot(0)[key],key)
}
// The first wheel turns as its car advances, and remains still at the stop.
const spokes=cars.root.children.find(o=>o.name.endsWith('· spoke'))
const wheel=t=>{cars.update(t);spokes.getMatrixAt(0,matrix);return matrix.elements.slice(0,3).map(round)}
assert.notDeepEqual(wheel(.1),wheel(.2))
assert.deepEqual(wheel(5),wheel(6))
const umbrellas=walkers.root.children.find(o=>o.name.endsWith('· canopy'))
assert(!umbrellas.visible)
sky.mode(620,.8,.9)
walkers.update(2)
assert(umbrellas.visible&&umbrellas.count>70)
const firstBrolly=positions(walkers.root,'canopy',1)
walkers.update(3)
assert.notDeepEqual(positions(walkers.root,'canopy',1),firstBrolly)
sky.mode(620)
walkers.update(0)
assert(!umbrellas.visible)
const moored=[]
ferry.root.traverse(obj=>{if(obj.name==='Moored vessel')moored.push([obj.position.x,obj.position.z,obj.scale.x])})
let fleetGap=Infinity,dockGap=Infinity,mooredGap=Infinity
const routes=[0,0,0],maxSteps=[0,0,0],minShore=[1e5,1e5,1e5]
let prev
for(let frame=0;frame<=5400;frame++){
 ferry.update(frame*.1)
 const markers=ferry.trails.map(v=>v.toArray())
 markers.forEach(([x,z,vx,vz],i)=>{
   for(let j=0;j<i;j++)fleetGap=Math.min(fleetGap,Math.hypot(x-markers[j][0],z-markers[j][1]))
   for(const [u,v,scale] of moored)mooredGap=Math.min(mooredGap,Math.hypot(x-u,z-v)-13*scale-13*[1.21,.85,.62][i])
   for(const [u,v,w] of [[-75,135,6],[-132,129,2.5],[-111,129,2.5],[-34.5,132,18],[12,122,3.5],[58,122,3.5],[91,121.8,18.5],[-141,121.95,4.55],[135,119.4,9.5]]){
     dockGap=Math.min(dockGap,Math.hypot(Math.max(0,Math.abs(x-u)-w),z-v)-13*[1.21,.85,.62][i])
   }
   const shore=Math.hypot(Math.max(0,Math.abs(x)-154),Math.max(0,Math.abs(z)-111))
   assert.ok(shore>14,'hull outside quay')
   minShore[i]=Math.min(minShore[i],shore)
   assert.ok(Math.abs(Math.hypot(vx,vz)-1)<1e-5)
   if(prev){
     const step=Math.hypot(x-prev[i][0],z-prev[i][1])
     maxSteps[i]=Math.max(maxSteps[i],step)
     assert.ok(step<.79,'no ferry teleport')
     routes[i]+=step
   }
 })
 prev=markers
}
const obbs=cars.root.children.find(c=>c.name.endsWith('· shadow'))
let collisions=0,gap=Infinity,clearance=Infinity,wrongLights=0,crossings=0
let maxCarStep=0,maxWalkerStep=0,nearestPair=999
let lastRoad,lastWalk,curbGap=100,footpathGap=100
// Rain lowers the chase rig to the level of passing vehicles. Verify the
// camera itself never enters a chassis during an entire pair of circuits.
const chase=['bus','walk'].flatMap(mode=>[false,true].flatMap(portrait=>[false,true].map(rain=>{
 const rig=new TrackingRig(ferry.trails[0],cars.coach,walkers.follow)
 rig.mode=mode
 return {rig,portrait,rain,mode,eye:new T.Vector3(),clearance:Infinity,closestAt:-1,clips:0}
})))
for(let i=0;i<1121;i++){
 const t=i*.1
 cars.update(t);walkers.update(t)
 const current=positions(cars.root,'shadow')
 const people=positions(walkers.root,'coat')
 const poses=Array.from({length:obbs.count},(_,index)=>{
  obbs.getMatrixAt(index,matrix)
  let m=matrix.elements,R=Math.hypot(m[0],m[2]),length=R>6?5.59:2.34
  return {x:m[12],z:m[14],c:m[0]/R,s:m[2]/R,h:length,w:length>5?1.61:1.14}
 })
 for(const entry of chase){
   const {rig,portrait,rain,eye,mode}=entry
   rig.sample(portrait,rain,t)
   eye.lerp(rig.eye,i?1-Math.exp(-.1*(mode==='bus'?12:7)):1)
   assert(Number.isFinite(eye.x+eye.y+eye.z))
   for(const a of poses){
     const dx=eye.x-a.x,dz=eye.z-a.z
     if(Math.abs(dx)>14||Math.abs(dz)>14)continue
     const separation=Math.max(Math.abs(dx*a.c+dz*a.s)-a.h,
       Math.abs(dx*a.s-dz*a.c)-(a.h>5?1.25:.94),eye.y-(a.h>5?4.81:1.89))
     if(separation<entry.clearance){entry.clearance=separation;entry.closestAt=round(t)}
     if(separation<=0){
       if(entry.clips%4===0)console.log('contact',t,mode,portrait,rain,'walker',walkers.follow.elements[12],walkers.follow.elements[14],'cam',eye.x,eye.z,'other',a.x,a.z,a.h)
       entry.clips++
     }
   }
 }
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
   if(d<0)collisions++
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
   for(const car of poses){
     const dx=x-car.x,dz=z-car.z
     if(Math.abs(dx)>9||Math.abs(dz)>9)continue
     const dend=Math.max(0,Math.abs(dx*car.c+dz*car.s)-car.h)
     const dside=Math.max(0,Math.abs(dx*car.s-dz*car.c)-car.w)
     clearance=Math.min(clearance,Math.hypot(dend,dside))
   }
 }
 for(let j=0;j<current.length;j++){
   const [x,_,z]=current[j]
   if(lastRoad)maxCarStep=Math.max(maxCarStep,Math.hypot(x-lastRoad[j][0],z-lastRoad[j][2]))
   for(let k=0;k<j;k++)nearestPair=Math.min(nearestPair,Math.hypot(current[k][0]-x,current[k][2]-z))
 }
 for(let j=0;j<people.length;j++){
   const [x,_,z]=people[j]
   for(const car of poses){
     const dx=x-car.x,dz=z-car.z
     if(Math.abs(dx)>9||Math.abs(dz)>9)continue
     const dend=Math.max(0,Math.abs(dx*car.c+dz*car.s)-car.h)
     const dside=Math.max(0,Math.abs(dx*car.s-dz*car.c)-car.w)
     footpathGap=Math.min(footpathGap,Math.hypot(dend,dside))
   }
   if(lastWalk)maxWalkerStep=Math.max(maxWalkerStep,Math.hypot(x-lastWalk[j][0],z-lastWalk[j][2]))
 }
 lastRoad=current;lastWalk=people
}
console.log({curbGap,footpathGap,maxCarStep,maxWalkerStep,nearestPair,collisions,gap,clearance,wrongLights,crossings,fleetGap,dockGap,mooredGap})
assert.ok(walkers.follow&&cars.coach&&walkers.people>=100&&obbs.count>=80)
assert.ok(curbGap>.25&&footpathGap>.65,'room for the full body and mirrors around every turn')
assert.ok(!collisions&&gap>.8,'oriented vehicle bodies must remain disjoint')
assert.ok(crossings>1000&&wrongLights===0&&clearance>.65,'walkers enter the central lanes in the parallel green phase')
assert.ok(fleetGap>32&&dockGap>2&&mooredGap>2,'moving hulls have clearance at the pier')
assert.ok(maxCarStep<2.1,'continuous turnarounds at the ends of streets')
assert.ok(maxWalkerStep<.16,'continuous walking')
assert.ok(nearestPair>2.8,'vehicles have room at the crossings')
const solar=[]
let previous=sunlight(1439),worstShift=0
for(let minute=0;minute<1440;minute++){
 const light=sunlight(minute)
 assert.ok(Math.abs(light.sun.length()-1)<1e-6)
 assert.ok(light.intensity>0)
 worstShift=Math.max(worstShift,previous.sun.distanceTo(light.sun))
 if(minute%60===0)solar.push({minute,sun:light.sun.toArray().map(round),light:round(light.intensity),night:round(light.stars)})
 previous=light
}
assert.ok(worstShift<.08,worstShift)
const cameras=chase.map(({mode,rain,portrait,clearance,closestAt,clips})=>({mode,portrait,rain,clearance:round(clearance),closestAt,clips}))
console.log('Chase camera clearance (m)',JSON.stringify(cameras))
assert(cameras.every(c=>c.clips===0))
const report={cameras,scene:'Victoria Reach',weather:'art-directed civil time',units:'metres, seconds, unit direction',checkedSeconds:540,roadSeconds:112,maxCarStep:round(maxCarStep),maxWalkerStep:round(maxWalkerStep),minVehicleCenters:round(nearestPair),
   curbSAT:round(curbGap),pedestrianClearance:round(footpathGap),vehicles:obbs.count,turningWheels:true,rainUmbrellas:umbrellas.count,people:walkers.people,signalWalkers:walkers.crossing.length,carSeparatingAxisGap:round(gap),crossingVehicleDistance:round(clearance),crossingSamples:crossings,wrongLights,
   minVesselCentreDistance:round(fleetGap),minMooringClearance:round(mooredGap),minDockClearance:round(dockGap),
   journeys:routes.map(round),maximumTravelPer0_1s:maxSteps.map(round),minimumDistanceFromLand:minShore.map(round),
   widestSolarDirectionStep:round(worstShift),solar,moments}
await writeFile('reports/motion.json',JSON.stringify(report,null,2)+'\n')
console.log('Live geometry checks passed',JSON.stringify({...report,solar:undefined,moments:undefined}))
