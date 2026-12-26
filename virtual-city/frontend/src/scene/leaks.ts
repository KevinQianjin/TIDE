import {splinters} from './waterJets'
import * as T from 'three'
import type {Climate} from './atmosphere'
import type {Display,Network} from '../model'
import type {FloodField,FloodLayer} from '../flood'
import {streetWater} from './streetWater'

/** A local illustrative footprint for supply, separate from the conserved
 * stormwater forecast. Six minutes of estimated outflow over a crowned street.
 * Traffic can also close a live high-pressure jet independent of pond depth. */
export function sprayField(net:Network,leaks:number[]){
 const nx=156,nz=112,dx=2,dz=2
 const depth=new Float32Array(nx*nz)
 const blocked:boolean[]=Array(12).fill(false)
 leaks.slice(0,12).forEach((flow,k)=>{
   if(flow<.01)return
   const node=net.nodes[k],r=2+flow*.75
   blocked[k]=flow>=4.9
   const cells:number[]=[],weights:number[]=[]
   let total=0
   for(let i=0;i<nx*nz;i++){
     const x=((i%nx)+.5-nx/2)*dx-node.x,z=(Math.floor(i/nx)+.5-nz/2)*dz-node.z
     if(Math.min(Math.abs(x),Math.abs(z))>7||Math.hypot(x,z)>r*2.4)continue
     const distance=(x*x+z*z*.95)/(r*r)
     const q=Math.exp(-distance*1.67)*(1+.16*Math.sin(x*.83+z*1.66))
     total+=q
     cells.push(i);weights.push(q)
   }
   for(let j=0;j<cells.length;j++)depth[cells[j]]+=flow*.36*weights[j]/(total*dx*dz)
 })
 const field:FloodField={nx,nz,dx,dz,depth,closed:.15,affected:.05,wet:.003,blocked,sample(x,z){
   const c=Math.floor(x/dx+nx/2),r=Math.floor(z/dz+nz/2)
   return r<0||c<0||c>=nx||r>=nz?0:depth[r*nx+c]
 }}
 return field
}

// The quay connections are under a building and a planting bed. Water
// surfaces at their seaward access covers, six metres from the buried joints.
export const accessZ=(z:number)=>z>85?z+6:z

export function leakScene(air:Climate){
 const root=new T.Group(),water=streetWater(air)
 root.name='Supply • local emitter reconstruction'
 root.add(water.root)
 const cylinder=new T.CylinderGeometry(1,1,1,24,1)
 const make=(color:number,metalness=.18)=>new T.MeshStandardMaterial({color,metalness,roughness:.4})
 const blue=make(0x167eac),steel=make(0x909ba6,.54),dark=make(0x172535),seam=make(0x363d45)
 const cover=make(0x308078),amber=make(0xe1a342)
 const patch=new T.CircleGeometry(1,37).rotateX(-Math.PI/2)
 const bolts=new T.BoxGeometry(.055,.058,.073)
 const core=new T.CylinderGeometry(1,1,1,26,86, true).translate(0,.5,0)
 function fitting(k:number){
   const group=new T.Group()
   const flow={value:0}
   const uniforms={...air.u,flow,seed:{value:k*.82}}
   root.add(group)
   const disc=new T.Mesh(patch,dark)
   disc.scale.set(1.12,1,.71);disc.position.y=.061;group.add(disc)
   function pipe(x:number,r:number,length:number,material:T.Material){
     const m=new T.Mesh(cylinder,material)
     m.scale.set(r,length,r);m.rotation.z=Math.PI/2;m.position.set(x,.131,0);group.add(m)
     return m
   }
   pipe(0,.163,1.75,blue)
   for(const sign of [-1,1]){
     pipe(.24*sign,.212,.07,steel);pipe(.316*sign,.175,.064,amber)
     pipe(.77*sign,.193,.12,seam)
     for(let j=0;j<8;j++){
       const m=new T.Mesh(bolts,dark),a=j*Math.PI/4
       m.position.set(.251*sign,.131+.195*Math.sin(a),.195*Math.cos(a));m.rotation.x=-a;group.add(m)
     }
   }
   const joint=pipe(0,.182,.34,steel)
   pipe(-.018,.187,.031,dark)
   const drops=splinters(air,'pipe',flow,63828+k*67)
   drops.position.y=.32;drops.frustumCulled=false;drops.renderOrder=28;group.add(drops)
   // The continuous core breaks into droplets along a ballistic arc. Its
   // height varies with flow. The road film is an independent volume budget.
   const jet=new T.Mesh(core,new T.ShaderMaterial({
    uniforms,transparent:true,depthWrite:false,side:T.DoubleSide,
    vertexShader:`
    uniform float uClock,flow,seed;
    varying vec3 p;
    varying float a;
    void main(){
      float s=clamp((flow-1.32)/5.4,.025,1.16);
      float u=position.y,t=uClock;
      float h=(.042+4.46*s*s)*(.94+.034*sin(4.4*t+seed)+.026*sin(11.7*t));
      float phi=atan(position.z,position.x);
      float wav=.2*sin(33.*u-17.*t+phi)+.15*sin(19.*u-12.*t+phi*4.);
      float r=(.022+.034*s+u*.128)*(1.+wav)+.116*pow(u,1.23)*abs(sin(7.*phi-u*41.+t*8.5));
      p=vec3(r*position.x+.46*s*u*u+.052*u*sin(7.*t+u*12.),h*(2.*u-u*u),r*position.z-.21*s*u);
      a=1.-smoothstep(.39,.96,u);
      gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
    }`,
    fragmentShader:`
    varying vec3 p;
    varying float a;
    uniform float uNight,uClock;
    uniform vec3 uSkyBase,uSun;
    uniform sampler2D hydro;
    void main(){
      vec3 n=normalize(cross(dFdx(p),dFdy(p)));
      vec4 flowA=texture2D(hydro,p.xz*2.8+vec2(p.y*.26-uClock*1.37,.0));
      vec4 flowB=texture2D(hydro,p.xy*vec2(1.96,.88)+vec2(p.z*1.64,-uClock*2.64));
      float turbulence=smoothstep(.35,.93,flowA.g*.48+flowB.b*.26+flowB.r*.51);
      float fres=clamp(abs(n.x*.58+n.z*.82)+.36*flowA.b,0.,1.);
      vec3 stream=mix(vec3(.021,.052,.075),uSkyBase*.74+uSun*.108,fres);
      vec3 white=mix(uSkyBase,vec3(.93,.95,.94),.63)*(.96-.52*uNight);
      vec3 c=mix(stream,white,turbulence);
      gl_FragColor=vec4(c,clamp((.42+.63*turbulence)*a,0.,.91));
      #include <colorspace_fragment>
    }`
   }))
   jet.position.y=.315;jet.frustumCulled=false;jet.renderOrder=26;group.add(jet)
   const ripples=new T.Mesh(patch,new T.ShaderMaterial({
    uniforms,transparent:true,depthWrite:false,
    vertexShader:`varying vec2 uvw;void main(){uvw=position.xz;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
    fragmentShader:`
      varying vec2 uvw;uniform float uClock,flow,uNight;uniform sampler2D hydro;
      void main(){
        float r=length(uvw),a=atan(uvw.y,uvw.x);
        vec4 mixA=texture2D(hydro,uvw*1.13+vec2(.04,.07)*uClock);
        vec4 mixB=texture2D(hydro,uvw*2.9+mixA.rg*.12-uClock*.086);
        float d=r+.045*sin(5.*a+3.*uClock)+.056*(mixA.g-.5);
        float wave=sin(d*57.-uClock*12.+mixB.r*3.84);
        float foam=smoothstep(.61,.94,mixA.g*.51+mixB.r*.5+.24*mixB.b+.16*wave);
        float edge=(1.-smoothstep(.077,.99,d))*smoothstep(.035,.25,d);
        vec3 c=mix(vec3(.03,.064,.079),vec3(.68,.78,.83),foam*.87+.11*wave);
        gl_FragColor=vec4(c*(1.-.49*uNight),edge*(.15+.31*foam)*smoothstep(1.,5.,flow));
        #include <colorspace_fragment>
      }`
   }))
   ripples.renderOrder=18;group.add(ripples)
   return {group,set(q:number,x:number,z:number){
     group.position.set(x,z>85?.465:.204,accessZ(z))
     group.rotation.y=1.08
     flow.value=q
     joint.material=q>=.01?steel:cover
     drops.visible=jet.visible=ripples.visible=q>=.01
     const width=.9+.47*q
     ripples.scale.set(width,1,width*.84)
     ripples.position.y=.052
   }}
 }
 const list:ReturnType<typeof fitting>[]=[]
 let analysis:FloodLayer|undefined,last=''
 root.visible=false
 return {root,get analysis(){return analysis},
    set(net:Network,d:Display){
      const model=!d.storm?d.dispatch:undefined
      root.visible=!!model
      if(!model){analysis=undefined;last='';return}
      const key=d.state.episode+' '+model.leaks.join(',')
      if(key===last)return
      last=key
      for(const p of list)p.group.visible=false
      for(const [i,k] of model.sites.entries()){
        const p=list[i]??(list[i]=fitting(i))
        p.group.visible=true
        const {x,z}=net.nodes[k]
        p.set(model.leaks[k],x,z)
      }
      const live=model.leaks.some(v=>v>.01)
      // Clearing the last leak dries the road. Keep the same drivers in
      // place so queues drain under the signals, including during recheck.
      const field=sprayField(net,model.leaks)
      water.set(live?field:undefined)
      analysis={field,risk:[],active:-1,episode:d.state.episode}
    },
    dispose(){water.dispose();for(const o of [cylinder,patch,bolts,core,blue,steel,dark,seam,cover,amber])o.dispose()}
 }
}
