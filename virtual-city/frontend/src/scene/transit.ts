import * as T from 'three'
import {paint} from './kit'
import type {Climate} from './atmosphere'

// The route plates, painted service panels and window shades stay attached to
// the actual chassis. Both ends share one fixture per fleet, including in turns.
export function transitDetails(root:T.Group,bases:T.Matrix4[],plane:T.Plane,air:Climate){
 if(typeof document==='undefined')return ()=>{}
 const back=paint(512,672,c=>{
   function rect(x:number,y:number,w:number,h:number,fill:string){
     c.fillStyle=fill;c.fillRect(x,y,w,h)
   }
   function label(s:string,x:number,y:number,size:number,fill:string){
     c.textAlign='left';c.font='bold '+size+'px "Microsoft JhengHei", Arial, sans-serif'
     c.fillStyle=fill;c.fillText(s,x,y)
   }
   rect(0,0,512,672,'#1e2b31')
   const sky=c.createLinearGradient(0,10,0,243)
   sky.addColorStop(0,'#7999a2')
   sky.addColorStop(.48,'#394e58')
   sky.addColorStop(1,'#233143')
   c.fillStyle=sky;c.fillRect(12,14,488,228)
   for(let x of [34,118,270,366,454]){
     c.fillStyle='#192b34'
     c.beginPath();c.roundRect(x-26,195,57,60,9);c.fill()
   }
   rect(12,139,488,6,'#889d96')
   rect(12,154,488,3,'#889d96')
   for(const x of [45,255,472])rect(x,14,5,224,'#182934')
   rect(24,18,192,110,'#111e25')
   label('18X',35,100,84,'#ffbb4a')
   label('VICTORIA',315,223,27,'#fbf9eb')
   rect(0,240,512,16,'#0e1924')
   rect(0,255,512,215,'#eae0c5')
   rect(0,257,512,198,'#006a73')
   for(let i=0;i<6;i++){
     c.lineWidth=3
     c.strokeStyle='#51c7bd'
     c.beginPath();c.arc(450,487,i*30+40,Math.PI,2*Math.PI);c.stroke()
   }
   c.fillStyle='#ffd487';c.beginPath();c.arc(429,347,44,0,Math.PI*2);c.fill()
   label('海隅灣',23,340,62,'#fff8e0')
   label('VICTORIA REACH',24,383,32,'#feeab9')
   label('HARBOUR    •    PIER    •    MARKET',26,427,19,'#a2efe2')
   rect(0,471,512,201,'#27323a')
   for(let i=0;i<11;i++){
     rect(20,486+i*15,472,9,i%4===0?'#374956':'#43535c')
     rect(20,486+i*15,472,3,'#74818a')
   }
   for(let x of [94,259,413])rect(x,484,6,165,'#27343b')
   rect(359,644,135,26,'#162331')
   label('ELECTRIC',372,665,20,'#f0ebd2')
 })
 const front=paint(512,128,c=>{
   c.fillStyle='#071422';c.fillRect(0,0,512,128)
   c.fillStyle='#ffb350';c.font='bold 96px Arial';c.fillText('18X',9,100,176)
   c.font='700 57px "Microsoft JhengHei", sans-serif';c.fillText('海隅碼頭',207,66,265)
   c.font='bold 32px Arial';c.fillText('VICTORIA PIER',211,110,275)
 })
 const side=paint(1024,64,c=>{
   c.fillStyle='#0d615e';c.fillRect(0,0,1024,64)
   c.font='bold 41px "Microsoft JhengHei", sans-serif'
   c.fillStyle='#ffefc7';c.textAlign='center'
   c.fillText('18X      海隅灣      •      VICTORIA   REACH      •      海濱線',512,47,949)
 })
 const parts:{fixture:T.InstancedMesh;pose:T.Matrix4}[]=[]
 function panel(texture:T.Texture,w:number,h:number,angle:number,x:number,y:number,z:number){
   const mat=new T.MeshBasicMaterial({map:texture,clippingPlanes:[plane]})
   if(texture===back){
     mat.customProgramCacheKey=()=> 'busPaint'
     mat.onBeforeCompile=s=>{
       s.uniforms.uNight=air.u.uNight
       s.fragmentShader='uniform float uNight;\n'+s.fragmentShader.replace('#include <opaque_fragment>',`
       float led=step(vMapUv.x,.437)*step(.815,vMapUv.y);
       outgoingLight*=mix(.75-.42*uNight,1.05+1.75*uNight,led);
       #include <opaque_fragment>
       `)
     }
   }
   const fixture=new T.InstancedMesh(new T.PlaneGeometry(w,h),mat,bases.length)
   fixture.name='Harbour line · route panel'
   fixture.instanceMatrix.setUsage(T.DynamicDrawUsage);fixture.frustumCulled=false
   root.add(fixture)
   parts.push({fixture,pose:new T.Matrix4().makeRotationY(angle).setPosition(x,y,z)})
 }
 panel(back,2.28,3.00,-Math.PI/2,-5.528,2.64,0)
 panel(front,2.11,.49,Math.PI/2,5.56,2.62,0)
 panel(side,6.83,.41,0,-1.26,2.62,1.297)
 panel(side,6.83,.41,Math.PI,-1.26,2.62,-1.297)
 const matrix=new T.Matrix4()
 return ()=>{
   for(const {fixture,pose} of parts){
     bases.forEach((base,i)=>fixture.setMatrixAt(i,matrix.multiplyMatrices(base,pose)))
     fixture.instanceMatrix.needsUpdate=true
   }
 }
}
