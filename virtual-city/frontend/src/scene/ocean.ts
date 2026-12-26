import * as T from 'three'
import type {Climate} from './atmosphere'

const surface=/* glsl */`
varying vec3 vP;
varying vec4 vReflection;
uniform sampler2D skyNoise,echo,hydro;
uniform vec3 uSkyBase,uSkyTop,uSun,uWater,uSunDir,uHaze;
uniform float uClock,uNight,uFog,uRain;
uniform float mirror,fleet;
uniform vec4 trail[3];
vec2 waves(vec2 p){
  vec2 drift=vec2(.6,.3)*uClock;
  mat2 spin=mat2(.764,.645,-.645,.764);
  vec2 n=texture2D(skyNoise,(p*vec2(.12,.38)+drift)/256.).rg-.5;
  vec2 m=texture2D(skyNoise,((spin*p)*vec2(.34,.89)-drift*.9)/256.).br-.5;
  vec2 s=texture2D(skyNoise,((spin*p)*vec2(1.1,2.3)+drift*1.81)/256.).ga-.5;
  vec2 f=texture2D(skyNoise,(p*vec2(2.4,5.8)+drift*3.3)/256.).rg-.5;
  vec2 h=vec2(.73,.45)*cos(dot(p,vec2(.38,.62))+.84*uClock);
  h+=vec2(-.3,.55)*cos(dot(p,vec2(-.21,.88))-.56*uClock);
  vec4 r=texture2D(hydro,(spin*p*vec2(.12,.29)+drift*.48)/11.);
  vec2 ripple=(r.rg-.5)*.13;
  return (h*.037+n*.087+m*.098+s*.081+f*.044+ripple)*(.88+uRain*.49);
}
float wake(vec2 at,vec4 boat,float scale){
 vec2 offset=(at-boat.xy)/scale;
 vec2 p=vec2(-dot(offset,boat.zw),dot(offset,vec2(-boat.w,boat.z)));
 float s=max(0.,p.x);
 float spread=abs(p.y);
 float bow=(1.-smoothstep(-1.,9.,p.x))*smoothstep(-9.3,-4.2,p.x);
 float along=smoothstep(-1.,9.,p.x)*(1.-smoothstep(19.,73.,s));
 vec4 curl=texture2D(hydro,at*.076+boat.zw*uClock*.043);
 vec4 density=texture2D(hydro,p*vec2(.04,.17)+.18*curl.rg-vec2(.62,.0)*uClock);
 float edge=spread-2.8-.263*p.x+.48*sin(1.7*spread+.44*s-2.85*uClock)+1.22*(curl.g-.47);
 float crest=exp(-abs(edge)*1.84)+.48*exp(-abs(edge+1.08)*2.81);
 float entry=exp(-abs(spread-(2.7+min(.0,p.x+4.)*.42))*1.83);
 float churn=.28+.87*density.r+.86*curl.b;
 float boiling=smoothstep(.16,.67,density.g+curl.r*.18);
 float prop=smoothstep(6.,12.,s)*exp(-spread*.34)*(1.-smoothstep(14.,43.,s));
 return mix(.34,1.,boiling)*(churn*(.51*along*crest+.48*entry*bow)+prop*.83);
}
void main(){
 vec2 p=vP.xz;
 vec2 box=abs(p)-vec2(154.,111.);
 if(max(box.x,box.y)<-.65)discard;
 float shore=max(0.,length(max(box,vec2(0)))+min(max(box.x,box.y),0.));
 vec3 eye=cameraPosition-vP;
 float dist=length(eye);
 vec3 view=eye/max(dist,.0001);
 vec2 w=waves(p);
 vec3 normal=normalize(vec3(w.x,1.,w.y));
 vec3 refl=reflect(-view,normal);
 float ndv=clamp(dot(normal,view),0.,1.);
 float fresnel=.12+.84*pow(1.-ndv,3.13);
 vec3 sky=mix(uSkyBase,uSkyTop,pow(max(0.,1.-exp(-max(.0,refl.y)*3.85)),.66));
 float aiming=clamp(dot(refl,uSunDir),0.,1.);
 sky+=uSun*pow(aiming,6.)*.31;
 vec3 seen=sky;
 if(mirror>.5){
   vec2 uv=vReflection.xy/vReflection.w;
   uv+=vec2(.75,1.)*w*(.13+.22*smoothstep(10.,245.,dist))*(1.-.52*ndv);
   vec2 edge=smoothstep(vec2(.0),vec2(.029),min(uv,1.-uv));
   vec3 image=texture2D(echo,clamp(uv,.002,.998)).rgb;
   seen=mix(sky,image,edge.x*edge.y*.95);
 }
 float under=texture2D(skyNoise,p*.00029).r;
 vec3 aqua=mix(uWater*vec3(.46,.58,.63),uWater*vec3(1.02,1.47,1.12),.19+.62*(1.-smoothstep(1.,108.,shore+under*27.)));
 aqua*=.86+.24*under+.084*normal.z;
 aqua*=.54+.46*smoothstep(.5,12.,shore);
 float current=texture2D(hydro,p*.004+vec2(uClock*.003,.01)).g;
 aqua*=vec3(.66,.64,.73)*(.66+.43*current);
 vec3 col=mix(aqua,seen,fresnel);
 float chop=texture2D(hydro,p*.044+uClock*.01).a;
 float breaking=smoothstep(.15,.255,length(w))*smoothstep(.64,.94,chop);
 col+=breaking*vec3(.13,.19,.21)*(1.-.87*uNight);
 float glitter=pow(aiming,723.)*4.7+pow(aiming,82.)*.19;
 col+=glitter*uSun*(1.-.78*uNight);
 float mist=1.-exp(-pow(dist*uFog*.89,2.));
 float surf=texture2D(skyNoise,p*vec2(.003,.009)+uClock*.0012).g;
 float wallSpray=(1.-smoothstep(.21,2.6,shore+1.4*w.y))*(.056+.31*surf)*(.79+1.6*chop);
 float foam=fleet*(wake(p,trail[0],1.)+wake(p,trail[1],.88)+.71*wake(p,trail[2],.54));
 foam=wallSpray+foam*(.46+.94*surf);
 col=mix(col,vec3(.77,.92,.91)*(1.-uNight*.68),min(foam,.78));
 col=mix(col,uHaze,mist);
 gl_FragColor=vec4(col,1.);
 #include <colorspace_fragment>
}`

export function ocean(sky:Climate,trails:T.Vector4[]){
 const mirror=new T.WebGLRenderTarget(640,360,{depthBuffer:true,minFilter:T.LinearFilter})
 const reflection=new T.PerspectiveCamera()
 const proj=new T.Matrix4()
 const matrix=new T.Matrix4()
 const uniform={...sky.u,trail:{value:trails},fleet:{value:1},echo:{value:mirror.texture},mirror:{value:0},lookup:{value:matrix}}
 const mat=new T.ShaderMaterial({uniforms:uniform,
    vertexShader:`
    varying vec3 vP;
    varying vec4 vReflection;
    uniform mat4 lookup;
    uniform float uClock;
    void main(){
     vec4 p=modelMatrix*vec4(position,1.);
     float wave=sin(dot(p.xz,vec2(.38,.62))+.84*uClock);
     wave+=.62*sin(dot(p.xz,vec2(-.21,.88))-.56*uClock);
     p.y+=.053*wave;
     vP=p.xyz;
     vReflection=lookup*p;
     gl_Position=projectionMatrix*viewMatrix*p;
    }`,fragmentShader:surface})
 const g=new T.PlaneGeometry(740,740,224,224)
 const a=g.attributes.position
 // Dense tessellation around piers, long triangles out to the hazy horizon.
 const span=(x:number)=>x+Math.sign(x)*Math.pow(Math.max(0,Math.abs(x)-260)/110,3)*3540
 for(let i=0;i<a.count;i++)a.setXY(i,span(a.getX(i)),span(a.getY(i)))
 const mesh=new T.Mesh(g,mat)
 mesh.name='Water · harbour reflections'
 mesh.rotation.x=-Math.PI/2;mesh.position.y=-2.04;mesh.frustumCulled=false
 const normal=new T.Vector3(0,1,0),dir=new T.Vector3(),ground=new T.Vector3()
 const dims=new T.Vector2()
 let last=-99
 function reflect(renderer:T.WebGLRenderer,scene:T.Scene,camera:T.PerspectiveCamera,on:boolean,refresh:boolean,quality:number){
   uniform.mirror.value=on?1:0
   if(!on)return
   const t=sky.u.uClock.value
   if(!refresh&&t>=last&&t-last<.16)return
   last=t
   renderer.getDrawingBufferSize(dims)
   const s=Math.min(quality,1152/dims.x)
   const w=Math.max(2,Math.round(dims.x*s)),h=Math.max(2,Math.round(dims.y*s))
   if(w!==mirror.width||h!==mirror.height)mirror.setSize(w,h)
   reflection.copy(camera,false)
   reflection.position.y=2*mesh.position.y-camera.position.y
   camera.getWorldDirection(dir).reflect(normal)
   reflection.up.set(0,1,0).applyQuaternion(camera.quaternion).reflect(normal)
   reflection.lookAt(ground.copy(reflection.position).add(dir))
   reflection.updateMatrixWorld()
   proj.set(.5,0,0,.5,0,.5,0,.5,0,0,.5,.5,0,0,0,1)
   matrix.copy(proj).multiply(reflection.projectionMatrix).multiply(reflection.matrixWorldInverse)
   const old=renderer.getRenderTarget()
   mesh.visible=false
   try{
     renderer.setRenderTarget(mirror)
     renderer.render(scene,reflection)
   }finally{
     mesh.visible=true
     renderer.setRenderTarget(old)
   }
 }
 return {mesh,reflect,fleet:uniform.fleet,dispose(){mirror.dispose()}}
}