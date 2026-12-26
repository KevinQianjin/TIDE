import * as T from 'three'
import {Kit,paint,generator,pick,type Point} from './kit'
import type {Climate} from './atmosphere'

const palette=['#c0ddab','#9dc39e','#b9d4a7','#9db79c','#cdcc90','#e2eabc','#cedfa3','#83b08f']
const summer=['#d6e4a3','#cad59b','#d3da86','#eff2b8','#a4c7a3']
const bark=['#8d8175','#9a9680','#96836e','#76705f']

function branches(k:Kit,air:Climate){
 const wood=new T.MeshLambertMaterial({map:air.surfaces.get('bark')})
 wood.onBeforeCompile=s=>{
   Object.assign(s.uniforms,air.u)
   s.vertexShader=s.vertexShader.replace('#include <uv_vertex>',`
     #include <uv_vertex>
     vMapUv*=vec2(.69,1.36);
     vMapUv+=fract(instanceMatrix[3].xz*.81);
   `)
   s.fragmentShader='uniform float uWet;\n'+s.fragmentShader.replace('#include <opaque_fragment>',`
      outgoingLight=outgoingLight*vec3(1.64,2.01,2.39)*(1.-.25*uWet);
      #include <opaque_fragment>`)
 }
 k.material('bark',wood)
 const mat=new T.MeshLambertMaterial({map:air.surfaces.get('foliage'),side:T.DoubleSide,alphaTest:.24,alphaToCoverage:true})
 mat.onBeforeCompile=s=>{
   Object.assign(s.uniforms,air.u)
   s.vertexShader='uniform float uClock,uRain;varying vec3 foliageAt;\n'+s.vertexShader.replace('#include <uv_vertex>',`
     #include <uv_vertex>
     float species=mod(float(gl_InstanceID),4.);
     vec2 variant=vec2(mod(species,2.),floor(species*.5));
     vMapUv=uv*.493+variant*.5+.003;
   `).replace('#include <begin_vertex>',`
     #include <begin_vertex>
     vec3 base=instanceMatrix[3].xyz;
     float gust=dot(base.xz,vec2(.23,.12))-uClock*1.35;
     float rustle=sin(1.61*gust+base.y*.62)+.25*cos(uClock*4.7+base.x*1.35);
     float lean=(.022+.063*uRain)*uv.y*uv.y;
     transformed.x+=lean*rustle;
     transformed.z+=lean*(.48+.83*sin(gust+base.y));
     foliageAt=(instanceMatrix*vec4(transformed,1.)).xyz;
   `)
   s.fragmentShader='varying vec3 foliageAt;uniform vec3 uSun,uSunDir;uniform float uNight,uWet;\n'+s.fragmentShader.replace('#include <opaque_fragment>',`
     vec3 v=normalize(foliageAt-cameraPosition);
     float scatter=pow(max(dot(v,uSunDir),0.),3.);
     float crown=smoothstep(2.,6.5,foliageAt.y);
     float rim=pow(1.-min(1.,abs(dot(normalize(normal),normalize(vViewPosition)))),3.);
     float sunward=clamp(.24+.9*crown,.0,1.);
     vec3 leaf=diffuseColor.rgb*vec3(.97,1.09,.91);
     vec3 transmission=leaf*(vec3(.28,.30,.24)*(.33+.67*crown)+(.44+.47*scatter)*uSun*sunward);
     outgoingLight=outgoingLight*(.69+.49*crown)+transmission*(1.-.86*uNight);
     outgoingLight*=1.-uWet*.22;
     outgoingLight+=rim*(.022+.028*uWet)*crown*vec3(.66,.84,.95)*(1.-.76*uNight);
     #include <opaque_fragment>
   `)
 }
 k.material('canopy',mat)
 // Smaller leaves merge into the crown at distance. Keep its canopy
 // silhouette as the thin cutout texture falls through the mip chain.
 const crown=new T.MeshLambertMaterial({map:air.surfaces.get('trees'),side:T.DoubleSide,alphaTest:.34,alphaToCoverage:true})
 crown.customProgramCacheKey=()=>'crown-understorey'
 crown.onBeforeCompile=s=>{
   Object.assign(s.uniforms,air.u)
   s.vertexShader='uniform float uClock,uRain;varying float edgeLight;\n'+s.vertexShader.replace('#include <uv_vertex>',`
     #include <uv_vertex>
     float tile=mod(float(gl_InstanceID),4.);
     vMapUv=uv*.49+.005+vec2(mod(tile,2.),floor(tile*.5))*.5;
   `).replace('#include <begin_vertex>',`
     #include <begin_vertex>
     vec3 centre=instanceMatrix[3].xyz;
     float gust=sin(dot(centre.xz,vec2(.23,.12))-1.35*uClock);
     transformed.x+=gust*uv.y*(.011+.021*uRain);
     edgeLight=.63+.32*uv.y+.14*clamp((centre.y-3.)*.25,0.,1.);
   `)
   s.fragmentShader='varying float edgeLight;uniform float uNight,uWet;\n'+s.fragmentShader.replace('#include <opaque_fragment>',`
      outgoingLight=(.81*outgoingLight+diffuseColor.rgb*(.56-.49*uNight))*edgeLight*(1.-.26*uWet);
      #include <opaque_fragment>`)
 }
 k.material('tangle',crown)
}
export function landscaping(k:Kit,air:Climate){
 branches(k,air)
 const rnd=generator(14271)
 const shade=paint(128,128,c=>{
   const gradient=c.createRadialGradient(64,64,1,64,64,64)
   gradient.addColorStop(0,'rgba(14,22,18,.68)');gradient.addColorStop(.32,'rgba(11,21,14,.32)');gradient.addColorStop(1,'rgba(7,15,10,0)')
   c.fillStyle=gradient;c.fillRect(0,0,128,128)
 })
 k.material('rootshadow',new T.MeshBasicMaterial({transparent:true,depthWrite:false,map:shade}))
 const branch=(a:Point,b:Point,r:number,c:string)=>k.beam(a,b,r,c,'bark')
 const frond=(base:Point,yaw:number,pitch:number,r:number,c:string)=>{
   r*=1.27
   const d=.377*r*Math.sin(pitch)
   k.shape('sprig',base[0]+d*Math.sin(yaw),base[1]+r*.377*Math.cos(pitch),base[2]+d*Math.cos(yaw),
     r*(.87+.34*rnd()),r,r,c,yaw,'canopy',pitch,(rnd()-.5)*1.33)
 }
 // Each woody limb terminates in curved branchlets with independent wind.
 return (x:number,z:number,r:number,y:number)=>{
   const h=Math.max(3.37,r*(1.46+rnd()*.64))*(.94+.17*rnd())
   const a=rnd()*6.283,ox=Math.sin(a)*r*.106,oz=Math.cos(a)*r*.106
   const b:Point=[x,y,z],fork:Point=[x+ox*.58,y+h*.71,z+oz*.58]
   const top:Point=[x+ox,y+h*1.12,z+oz]
   const wood=pick(rnd,bark)
   const range=rnd()<.18?summer:palette
   const hue=pick(rnd,range)
   branch(b,fork,r*.082,wood);branch(fork,top,.061*r,wood)
   k.shape('leaf',x,y+.016,z,r*2.39,r*2.55,1,'#ffffff',a,'rootshadow',-Math.PI/2)
   if(y<.48){
     k.cyl(x,y+.015,z,.55,.024,'#645a50')
     k.cyl(x,y+.029,z,.47,.015,'#51493c')
   }
   for(let j=0;j<4;j++){
     const t=a+j*1.57
     branch([x+.22*r*Math.sin(t),y+.032,z+.22*r*Math.cos(t)],[x+.23*ox,y+h*.09,z+.23*oz],.054*r,wood)
   }
   const limbs=5+Math.floor(rnd()*3)
   for(let j=0;j<limbs;j++){
     const theta=(j+rnd()*.42)*6.283/limbs+a
     const len=r*(.58+.38*rnd()),dx=Math.sin(theta),dz=Math.cos(theta)
     const joint:Point=[x+len*.46*dx+ox,y+h*(.96+.14*rnd()),z+len*.46*dz+oz]
     const end:Point=[x+len*dx+ox,y+h+r*(.12+.86*rnd()),z+len*dz+oz]
     branch(j%2?fork:top,joint,.035*r,wood)
     // A leafy mass fills the fork. At this scale the branch silhouettes
     // break its outline. Crossing two curved planes preserves the crown
     // when the view moves from the pavement to a top-down inspection.
     const cx=(end[0]+joint[0])*.5,cz=(end[2]+joint[2])*.5,cy=end[1]+r*.217
     k.shape('sprig',cx,cy,cz,r*1.56,r*(1.22+.19*Math.cos(theta)),r*.97,hue,theta,'tangle',.29+.23*Math.sin(theta),.24*Math.cos(theta))
     if(j%2===0)k.shape('sprig',cx,cy+r*.028,cz,r*1.67,r*1.56,r*1.09,hue,theta+1.8,'tangle',1.24,.18*Math.sin(theta))
     branch(joint,end,.022*r,wood)
     for(let n=0;n<4;n++){
        const tilt=theta+(n-1.5)*.88+rnd()*.48
        const len=r*(.56+.45*rnd())
        frond(n===0?joint:end,tilt,n===3?.09+rnd()*.55:.31+rnd()*1.26,len,n===2?pick(rnd,range):hue)
     }
     frond(top,theta,.34+rnd()*.91,r*(.83+.31*rnd()),pick(rnd,range))
     frond(joint,theta+.28,.33+rnd()*.67,r*(.86+.5*rnd()),pick(rnd,range))
   }
 }
}

export function promenade(k:Kit,air:Climate){
 const rnd=generator(38624)
 const m=new T.MeshLambertMaterial({map:air.surfaces.get('palm'),side:T.DoubleSide,alphaTest:.19,alphaToCoverage:true})
 m.onBeforeCompile=s=>{
   Object.assign(s.uniforms,air.u)
   s.vertexShader='uniform float uClock,uRain;\n'+s.vertexShader.replace('#include <uv_vertex>',`
     #include <uv_vertex>
     vMapUv=vec2(uv.x,uv.y*.492+.5*mod(float(gl_InstanceID),2.)+.004);
   `).replace('#include <begin_vertex>',`
     #include <begin_vertex>
     float loc=instanceMatrix[3].x*.25+float(gl_InstanceID)*.65;
     transformed.y+=sin(loc+uClock*1.98+uv.x*3.)*pow(uv.x,2.)*(.022+.053*uRain);
   `)
   s.fragmentShader='uniform float uNight;\n'+s.fragmentShader.replace('#include <opaque_fragment>',`
     outgoingLight+=diffuseColor.rgb*(.29-.21*uNight);
     #include <opaque_fragment>`)
 }
 k.material('palmLeaf',m)
 function palm(x:number,z:number,y:number,h:number){
   const lean=rnd()*6.283
   let current:Point=[x,y,z]
   const width=.152+.074*rnd()
   for(let j=1;j<=6;j++){
     const u=j/6
     const pt:Point=[x+.86*Math.sin(1.74*u)*Math.cos(lean),y+h*u,z+.67*u*u*Math.sin(lean)]
     k.beam(current,pt,width*(1.16-.37*u),'#b7b6a2','bark')
     k.cyl(pt[0],pt[1],pt[2],width*(1.0-.21*u),.061,'#91846c')
     current=pt
   }
   const [xx,yy,zz]=current
   k.shape('ball',xx,yy-.085,zz,.32,.62,.33,'#635a3b')
   for(let i=0;i<15;i++){
     const angle=lean+i*2.399963
     const len=2.76+rnd()*1.38
     k.shape('palm',xx,yy+.044*i,zz,len,len,len*.289,pick(rnd,i<6?palette:summer),angle,'palmLeaf',.11*(rnd()-.5),i*.069-.39)
   }
 }
 for(let i=-2;i<=2;i++)for(const j of [-1,1])palm(i*8+j*.48,87+j*6,.762,5.9+rnd()*2.84)
 for(const x of [-140,-122,-101,-83,-64,35,51,70,86,100,116]){
   k.cyl(x,.566,104.47,.95,.36,'#b7ad9b',true)
   k.cyl(x,.76,104.47,.82,.036,'#433a2c',true)
   palm(x,104.47,.765,4.76+rnd()*2.2)
 }
 for(const x of [-23,23])for(const z of [14,19,24,29,38,43,48]){
    for(let j=0;j<5;j++){
      const dx=x+rnd()*.71,dz=z+1.67*(rnd()-.5)
      k.shape('sprig',dx,.92,dz,1.37,.95,.87,pick(rnd,palette),rnd()*6.28,'canopy',rnd()*.62,rnd()-.5)
    }
 }
}
