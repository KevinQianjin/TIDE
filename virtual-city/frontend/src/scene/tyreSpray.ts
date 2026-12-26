import * as T from 'three'
import type {Climate} from './atmosphere'
import {generator} from './kit'
import type {FloodField} from '../flood'

type Car={matrix:T.Matrix4;bus:boolean;wheels:{x:number;z:number}[]}
const clamp=T.MathUtils.clamp

import {wheelWash} from './wheelWash'
import {aerosol} from './aerosol'

export function tyreSpray(air:Climate){
 const root=new T.Group()
 root.name='Wet tyres and stop lamps'
 const capacity=384
 const u=air.u
 const seed=generator(60871)
 const {wash:fans,tracks,force:params}=wheelWash(air,capacity)
 const fog=aerosol(air,32768)
 root.add(fans,fog.object,tracks)
 // An emissive rear light sits on each lamp lens. A dim reflected pool falls
 // directly behind that car and brightens in wet conditions.
 const brakeGeo=new T.PlaneGeometry(1.04,.54).rotateY(-Math.PI/2)
 const lampMaterial=new T.ShaderMaterial({uniforms:u,transparent:true,blending:T.AdditiveBlending,depthWrite:false,
   vertexShader:`varying vec2 st;void main(){st=uv;gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);}`,
   fragmentShader:`
     varying vec2 st;uniform float uNight;
     void main(){
       vec2 v=abs(st-.5);
       float core=(1.-smoothstep(.149,.185,v.x))*(1.-smoothstep(.06,.104,v.y));
       float a=core+.6*exp(-dot(v,v)*21.);
       gl_FragColor=vec4(1.,.018+.076*core,.007,a*(.84+.16*uNight));
       #include <colorspace_fragment>
     }`})
 const brakes=new T.InstancedMesh(brakeGeo,lampMaterial,192)
 brakes.frustumCulled=false;brakes.renderOrder=43
 const glow=new T.InstancedMesh(new T.PlaneGeometry(2.17,1.24).rotateX(-Math.PI/2),
   new T.ShaderMaterial({uniforms:u,transparent:true,blending:T.AdditiveBlending,depthWrite:false,
    vertexShader:lampMaterial.vertexShader,
    fragmentShader:`
      varying vec2 st;uniform float uWet,uNight;
      void main(){
        vec2 q=st-vec2(.69,.5);
        float a=exp(-q.x*q.x*6.-q.y*q.y*17.)*smoothstep(0.,.2,st.x)*(1.-smoothstep(.78,1.,st.x));
        gl_FragColor=vec4(.86,.013,.008,a*(.025+.125*uNight+.11*uWet));
        #include <colorspace_fragment>
      }`}),192)
 glow.frustumCulled=false;glow.renderOrder=41;root.add(brakes,glow)
 const matrix=new T.Matrix4()
 const x0=new Float64Array(96),z0=new Float64Array(96),speed0=new Float64Array(96)
 const accounts=new Float64Array(capacity)
 const stats={contacts:0,braking:0,drops:0,largest:0,wetDepth:0,moving:0,street:0}
 let n=0,b=0,last=-1,lastEpisode=''
 function update(time:number,actors:Car[],field?:FloodField,episode=''){
   const dt=time-last,reset=dt<0||dt>.35||last<0||lastEpisode!==episode
   if(reset){fog.reset();accounts.fill(0);speed0.fill(0)}
   if(!reset&&dt===0)return
   const rain=Math.max(0,u.uRain.value),wet=u.uWet.value
   n=b=0
   stats.braking=stats.drops=stats.largest=stats.wetDepth=stats.moving=stats.street=0
   last=time;lastEpisode=episode
   let index=0
   for(let i=0;i<actors.length;i++){
     const a=actors[i],m=a.matrix.elements
     if(m[13]<-100){x0[i]=z0[i]=1e4;index+=a.wheels.length;continue}
     stats.street++
     const dist=Math.hypot(m[12]-x0[i],m[14]-z0[i])
     const speed=reset||dist>31*dt+.22?0:dist/dt
     const slowing=speed<.35||speed<speed0[i]-1.45*dt
     x0[i]=m[12];z0[i]=m[14];speed0[i]=speed
     if(speed>.45)stats.moving++
     if(slowing){
       stats.braking++
       const half=a.bus?5.49:2.23
       for(const side of [-1,1]){
         const z=side*(a.bus?1.24:.918)*.688
         const x=m[12]-m[0]*(half+.083)+m[8]*z,zz=m[14]-m[2]*(half+.083)+m[10]*z
         brakes.setMatrixAt(b,matrix.copy(a.matrix).setPosition(x,.936,zz))
         const y=.209+(field?.sample(x,zz)??0)
         glow.setMatrixAt(b++,matrix.setPosition(x-m[0]*.72,y,zz-m[2]*.72))
       }
     }
     if(speed<=.45||(!field&&!(rain>0||wet>.02))){index+=a.wheels.length;continue}
     for(const w of a.wheels){
       const key=index++,side=w.z<0?-1:1
       const x=m[12]+m[0]*w.x+m[8]*w.z,z=m[14]+m[2]*w.x+m[10]*w.z
       // Pond depth drives the large fan. Sub-grid rain film only produces
       // fine spray. A dry tyre at a stationary vehicle emits nothing.
       const pond=field?.sample(x,z)??0
       // In free exploration there is no forecast raster. Rain collects
       // in fixed shallow depressions. Keep this cosmetic film outside
       // the storm and supply calculations.
       const basin=field?0:T.MathUtils.smoothstep(.62*Math.sin(x*.273+z*.62)+.38*Math.cos(x*.89-z*.323),-.38,.71)
       const film=rain*.00245*(.78+.22*Math.sin(x*.65+z*.91))+(field?0:wet*.00046+rain*rain*(.0011+.029*basin*basin))
       const depth=Math.max(pond,film)
       if(depth<.00026)continue
       const weight=a.bus?1.14:1
       const speedRatio=Math.min(1.25,speed/12)
       const load=clamp(Math.sqrt(depth/.062)*speedRatio*weight,0,1.24)
       if(load<.022)continue
       const height=.007+.774*load**1.31
       const width=side*(.062+1.12*load)
       const wake=.14+Math.min(3.28,speed*(.052+load*.12))
       const y=.154+pond
       params.setXYZW(n,height,width,wake,key*.6811)
       fans.setMatrixAt(n++,matrix.copy(a.matrix).setPosition(x,y,z))
       stats.largest=Math.max(stats.largest,height)
       stats.wetDepth=Math.max(stats.wetDepth,depth)
       // Discharge is accumulated over distance. Stratifying birth time keeps
       // a moving wheel's track continuous when drawing at 24 or 30 Hz.
       const interval=Math.min(dt,.10)
       const ratio=clamp(speed/9.5,.08,1.4)
       accounts[key]+=interval*ratio*(44+419*Math.sqrt(load))
       const count=Math.floor(accounts[key]);accounts[key]-=count
       for(let k=0;k<count;k++){
          const offset=(k+seed())/count*interval
          const start=(seed()-.56)*.18-speed*offset
          const spread=side*(.041+seed()*.09)
          const px=x+spread*m[8]+start*m[0],pz=z+spread*m[10]+start*m[2]
          const mist=seed()<.091
          const front=seed()<.19&&!mist
          const fwd=front?speed*(.76+.45*seed()):speed*(mist?.07+.37*seed():.027+.56*seed())
          const up=(mist?.43+seed()*.68:.37+.95*seed())*Math.sqrt(19.62*height)
          const velocity=side*(.36+(front?1.6:1.35)*(.5+2.26*seed())*Math.sqrt(load))
          const radius=mist?(.064+.216*load)*(.55+seed()):.0022+Math.pow(seed(),1.54)*(.005+.006*load)
          const life=mist?.24+seed()*.43:Math.max(.06,.193*up)
          const density=(mist?.5+.61*load:.45+.67*seed())*Math.min(1,load*4.5)
          const tail=w.x<0?(slowing?.76:.24):0
          fog.release(px,y+.015,pz,time-offset,m[0]*fwd+m[8]*velocity,up,m[2]*fwd+m[10]*velocity,radius,life,density,seed(),tail)
          stats.drops++
       }
     }
   }
   stats.contacts=n
   tracks.count=fans.count=n;tracks.visible=fans.visible=n>0
   brakes.count=glow.count=b;brakes.visible=glow.visible=b>0
   if(n){params.needsUpdate=true;fans.instanceMatrix.needsUpdate=true}
   if(b){brakes.instanceMatrix.needsUpdate=true;glow.instanceMatrix.needsUpdate=true}
   fog.commit(time)
 }
 return {root,stats,update}
}
