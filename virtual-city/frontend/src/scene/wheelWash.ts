import * as T from 'three'
import type {Climate} from './atmosphere'

// The contact patch splits the water laterally. A small breaking bow, a
// hollow sheet and a low trailing roller share one displaced surface. The
// outer edge dissolves into airborne droplets, rather than ending in a line.
export function wheelWash(air:Climate,capacity:number){
 const geo=new T.PlaneGeometry(1,1,20,9)
 const force=new T.InstancedBufferAttribute(new Float32Array(capacity*4),4).setUsage(T.DynamicDrawUsage)
 geo.setAttribute('hydraulics',force)
 const material=new T.ShaderMaterial({
  uniforms:air.u,transparent:true,side:T.DoubleSide,depthWrite:false,
  vertexShader:/*glsl*/`
   attribute vec4 hydraulics;
   varying vec3 p;
   varying vec2 st;
   varying vec4 state;
   uniform sampler2D hydro;
   uniform float uClock;
   void main(){
     float h=hydraulics.x;
     float outflow=hydraulics.y;
     float wake=hydraulics.z;
     float clock=uClock*clamp(.31+h*1.13,.34,.94);
     float key=hydraulics.w;
     float rear=uv.x,crossing=uv.y;
     float angle=crossing*2.64;
     float f=smoothstep(0.,.24,rear);
     float l=rear*(.83+.17*crossing);
     float arch=sin(pow(l,.61)*3.14159265);
     float crest=max(.0,arch)*(1.-.53*rear);
     vec4 wave=texture2D(hydro,vec2(rear*.85-clock*1.46+key,crossing*.25+clock*.81));
     vec4 surge=texture2D(hydro,vec2(rear*1.76-clock*2.31,crossing*.72+key));
     float swell=.16+wave.r*.96+.57*surge.g;
     float height=h*crest*(.87*sin(angle)+.15*crossing)*swell;
     float plume=.078+rear*.49+crest*(.45+.18*wave.r);
     float width=plume*(.55*crossing+.24*(1.-cos(angle)))*(.54+.73*wave.g);
     vec3 q=vec3(.162-wake*rear*(.67+.22*crossing+.09*surge.r),.002+height,
                 outflow*(width+.034*surge.g)+sign(outflow)*.033);
     p=(modelMatrix*instanceMatrix*vec4(q,1.)).xyz;
     st=uv;
     state=vec4(clock,key,smoothstep(.012,.218,h),h);
     gl_Position=projectionMatrix*viewMatrix*vec4(p,1.);
   }`,
  fragmentShader:/*glsl*/`
   varying vec3 p;
   varying vec2 st;
   varying vec4 state;
   uniform float uNight,uRain;
   uniform sampler2D hydro;
   uniform vec3 uHaze,uSun,uSunDir,uSkyBase;
   void main(){
     vec2 q=vec2(st.x*1.24-state.x*1.41+state.y,st.y*.54+.16*state.x);
     vec4 water=texture2D(hydro,q);
     vec4 spray=texture2D(hydro,q*3.6+water.rg*.29);
     vec4 cells=texture2D(hydro,q*vec2(1.67,.61)+.093*spray.rg);
     float width=st.y,depth=st.x;
     float opacity=1.05-1.05*pow(width,2.)-.54*depth+.93*(water.r-.44)+.84*(spray.g-.5);
     opacity=smoothstep(.02,.71,opacity);
     opacity*=smoothstep(.0,.092,depth)*(1.-smoothstep(.39,1.,depth));
     opacity*=smoothstep(.0,.19,width)*(1.-smoothstep(.70,1.,width));
     if(opacity<.002)discard;
     vec3 n=normalize(cross(dFdx(p),dFdy(p)));
     vec3 view=normalize(cameraPosition-p);
     n=normalize(n+vec3(spray.g-.48,.43*(water.g-.51),spray.r-.5));
     vec3 r=reflect(-view,n);
     float fresnel=pow(1.-clamp(abs(dot(n,view)),0.,1.),3.);
     float glint=pow(clamp(dot(uSunDir,r),.0,1.),50.);
     vec3 foamTint=mix(uHaze,vec3(.73,.8,.83),.65)*(1.-.57*uNight)+.13*uSun;
     vec3 under=vec3(.055,.095,.102)*(1.-uNight*.76);
     vec3 c=mix(under,mix(uSkyBase,uHaze,.26),(.32+.68*fresnel)*smoothstep(-.5,.58,r.y));
     float bubbles=clamp(.51*water.b+.63*cells.b+.25*spray.r,0.,1.);
     float foam=smoothstep( .41,.83,bubbles)*(.35+.57*width)+.24*smoothstep(.54,.91,water.g);
     c=mix(c,foamTint,clamp(.1+foam,.0,.97));
     c+=uSun*glint*1.5;
     float a=opacity*(.27+.73*state.z)*(.61+.49*foam);
     gl_FragColor=vec4(c,min(.82,a));
     #include <colorspace_fragment>
   }`
 })
 material.forceSinglePass=true
 const wash=new T.InstancedMesh(geo,material,capacity)
 wash.instanceMatrix.setUsage(T.DynamicDrawUsage)
 wash.frustumCulled=false;wash.renderOrder=42;wash.name='Tyre contact · breaking bow'
 const tracks=new T.InstancedMesh(new T.PlaneGeometry(1,1),new T.ShaderMaterial({
   uniforms:air.u,transparent:true,depthWrite:false,side:T.DoubleSide,
   vertexShader:/*glsl*/`
     attribute vec4 hydraulics;
     uniform float uClock;
     varying vec2 st;
     varying vec3 world;
     varying vec3 state;
     void main(){
       float x=uv.x,y=uv.y*2.-1.;
       float h=hydraulics.x;
       float len=hydraulics.z;
       vec3 q=vec3(.08-x*len*1.83,.003,y*(.21+abs(hydraulics.y)*x*1.68));
       world=(modelMatrix*instanceMatrix*vec4(q,1.)).xyz;
       state=vec3(hydraulics.w,uClock,smoothstep(.012,.30,h));
       gl_Position=projectionMatrix*viewMatrix*vec4(world,1.);
       st=vec2(x,y);
     }`,
   fragmentShader:/*glsl*/`
     uniform sampler2D hydro;
     uniform vec3 uHaze;
     varying vec2 st;
     varying vec3 world,state;
     void main(){
       vec4 a=texture2D(hydro,world.xz*vec2(.41,.47)+.077*state.y);
       vec4 b=texture2D(hydro,world.zx*1.19+vec2(state.x,.16*state.y));
       float lane=abs(st.y+.24*(a.g-.5)+.127*(b.r-.5));
       float track=exp(-3.8*lane*lane);
       float ridge=exp(-64.*pow(abs(lane-.62),2.));
       float edge=smoothstep(0.,.15,st.x)*(1.-smoothstep(.13,.98,st.x));
       float foam=clamp((ridge+.51*track)*(.32+.56*a.g)*(.31+.83*b.b),0.,1.);
       vec3 c=mix(vec3(.018,.043,.062),uHaze*.73+.08,smoothstep(.17,.56,foam));
       gl_FragColor=vec4(c,(.07+.57*state.z)*edge*(.46*track+.68*foam));
       #include <colorspace_fragment>
     }`
 }),capacity)
 tracks.material.forceSinglePass=true
 tracks.geometry.setAttribute('hydraulics',force)
 tracks.instanceMatrix=wash.instanceMatrix
 tracks.renderOrder=39;tracks.frustumCulled=false;tracks.name='Disturbed wheel tracks'
 return {wash,tracks,force}
}
