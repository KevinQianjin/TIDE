import * as T from 'three'
import {Kit} from './kit'
import {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js'
import type {Climate} from './atmosphere'

type Joints={root:T.Matrix4;legs:T.Matrix4[];arms:T.Matrix4[];calves:T.Matrix4[];ankles:T.Matrix4[]}
type Profile=[number,number,number,number?][]

// Near-camera service technician. Local forward is +X and the sole is the datum.
// Cross-sections keep the shoulder, jacket, trousers and sleeves continuous.
function tailored(k:Kit,plane:T.Plane,profile:Profile,color:string,shine=10){
 const count=24,xyz:number[]=[],indices:number[]=[]
 profile.forEach(([y,depth,width,offset],j)=>{
   for(let i=0;i<count;i++){
     const theta=i*2*Math.PI/count
     xyz.push(Math.cos(theta)*depth+(offset||0),y,Math.sin(theta)*width)
     if(!j)continue
     const a=(j-1)*count+i,b=(j-1)*count+(i+1)%count
     indices.push(a,a+count,b,b,a+count,b+count)
   }
 })
 const g=new T.BufferGeometry()
 g.setAttribute('position',new T.Float32BufferAttribute(xyz,3))
 g.setIndex(indices);g.computeVertexNormals()
 const mesh=new T.Mesh(g,new T.MeshPhongMaterial({color,shininess:shine,specular:0x1b222e,side:T.DoubleSide,clippingPlanes:[plane]}))
 mesh.receiveShadow=true
 k.root.add(mesh)
}
export function technician(root:T.Group,plane:T.Plane,air:Climate,rig:Joints){
 const yellow='#ffb41f',navy='#18314b',ink='#101827',pants='#273b51',shoe='#493729',reflect='#d6f2eb'
 const skin='#bc8466',shade='#975947',black='#211e23',blue='#2267a3'
 const part=(pose:T.Matrix4,build:(k:Kit)=>void)=>{
    const k=new Kit(plane,false)
    build(k)
    const group=k.finish()
    group.matrix=pose;group.matrixAutoUpdate=false
    group.onBeforeRender=()=>{group.matrixWorldNeedsUpdate=true}
    root.add(group)
 }
 part(rig.root,k=>{
   const b=k.box.bind(k)
   const oval=(x:number,y:number,z:number,d:number,h:number,w:number,c:string)=>k.shape('ball',x,y,z,d,h,w,c)
   tailored(k,plane,[[.79,.052,.10],[.81,.118,.16],[.91,.134,.169],[1.05,.125,.146]],pants)
   tailored(k,plane,[[.92,.12,.161],[.94,.135,.17],[1.12,.116,.148],[1.29,.135,.182,.01],[1.383,.122,.203],[1.423,.10,.172],[1.48,.064,.086],[1.48,0,0]],navy)
   tailored(k,plane,[[.948,.147,.182],[.972,.144,.178],[1.13,.129,.166],[1.306,.147,.202,.013],[1.396,.134,.193],[1.458,.089,.122]],yellow)
   for(const y of [1.047,1.115]){
     tailored(k,plane,[[y,.143,.18],[y+.042,.139,.177]],reflect,55)
   }
   k.cyl(.003,1.492,0,.067,.126,skin,true)
   k.cyl(0,1.455,0,.096,.075,navy,true)
   k.cyl(.001,1.487,0,.091,.015,blue,true)
   b(.154,1.226,0,.012,.32,.012,navy)
   b(.144,1.071,0,.009,.214,.014,navy)
   for(const s of [-1,1]){
     k.beam([.106,1.411,s*.09],[.128,1.158,s*.09],.038,reflect,'std',true)
     k.beam([-.11,1.411,s*.09],[-.125,1.158,s*.09],.038,reflect,'std',true)
     b(.14,1.283,s*.085,.024,.094,.083,navy)
     b(.155,1.292,s*.085,.003,.058,.067,blue)
     b(.156,1.30,s*.085,.006,.025,.049,reflect)
     k.beam([.106,1.375,s*.137],[0,1.44,s*.14],.028,ink,'std',true)
     k.beam([-.158,1.37,s*.11],[0,1.44,s*.14],.031,ink,'std',true)
     b(-.172,1.251,.135*s,.127,.264,.04,navy)
     b(-.187,1.22,.151*s,.062,.142,.018,blue)
     b(.005,.94,s*.17,.103,.09,.046,ink)
   }
   // Radio, spare tools, inspection bag.
   const pouch=(x:number,y:number,d:number,h:number,w:number,r:number,color:string)=>{
     const cloth=new T.MeshPhongMaterial({color,clippingPlanes:[plane],specular:0x223241,shininess:17})
     const bag=new T.Mesh(new RoundedBoxGeometry(d,h,w,3,r),cloth)
     bag.position.set(x,y,0);bag.receiveShadow=true;k.root.add(bag)
   }
   pouch(-.187,1.237,.157,.341,.286,.048,ink)
   pouch(-.242,1.223,.094,.29,.259,.037,navy)
   pouch(-.282,1.194,.037,.149,.218,.018,blue)
   for(const side of [-1,1]){
     k.beam([-.268,1.329,.087*side],[-.292,1.11,.10*side],.0063,'#6f8489')
     k.beam([-.225,1.374,.063*side],[-.181,1.431,.042*side],.0119,ink)
     b(-.304,1.244,.094*side,.009,.042,.014,'#96a3a3')
     b(-.303,1.157,.037*side,.006,.011,.061,'#153654')
   }
   k.beam([-.181,1.431,.042],[-.181,1.431,-.042],.012,ink)
   b(-.279,1.331,0,.019,.033,.225,reflect)
   if(typeof document!=='undefined')k.sign(-.301,1.21,0,.161,.042,'WATER','#2267a3','#ebffff',-Math.PI/2)
   b(.142,1.318,.113,.051,.102,.067,ink)
   k.cyl(.13,1.41,.128,.008,.098,ink)
   b(.17,1.34,.113,.011,.016,.05,'#49ddca')
   // Head with temple pieces, ears, eyebrows, short hair and a safety helmet.
   tailored(k,plane,[[1.502,.019,.043,.067],[1.527,.067,.07,.034],[1.562,.085,.089,.026],[1.616,.096,.096,.021],[1.648,.103,.098,.019],[1.721,.101,.097,.018],[1.765,.065,.07],[1.782,0,0]],skin)
   oval(-.039,1.678,0,.082,.112,.107,black)
   oval(.122,1.61,0,.014,.026,.017,skin)
   oval(.129,1.598,0,.012,.012,.017,skin)
   oval(.111,1.567,0,.008,.006,.032,shade)
   for(const s of [-1,1]){
     oval(.0,1.61,.097*s,.022,.036,.013,skin)
     oval(.101,1.641,.045*s,.014,.008,.018,black)
     oval(.101,1.662,.047*s,.012,.006,.026,black)
     oval(-.008,1.659,.087*s,.04,.053,.015,black)
     k.beam([-.035,1.705,.1*s],[.04,1.534,.077*s],.0075,navy)
     k.beam([.044,1.518,.07*s],[.062,1.503,.0],.0075,navy)
     b(.0,1.704,.113*s,.08,.016,.009,reflect)
   }
   oval(.031,1.71,0,.163,.015,.136,'#ffbe10')
   oval(.005,1.719,0,.141,.113,.126,'#ffce29')
   oval(.023,1.727,0,.115,.11,.045,'#f5a913')
   for(const s of [-1,1]){
     oval(.019,1.733,.049*s,.105,.094,.016,'#f2af1f')
     for(let j=0;j<3;j++)b(-.06+.027*j,1.766,.112*s,.018,.01,.009,'#8c611c')
     b(-.098,1.68,.046*s,.046,.014,.058,ink)
   }
   b(.139,1.75,0,.012,.039,.058,navy)
   b(.147,1.75,0,.008,.027,.037,reflect)
 })
 for(let i=0;i<2;i++){
   const side=i*2-1
   part(rig.legs[i],k=>{
     tailored(k,plane,[[-.428,.069,.063],[-.364,.085,.076],[-.254,.087,.081],[-.115,.097,.09],[.01,.102,.09],[.05,.084,.081]],pants)
     k.box(-.023,-.221,side*.081,.117,.133,.025,navy)
     k.box(-.022,-.168,side*.094,.131,.034,.012,blue)
     k.shape('ball',.054,-.413,0,.046,.087,.056,ink)
   })
   part(rig.calves[i],k=>{
     tailored(k,plane,[[-.39,.066,.062],[-.313,.066,.065],[-.224,.07,.063,-.006],[-.147,.078,.073,-.012],[-.088,.08,.071,-.003],[.039,.069,.067]],pants)
     k.cyl(0,-.269,0,.073,.018,reflect)
     k.cyl(0,-.348,0,.075,.089,shoe)
   })
   part(rig.ankles[i],k=>{
     k.shape('ball',.056,.006,0,.146,.064,.073,shoe)
     k.shape('ball',.072,-.039,0,.149,.023,.075,ink)
     k.cyl(.004,.056,0,.074,.109,shoe)
     for(let n=0;n<3;n++)k.box(.068+.021*n,.072-.011*n,0,.008,.009,.083,'#b58759')
   })
   part(rig.arms[i],k=>{
     k.shape('ball',0,-.018,0,.08,.088,.083,navy)
     tailored(k,plane,[[-.314,.061,.054],[-.18,.075,.066],[-.12,.087,.074],[0,.084,.078]],navy)
     k.cyl(0,-.115,0,.085,.043,blue)
     k.cyl(0,-.161,0,.078,.012,reflect)
     k.shape('ball',0,-.31,0,.06,.063,.059,navy)
     k.beam([0,-.298,0],[.122,-.54,side*.005],.056,navy)
     k.beam([.085,-.48,0],[.108,-.525,0],.058,yellow)
     k.shape('ball',.133,-.568,0,.043,.066,.038,ink,0,'std',0,.32)
     k.shape('ball',.17,-.559,-side*.012,.021,.034,.02,ink)
   })
 }
 // One light local to the near shot is activated only in the walker camera.
 const fill=new T.PointLight('#ffdcac',0,6,2)
 root.add(fill)
 return (active:boolean)=>{
    fill.intensity=active?2.1+8*air.u.uNight.value:0
    fill.position.setFromMatrixPosition(rig.root)
    fill.position.z-=1.2;fill.position.y+=2.6
 }
}
