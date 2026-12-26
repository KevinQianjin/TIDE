import * as T from 'three'
import type {Climate} from './atmosphere'
import {generator} from './kit'

// The source velocity is sampled once per droplet. Reusing it throughout
// that droplet's flight avoids popping when pressure fluctuates. The vertex
// program projects the flight tangent in each camera (including reflections).
export function splinters(air:Climate,kind:'shaft'|'pipe'|'fountain',flux:{value:number},salt:number){
 const count=kind==='shaft'?1120:kind==='fountain'?3700:4400
 const rng=generator(salt)
 const q=new T.PlaneGeometry(1,1)
 const geometry=new T.InstancedBufferGeometry()
 geometry.setIndex(q.index)
 geometry.setAttribute('position',q.attributes.position)
 geometry.setAttribute('uv',q.attributes.uv)
 geometry.setAttribute('choice',new T.InstancedBufferAttribute(Float32Array.from({length:count*4},rng),4))
 geometry.instanceCount=count
 const m=new T.ShaderMaterial({
  uniforms:{...air.u,flux,bias:{value:rng()}},defines:{MODE:{pipe:0,fountain:1,shaft:2}[kind]},
  transparent:true,depthWrite:false,side:T.DoubleSide,
  vertexShader:/*glsl*/`
   uniform float uClock,uNight,flux,bias;
   uniform vec3 uHaze,uSun,uSunDir;
   attribute vec4 choice;
   varying vec2 v;
   varying vec4 water;
   varying vec3 tint;
   void main(){
    float seed=choice.x,size=choice.w;
    float mist=step(.88,choice.z);
    float azimuth=6.2831853*choice.y;
    float energy,vertical,across,radius;
    float start=.0,endY=.0,x=.0;
    vec2 drift=vec2(.0);
    #if MODE==0
     energy=clamp((flux-1.32)/5.4,.035,1.16);
     float angle=.58*choice.z+.24*size;
     float skirt=step(.57,choice.z);
     vertical=(.92+8.55*energy)*(.58+.43*sqrt(seed))*(1.-.61*skirt);
     across=(.18+energy*2.02)*(.11+angle)*(.32+skirt*.91+choice.x);
     radius=.0019+pow(1.-size,2.)*(.004+.016*energy);
     start=.025;endY=-.30;
     drift=vec2(.35,-.12)*energy;
    #elif MODE==1
     energy=.71;
     vertical=7.62+.31*(seed-.35);
     across=3.02+.21*(size-.5);
     azimuth=mod(float(gl_InstanceID),9.)*.6981317+.031*(choice.y-.5);
     start=.81;endY=-.91;
     radius=.002+.011*size;
    #else
     energy=sqrt(clamp(flux*1.98,.0,1.));
     vertical=(1.1+energy*2.38)*(.45+.55*choice.x);
     across=.27+energy*(.46+choice.z)*1.12;
     start=.34+.32*seed;endY=.012;
     radius=.002+.016*size*energy;
    #endif
    float life=(vertical+sqrt(max(.0,vertical*vertical-19.62*endY)))/9.81;
    float cycle=uClock/max(life,.08)+choice.y*.741+choice.z*.42+size+bias;
    float t=fract(cycle),age=t*life;
    float perturb=sin(floor(cycle)*2.37+choice.y*18.+bias);
    vec2 outDir=vec2(cos(azimuth),sin(azimuth));
    float xz=across*age;
    vec2 wind=drift*age+.12*vec2(.61,.28)*age*age;
    vec3 pos=vec3((start+xz)*outDir.x,vertical*age-4.905*age*age,(start+xz)*outDir.y);
    pos.xz+=wind+vec2(.065*perturb*age,-.038*seed*age);
    pos.y+=.086*perturb*t*(1.-t);
    vec3 speed=vec3(outDir.x*across+drift.x,vertical-9.81*age,outDir.y*across+drift.y);
    vec4 world=modelMatrix*vec4(pos,1.);
    vec4 eye=viewMatrix*world;
    float distanceToEye=max(.01,-eye.z);
    vec3 vel=(modelViewMatrix*vec4(speed,0.)).xyz;
    vec2 tangent=vel.xy-vel.z*eye.xy/eye.z;
    float velocity=max(.0002,length(tangent));
    tangent/=velocity;
    vec2 acrossView=vec2(-tangent.y,tangent.x);
    float pixel=distanceToEye/(670.*projectionMatrix[1][1]);
    float area=clamp(radius/pixel,.0,1.);
    float reach=max(radius,pixel*.91);
    v=uv*2.-1.;
    float spread=(.077+size*.14)*sqrt(t)*(.59+energy);
    vec2 delta=acrossView*reach*v.x+tangent*(reach+velocity*.007)*v.y;
    eye.xy+=mix(delta,v*spread,mist);
    gl_Position=projectionMatrix*eye;
    vec3 view=normalize(cameraPosition-world.xyz);
    float backscatter=pow(max(dot(-view,uSunDir),.0),5.);
    float albedo=clamp(.63+.76*size,.0,1.32);
    tint=(mix(uHaze,vec3(.68,.75,.79),.56)*albedo+.28*uSun*(1.+backscatter))*(1.-.45*uNight);
    float alpha=mix(.72*area,.124,mist)*smoothstep(.0,.058,t)*(1.-smoothstep(.89,1.,t));
    alpha*=.32+.68*energy;
    #if MODE==1
     alpha*=.58;
    #endif
    water=vec4(alpha,mist,t,choice.y);
   }`,
  fragmentShader:/*glsl*/`
   varying vec2 v;varying vec4 water;varying vec3 tint;
   uniform sampler2D hydro;
   void main(){
      float r=dot(v,v);
      if(r>=1.)discard;
      vec3 c=tint;
      float alpha=water.x;
      if(water.y>.5){
         vec2 st=v*.48+vec2(water.w,water.z);
         float density=texture2D(hydro,st).r+texture2D(hydro,st*1.98).g*.4;
         alpha*=smoothstep(.46,.89,density)*(1.-smoothstep(.02,.98,r));
      }else{
         float reflection=exp(-8.*pow(abs(v.x-.25),1.6));
         c*=.48+.96*reflection;
         alpha*=(1.-smoothstep(.03,.96,r))*(.42+.55*reflection);
      }
      gl_FragColor=vec4(c,alpha);
      #include <colorspace_fragment>
   }`
 })
 m.forceSinglePass=true
 const out=new T.Mesh(geometry,m)
 out.name='Ballistic water · '+kind;out.frustumCulled=false
 out.renderOrder=28
 return out
}
export function fountain(air:Climate){
 const root=new T.Group()
 root.position.set(-1,1.98,32)
 const spray=splinters(air,'fountain',{value:1},336)
 root.add(spray)
 const arcs=new T.InstancedMesh(new T.CylinderGeometry(1,1,1,7,29,true).translate(0,.5,0),
    new T.ShaderMaterial({
     uniforms:air.u,depthWrite:false,transparent:true,side:T.DoubleSide,
     vertexShader:`
       uniform float uClock;
       varying vec3 p;
       varying float u;
       void main(){
         u=position.y;
         float age=u*1.664;
         float wav=sin(u*98.-uClock*44.+float(gl_InstanceID)*.57);
         float radius=(.024+.014*u)*(1.+wav*.22);
         vec3 local=vec3(.81+age*3.02,7.62*age-4.905*age*age,0.);
         local.xy+=normalize(vec2(9.81*age-7.62,3.02))*position.x*radius;
         local.z+=position.z*radius;
         p=(modelMatrix*instanceMatrix*vec4(local,1.)).xyz;
         gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);
       }`,
     fragmentShader:`
       uniform vec3 uSkyBase,uSun;
       uniform float uNight;
       varying vec3 p;varying float u;
       void main(){
          vec3 normal=normalize(cross(dFdx(p),dFdy(p)));
          vec3 view=normalize(cameraPosition-p);
          float light=1.-abs(dot(view,normal));
          vec3 water=mix(vec3(.075,.157,.182),uSkyBase*.72+.23*uSun,light);
          gl_FragColor=vec4(water+vec3(.06,.13,.17)*uNight,.67-.32*u);
          #include <colorspace_fragment>
       }`}),9)
 arcs.material.forceSinglePass=true
 for(let i=0;i<9;i++)arcs.setMatrixAt(i,new T.Matrix4().makeRotationY(-i*Math.PI*2/9))
 arcs.renderOrder=23;arcs.frustumCulled=false
 root.add(arcs)
 return root
}
