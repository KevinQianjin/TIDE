import type {Reflections} from './surfaces'
import * as T from 'three'
import {Kit,paint,pick,generator} from './kit'
import type {Climate} from './atmosphere'

const names=[
 ['海隅冰室','HARBOUR CAFÉ','#883d34'],['南岸書局','SOUTH BOOKS','#35486a'],['上環茶行','BAY TEA','#2c625b'],
 ['東港大藥房','PHARMACY','#267965'],['金帆麵家','GOLDEN SAIL','#92563d'],['海域辦事處','VICTORIA WATERS','#0a5473'],
 ['新記果欄','GREEN MARKET','#536f3e'],['萬里照相館','THE PHOTO LAB','#355271'],['藍灣銀行','BLUE BAY BANK','#165884'],
 ['風巷花店','THE FLORIST','#754461'],['山下工房','WORKSHOP','#774934'],['海港客運','FERRY LINES','#0c697d']
]
const windows=['#df985b','#e3dbb4','#c7906a','#83b3b8','#617b76','#ac7a61']
function shop(index:number,air:Climate,cube:Reflections){
 const r=generator(764+index)
 const [zh,en,color]=names[index]
 const tex=paint(768,384,c=>{
   const rear=c.createLinearGradient(0,60,0,384)
   rear.addColorStop(0,'#16262c');rear.addColorStop(.46,'#846c50');rear.addColorStop(1,'#413933')
   c.fillStyle=rear;c.fillRect(0,0,768,384)
   for(let side=0;side<4;side++){
     const x=side*190
     c.fillStyle='#674c3d';c.fillRect(x+6,194,173,176)
     for(let y=209;y<373;y+=36){
       c.fillStyle='#2d2128';c.fillRect(x+5,y,173,25)
       for(let z=0;z<10;z++){
         const h=r()*16+6
         c.fillStyle=pick(r,windows);c.fillRect(x+11+z*16,y+23-h,13,h)
       }
       c.fillStyle='#bf9963';c.fillRect(x+7,y+24,170,2)
     }
     c.fillStyle='#efdeb0';c.fillRect(x+37,118,104,6)
     c.fillStyle='#b49663';c.fillRect(x+37,124,104,4)
     c.fillStyle='#704535';c.fillRect(x+29,141,92,44)
     c.fillStyle='#ebdcaa';c.font='700 16px "Microsoft JhengHei",sans-serif'
     c.fillText(en,x+33,161,85);c.fillRect(x+37,171,60,3)
   }
   c.fillStyle='rgba(22,59,75,.42)';c.fillRect(0,105,768,284)
   for(let x=0;x<800;x+=96){
     c.beginPath();c.moveTo(x,111);c.lineTo(x+33,111);c.lineTo(x-41,355);c.lineTo(x-68,355);c.closePath()
     c.fillStyle='rgba(158,203,233,.13)';c.fill()
     c.fillStyle='#172b38';c.fillRect(x,104,7,278);c.fillRect(x,202,96,6)
   }
   c.fillStyle=color;c.fillRect(0,0,768,104)
   c.fillStyle='#ffe9c0';c.textAlign='center';c.textBaseline='middle'
   c.font='800 57px "Microsoft JhengHei",sans-serif';c.fillText(zh,384,40,560)
   c.font='700 24px Arial';c.fillText(en,384,83,482)
   c.fillRect(16,46,112,3);c.fillRect(640,46,112,3)
   c.fillStyle='#474344';c.fillRect(0,369,768,15)
   c.fillStyle='#090e13';c.fillRect(0,0,12,384);c.fillRect(756,0,12,384)
 })
 const m=new T.MeshLambertMaterial({map:tex})
 m.onBeforeCompile=s=>{
   Object.assign(s.uniforms,{shops:{value:air.surfaces.get('shop')},streetImage:cube.sky,
     row:{value:[3,1,3,2,3,2,0,2,2,0,1,2][index]}},air.u)
   s.fragmentShader='uniform float uNight,uRain,row;uniform samplerCube streetImage;uniform sampler2D shops;\n'+s.fragmentShader.replace('#include <opaque_fragment>',`
    vec3 norm=inverseTransformDirection(normal,viewMatrix);
    vec3 dir=inverseTransformDirection(normalize(vViewPosition),viewMatrix);
    vec3 rf=reflect(-dir,norm);
    vec2 uv=vMapUv;
    float edge=min(min(uv.x,1.-uv.x),min(uv.y,.724-uv.y));
    float glass=smoothstep(.014,.03,edge)*smoothstep(.025,.037,uv.y);
    vec2 decal=vec2(uv.x,(uv.y-.041)/.68);
    vec2 inside=decal-vec2(dir.x*norm.z-dir.z*norm.x,dir.y)*vec2(.094,.13);
    inside=clamp(.92*inside+.04,vec2(.015,.04),vec2(.985,.963));
    vec3 shop=texture2D(shops,vec2(inside.x,(inside.y+row)*.25)).rgb;
    vec3 env=textureCube(streetImage,rf).rgb;
    float oblique=pow(1.-clamp(dot(dir,norm),.0,1.),2.);
    float mullion=1.-smoothstep(.011,.029,abs(fract(decal.x*4.+.5)-.5));
    vec3 lit=shop*(.72+1.08*uNight)+vec3(.027,.035,.037);
    vec3 glazing=mix(lit,env*vec3(.64,.84,.91),.235+.48*oblique+.051*uRain);
    glazing=mix(glazing,vec3(.018,.027,.033)+.09*env,mullion);
    float spill=smoothstep(.46,.73,uv.y);
    outgoingLight+=diffuseColor.rgb*(.24+1.22*uNight)*(.51+.53*spill);
    outgoingLight=mix(outgoingLight,glazing,glass);
    #include <opaque_fragment>`)
 }
 return m
}

export function architecture(k:Kit,air:Climate,cube:Reflections){
 for(let i=0;i<names.length;i++)k.material('shop'+i,shop(i,air,cube))
 const r=generator(163)
 const b=k.box.bind(k),cy=k.cyl.bind(k)
 function podium(x:number,z:number,w:number,d:number){
    for(let wall=0;wall<4;wall++){
      const yaw=Math.PI*.5*wall
      const area=wall%2?d:w
      const depth=(wall%2?w:d)*.5
      const stores=Math.max(1,Math.round(area/8))
      const unit=area/stores
      const sn=Math.sin(yaw),cs=Math.cos(yaw)
      for(let j=0;j<stores;j++){
        const across=(j+.5)*unit-area*.5
        const at=(dx:number,y:number,dz:number,l:number,h:number,width:number,color:string,family='std')=>{
          b(x+cs*(across+dx)+sn*(depth+dz),y,z-sn*(across+dx)+cs*(depth+dz),l,h,width,color,yaw,family)
        }
        const id=Math.floor(r()*names.length)
        at(0,1.91,.704,unit-.23,2.92,.13,'#ffffff','shop'+id)
        at(-unit*.5,.38+1.63,.64,.19,3.24,.48,'#575a5a')
        at(0,3.61,1.06,unit,.17,1.18,pick(r,['#445162','#78644e','#ab594c','#396861']))
        at(0,3.49,1.24,unit*.72,.076,.13,'#ffedb2','lamps')
        at(0,.462,1,unit-.38,.132,.62,'#969993')
        at(0,1.61,.794,.074,2.32,.054,'#303841')
        if(r()>.79){
          at(.21,1.36,.859,.048,.48,.075,'#b9af8f')
          at(unit*.32,1.1,1.27,.94,1.35,.28,'#454742')
          at(unit*.32,1.13,1.43,.84,1.16,.07,'#b28d5d')
        }
      }
    }
 }
 function skin(x:number,z:number,w:number,d:number,h:number,style:string,base:number){
   if(base<1)podium(x,z,w,d)
   const high=style==='slab',apart=style==='apart'||style==='tall'
   const top=base+h
   const floors=style==='apart'?9:style==='tall'?18:high?26:6
   const dy=(h-3.6)/floors
   for(let side of [-1,1]){
     const outer=x+side*(w*.5+.12)
     const front=z+side*(d*.5+.12)
     if(apart){
       for(let j=1;j<floors;j++){
         const y=base+3.6+j*dy
         b(x,y+.82,front+side*.73,w*.724,.064,.062,'#94a4af')
         b(x,y+.39,front+side*.73,w*.724,.038,.043,'#aebac1')
         for(let column=-2;column<=2;column++){
           b(x+column*w*.18,y+.44,front+side*.73,.058,.846,.068,'#8998a6')
         }
         if(j%2===0){
           b(outer,y+1.1,z-d*.20,.82,.65,1.26,'#b5babb')
           b(outer+side*.426,y+1.1,z-d*.20,.06,.45,.86,'#586770')
         }
       }
       b(outer,base+(h+4)*.5,z-d*.27,.26,h-4,.23,'#949a98')
     }
     if(high||style==='hall'){
       for(let j=0;j<10;j++){
         const color=j%3===0?'#b1c5ca':'#5c8296'
         b(x+w*(j/10-.5),base+(h+3.6)*.5,front,.103,h-3.6,.18,color)
         b(outer,base+(h+3.6)*.5,z+d*(j/10-.5),.16,h-3.6,.103,color)
       }
       b(x+w*.477,base+(h+3.6)*.5,front,.13,h-3.6,.19,'#65def1',0,'lamps')
       b(x,top+.002,front,w,.159,.25,'#ffa76c',0,'lamps')
     }
     b(x,top+.773,z+side*(d*.5-.12),w,.484,.21,'#c6c9c6')
     b(outer-side*.25,top+.773,z,.21,.484,d,'#dadedc')
   }
   const mainRiser=top+.77
   b(x,mainRiser,z,w*.684,.22,.18,'#737e85')
   for(let i=0;i<4;i++)b(x-w*.22+i*w*.16,mainRiser,z+d*.087,.155,.195,d*.284,'#657080')
   if(h>22){
     const cx=x+w*.28,cz=z-d*.23
     cy(cx,top+1.7,cz,1.49,2.25,'#8e9ca1',true)
     for(let j=0;j<3;j++)cy(cx,top+.92+j*.85,cz,1.56,.104,'#d1d4d1',true)
     cy(cx,top+2.88,cz,.47,.256,'#666e79')
   }
 }
 return {skin}
}