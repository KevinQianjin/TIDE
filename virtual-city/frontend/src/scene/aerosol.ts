import * as T from 'three'
import type {Climate} from './atmosphere'

// World-space microdroplets. Project an exposure-length segment along the
// instantaneous trajectory, including the turn of the arc under gravity.
// A second population of low-inertia droplets spreads into a soft cloud.
const vertex=/*glsl*/`
attribute vec4 originTime;
attribute vec4 velocitySpan;
attribute vec4 packet;
varying vec2 v;
varying vec4 state;
varying vec3 tint;
uniform float uClock,uNight;
uniform vec3 uSunDir,uSun,uHaze;
void main(){
  gl_Position=vec4(2.,2.,2.,1.);
  float age=uClock-originTime.w;
  float life=packet.x;
  if(age<0.||age>=life)return;
  float phase=age/life;
  float mist=step(.045,velocitySpan.w);
  vec3 velocity=velocitySpan.xyz;
  float drag=mix(.55,4.68,mist);
  float air=exp(-drag*age);
  float travel=(1.-air)/drag;
  vec3 world=originTime.xyz+velocity*travel;
  world.y-=mix(4.905,.21,mist)*age*age;
  velocity*=air;
  velocity.y-=mix(9.81,.42,mist)*age;
  float ground=world.y-originTime.y;
  if(ground<-.001)return;
  vec4 eye=viewMatrix*vec4(world,1.);
  float distanceToEye=-eye.z;
  if(distanceToEye<.06||distanceToEye>87.)return;
  vec3 heading=(viewMatrix*vec4(velocity,0.)).xyz;
  vec2 track=heading.xy-heading.z*eye.xy/eye.z;
  float magnitude=max(.0001,length(track));
  vec2 along=track/magnitude;
  // Maintain counterclockwise winding for the stretched droplet quad.
  vec2 across=vec2(along.y,-along.x);
  float width=velocitySpan.w;
  float spread=mix(1.,.31+1.22*sqrt(phase),mist);
  float radius=width*spread;
  float blur=mix(.005,.019,mist)*magnitude;
  float pixel=distanceToEye/(610.*projectionMatrix[1][1]);
  float opacity=min(1.,radius/max(.0001,pixel));
  radius=max(radius,pixel*.94);
  float lengthwise=mix(radius*.94+blur*.56,radius*1.36+.04,mist);
  v=uv*2.-1.;
  vec2 offset=along*lengthwise*v.y+across*radius*v.x;
  if(mist>.5)offset=vec2(radius*1.38*v.x,radius*v.y);
  eye.xy+=offset;
  gl_Position=projectionMatrix*eye;
  float soft=clamp(ground/max(.005,radius*.97),.0,1.);
  opacity*=smoothstep(.0,.063,phase)*(1.-smoothstep(.48,1.,phase));
  opacity*=1.-smoothstep(36.,86.,distanceToEye);
  opacity*=mix(.81,.115,mist)*packet.y;
  state=vec4(opacity,packet.z,phase,mist);
  if(mist>.5)state.x*=soft;
  vec3 view=normalize(cameraPosition-world);
  float scattering=pow(clamp(dot(-view,uSunDir),0.,1.),6.);
  vec3 ambient=mix(uHaze,vec3(.63,.70,.78),.34)*(1.-.52*uNight);
  tint=ambient*(.69+.39*packet.z)+uSun*(.12+.68*scattering);
  tint+=vec3(1.,.058,.009)*packet.w*(.25+.27*uNight)*(1.-phase);
}`
const fragment=/*glsl*/`
varying vec2 v;
varying vec4 state;
varying vec3 tint;
uniform sampler2D hydro;
void main(){
  float d=dot(v,v);
  if(d>1.)discard;
  float opacity=state.x;
  vec3 c=tint;
  if(state.w>.5){
    vec2 uvw=v*.36+vec2(state.y,state.y*6.692+state.z*.12);
    vec4 a=texture2D(hydro,uvw);
    vec4 b=texture2D(hydro,uvw.yx*2.2+.25*a.rg+state.z*.13);
    float density=clamp((a.r*.68+b.g*.52-.26)*1.69,0.,1.);
    opacity*=density*(1.-smoothstep(.06,.83,d))*smoothstep(-.76,.07,v.y);
    c*=.86+.35*b.r;
  }else{
    // A bright rim, a narrow glint and a dark, transparent centre.
    float core=exp(-4.8*pow(abs(v.x+.22),1.67));
    opacity*=pow(max(0.,1.-d),1.32)*(.45+.75*core);
    c=c*(.35+.73*core)+vec3(.64,.76,.81)*core*smoothstep(.73,.99,state.y);
  }
  gl_FragColor=vec4(c,clamp(opacity,0.,.84));
  #include <colorspace_fragment>
}`

export function aerosol(air:Climate,capacity:number){
 const geo=new T.InstancedBufferGeometry()
 const quad=new T.PlaneGeometry(2,2)
 geo.setIndex(quad.index);geo.setAttribute('position',quad.attributes.position);geo.setAttribute('uv',quad.attributes.uv)
 const attr=(key:string)=>{
   const a=new T.InstancedBufferAttribute(new Float32Array(4*capacity),4).setUsage(T.DynamicDrawUsage)
   geo.setAttribute(key,a);return a
 }
 const start=attr('originTime'),speed=attr('velocitySpan'),info=attr('packet')
 const material=new T.ShaderMaterial({uniforms:air.u,transparent:true,depthWrite:false,vertexShader:vertex,fragmentShader:fragment})
 const object=new T.Mesh(geo,material)
 object.name='Airborne water · mist and specular streaks'
 object.visible=false;object.frustumCulled=false;object.renderOrder=45
 let next=0,used=0,changed=0,until=0
 function release(x:number,y:number,z:number,t:number,vx:number,vy:number,vz:number,r:number,life:number,density:number,seed:number,tail:number){
   start.setXYZW(next,x,y,z,t)
   speed.setXYZW(next,vx,vy,vz,r)
   info.setXYZW(next,life,density,seed,tail)
   next=(next+1)%capacity
   until=Math.max(until,t+life)
   changed++;used=Math.min(capacity,used+1)
 }
 function commit(t:number){
   if(changed){
      const first=next-changed
      for(const a of [start,speed,info]){
        if(a.updateRanges.length>12)a.clearUpdateRanges()
        if(first<0){
          a.addUpdateRange(Math.max(0,capacity+first)*4,Math.min(-first,capacity)*4)
          if(next>0)a.addUpdateRange(0,next*4)
        }else a.addUpdateRange(first*4,changed*4)
        a.needsUpdate=true
      }
      changed=0
   }
   if(t>=until){used=next=0}
   geo.instanceCount=used
   object.visible=!!used
 }
 function reset(){next=changed=until=used=0;commit(0)}
 return {object,release,commit,reset}
}
