import * as T from 'three'
import {Kit, generator, pick, type Point} from './kit'

// Local +Z is the bow. Water is at approximately y=0. The lengths below are
// in scene metres before the scale of each boat is applied.
const ivory='#f8f1dd', timber='#b27342', iron='#162d38', steel='#a0afb2'
const gold='#f8cc70', jet='#102333'
const colours=['#087c6d','#1566a4','#bd4338','#077768']

function hull(ship:Kit,plane:T.Plane,livery:string){
 // A small loft through waterline stations, with a cambered deck overhang.
 // Each strip has its own normal and enamel colour. A black rubbing strake
 // projects from the waterline near the bollards.
 const keel:[number,number,number][]=[
  [-12.08,.50,.15],[-11.83,1.37,.11],[-11.2,2.27,.05],[-10.1,3.31,0],
  [-8.9,3.83,0],[-7.45,4.09,0],[-4.2,4.18,0],[3.6,4.18,0],
  [7.62,4.09,.01],[9,3.87,.06],[10,3.46,.16],[11,2.76,.28],[12.08,1.42,.48],[12.88,.14,.65]
 ]
 const sections:[number,number,string][]=[
   [-1.22,.61,'#932a22'],[.16,.88,livery],[1.15,.973,iron],[1.24,.993,jet],[1.38,1,ivory],
   [1.43,.986,livery],[1.65,.985,ivory],[1.78,1,timber]
 ]
 const pos:number[]=[],tints:number[]=[]
 const face=(a:Point,b:Point,c:Point,d:Point,color:string)=>{
   pos.push(...a,...b,...c,...c,...d,...a)
   const col=new T.Color(color)
   for(let j=0;j<6;j++)tints.push(col.r,col.g,col.b)
 }
 const vertex=(i:number,j:number,side:number):Point=>{
   const [z,w,r]=keel[i],[y,k]=sections[j]
   return [w*k*side,y+r*Math.max(0,(y-.2)/1.58),z*(.93+.07*k)]
 }
 for(let j=1;j<sections.length;j++){
   for(let i=1;i<keel.length;i++){
     for(const side of [-1,1]){
       face(vertex(i-1,j-1,side),vertex(i-1,j,side),vertex(i,j,side),vertex(i,j-1,side),sections[j-1][2])
     }
   }
   for(const i of [0,keel.length-1])face(vertex(i,j-1,-1),vertex(i,j-1,1),vertex(i,j,1),vertex(i,j,-1),sections[j-1][2])
 }
 const deck=sections.length-1
 for(let i=1;i<keel.length;i++){
   face(vertex(i-1,deck,-1),vertex(i,deck,-1),vertex(i,deck,1),vertex(i-1,deck,1),timber)
 }
 const g=new T.BufferGeometry()
 g.setAttribute('position',new T.Float32BufferAttribute(pos,3));g.setAttribute('color',new T.Float32BufferAttribute(tints,3))
 g.computeVertexNormals()
 const mesh=new T.Mesh(g,new T.MeshPhongMaterial({side:T.DoubleSide,vertexColors:true,specular:0x324044,shininess:36,clippingPlanes:[plane],clipShadows:true}))
 mesh.castShadow=mesh.receiveShadow=true
 ship.root.add(mesh)
 // Curved lower deck railings, forward and aft.
 for(const side of [-1,1]){
   for(let i=0;i<keel.length;i++){
     if(i===6||i===7)continue
     const [x,y,z]=vertex(i,deck,side)
     ship.cyl(x,y+.51,z,.043,1.07,ivory)
     if(!i||i===8)continue
     const [px,py,pz]=vertex(i-1,deck,side)
     for(const h of [.38,.7,1.05])ship.beam([px,py+h,pz],[x,y+h,z],h>1?.06:.027,h>1?timber:ivory)
   }
 }
}

export function ferryModel(ship:Kit,plane:T.Plane,id:number){
 const livery=colours[id%colours.length]
 const rnd=generator(4019+id)
 const box=ship.box.bind(ship),cyl=ship.cyl.bind(ship),beam=ship.beam.bind(ship)
 hull(ship,plane,livery)
 const light=new T.MeshLambertMaterial({color:'#bfd4da',emissive:'#ffd894',emissiveIntensity:.15})
 ship.material('lantern',light)
 const windows=new T.MeshPhongMaterial({color:'#4c7889',emissive:'#f9c574',emissiveIntensity:.18,shininess:65,specular:0x9fc6ce})
 ship.material('cabin',windows)
 const lamp=(x:number,y:number,z:number,w:number,h:number,d:number)=>box(x,y,z,w,h,d,ivory,0,'lantern')
 // Wall, floor, cabin lighting and passengers sit behind the arcade. The
 // hull windows never scroll, and the passengers travel in the boat's frame.
 for(let level=0;level<2;level++){
   const y=1.8+2.44*level
   const mid=level?.68:0
   const w=level?3.12:3.45
   const bays=level?7:9
   const spacing=1.92
   const length=bays*spacing
   const end=mid+length/2,back=mid-length/2
   box(0,y+1.14,mid,2*w-.08,2.23,length,ivory)
   box(0,y+.46,mid,2*w+.16,.91,length+.06,level?ivory:livery)
   box(0,y+.96,mid,2*w+.26,.12,length+.15,timber)
   box(0,y+1.52,mid,2*w+.035,1.11,length+.05,ivory,0,'cabin')
   box(0,y+2.15,mid,2*w+.45,.18,length+.52,ivory)
   box(0,y+2.35,mid,2*w+1.06,.25,length+1.44,level?ivory:livery)
   box(0,y+2.25,mid,2*w+1.11,.068,length+1.51,level?livery:gold)
   for(const side of [-1,1]){
     const x=side*(w+.26)
     for(let j=0;j<=bays;j++){
       const z=back+j*spacing
       box(x,y+1.1,z,.115,2.13,.118,ivory)
       if(j===bays)break
       const centre=z+spacing*.5
       lamp(x,y+2.06,centre,.107,.051,1.38)
       if(j===0||j===bays-1){
         box(side*(w+.051),y+1,centre,.09,2.05,1.13,level?livery:ivory)
         box(side*(w+.106),y+1.42,centre,.05,.94,.83,jet)
         box(side*(w+.14),y+1.42,centre,.03,.80,.70,'#608794',0,'glazed')
         box(side*(w+.19),y+.87,centre+.34,.08,.04,.34,gold)
         continue
       }
       if(rnd()>.25){
         const seat=side*(w+.14)
         const h=y+1.29+rnd()*.21
         const zs=centre+(rnd()-.5)*.58
         const hair=pick(rnd,['#2f2526','#1d2632','#684331','#473337'])
         const skin=pick(rnd,['#b37454','#c79568','#eead8b','#804a38'])
         const shirt=pick(rnd,['#194a5e','#c65a36','#635365','#475c73','#5b715e','#eedece'])
         ship.shape('ball',seat,h-.416,zs,.154,.284,.23,shirt)
         ship.shape('ball',seat,h-.093,zs,.112,.133,.117,skin)
         ship.shape('ball',seat,h,zs,.13,.165,.133,skin)
         ship.shape('ball',seat-side*.022,h+.072,zs-.025,.137,.123,.144,hair)
         for(const arm of [-1,1]){
           beam([seat,h-.284,zs+arm*.161],[seat+side*.093,h-.524,zs+arm*.25],.073,shirt)
           beam([seat+side*.093,h-.524,zs+arm*.25],[x+side*.051,y+1.042,zs+arm*.09],.048,skin)
         }
       }
     }
     box(x+side*.078,y+1.02,mid,.089,.081,length,timber)
     box(x+side*.072,y+.711,mid,.062,.52,length,level?ivory:livery)
     box(x,y+.38,mid,.055,.08,length,ivory)
     if(!level)box(x,y+.60,mid,.063,.13,length,gold)
     for(const zz of [end,back]){
       for(let n=-2;n<=2;n++)box(n*1.15,y+1.51,zz+(zz===end?.055:-.055),.094,1.21,.13,ivory)
     }
   }
 }
 // Aft observation gallery and forward mooring lights.
 for(const side of [-1,1]){
   for(let i=0;i<=4;i++)cyl(side*3.82,4.74,-9.23+i*.77,.036,.97,ivory)
   for(const h of [4.59,4.88,5.19]){
     box(side*3.82,h,-7.69,.063,.059,3.1,h>5?timber:ivory)
     box(0,h,-9.23,7.62,.056,.061,h>5?timber:ivory)
   }
 }
 for(let i=-3;i<=3;i++)cyl(i,4.74,-9.23,.031,.98,ivory)
 // Pilot house with a forward brow and a small access landing.
 box(0,5.12,7.7,5.92,1.66,1.66,ivory)
 box(0,5.83,7.62,6.07,.92,2,jet)
 box(0,6.42,7.63,6.38,.23,2.43,livery)
 for(let i=-3;i<=3;i++)ship.shape('cube',i*.86,5.79,8.64,.064,1.07,.094,ivory,0,'std',.095)
 lamp(0,6.17,8.68,1.5,.072,.072)
 for(const side of [-1,1]){
   const x=side*3.33
   const rail=side*3.46
   for(let k=0;k<=10;k++)cyl(rail,7.09,-6.29+1.43*k,.03,.99,ivory)
   for(const h of [6.93,7.21,7.55]){
     box(rail,h,.86,.05,.054,14.3,ivory)
     box(0,h,side*7.15+.86,6.95,.052,.049,ivory)
   }
   for(let j=-2;j<=2;j++){
     const z=j*3.38
     // Cylinder-shaped fender pairs hung by two short lashings.
     const f=side*4.12
     for(const dz of [-.15,.15])beam([f,2.04,z+dz],[side*3.76,2.66,z+dz*1.55],.025,timber)
     cyl(f,1.52,z,.285,1.16,jet)
     cyl(f,1.94,z,.297,.087,steel)
     cyl(f,1.12,z,.297,.087,steel)
   }
   // Lifebelts with alternating retroreflective bands.
   for(const z of [-4.05,4.65]){
     const ring=(a:number):Point=>[side*3.53,5.19+Math.cos(a)*.385,z+Math.sin(a)*.385]
     for(let i=0;i<16;i++)beam(ring(i*Math.PI/8),ring((i+1)*Math.PI/8),.094,i%4===0?ivory:'#ff6026')
   }
   for(let i=-1;i<=1;i++){
     const z=-2.63+i*1.9
     const center=side*2.45
     box(center,6.81,z,.24,.45,.32,iron)
     ship.shape('cylinder',center,7.17,z,.38,1.72,.38,ivory,0,'std',Math.PI/2)
     for(const dz of [-.49,.49])ship.shape('cylinder',center,7.17,z+dz,.397,.075,.397,timber,0,'std',Math.PI/2)
   }
   box(x,6.86,7,.4,.48,.73,iron)
   box(x+side*.18,6.93,7,.17,.22,.52,side<0?'#49efac':'#ff3734',0,'flat')
   for(const z of [-9.5,9.8]){
     cyl(side*1.91,2.05,z,.14,.48,iron)
     cyl(side*1.91,2.27,z,.20,.087,iron)
   }
   if(typeof document!=='undefined')ship.sign(side*3.844,2.49,0,4.5,.46,'BAY   •   0'+(id+1),livery,'#fff6df',side*Math.PI/2)
 }
 // Funnel, ventilation louvres, radar, mast and signal lamp.
 box(0,7.45,-1,1.5,1.62,2.58,livery)
 box(0,7.95,-1,1.51,.38,2.61,ivory)
 box(0,8.31,-1,1.55,.34,2.64,jet)
 for(let j=0;j<4;j++)box(0,7.06+.16*j,-1,1.57,.075,1.6,iron)
 cyl(0,8.97,4.4,.1,4.59,ivory)
 for(const side of [-1,1])beam([side*1.38,6.63,4.37],[0,9.12,4.41],.065,ivory)
 box(0,9.2,4.4,3.21,.145,.16,ivory)
 box(0,9.95,4.4,1.76,.25,.57,ivory)
 cyl(0,11.32,4.4,.125,.24,'#fffbd4',false,'flat')
 return (night:number)=>{
   windows.emissiveIntensity=.043+.87*night
   light.emissiveIntensity=.25+1.75*night
 }
}
