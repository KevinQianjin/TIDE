import * as T from 'three'
import type {Climate} from './atmosphere'
import type {FloodField} from '../flood'

// World x/z correspond to columns/rows of the hydraulic road grid. Encode two
// bytes per depth: bilinear interpolation remains linear after unpacking. This
// works without WebGL floating point texture filtering.
const fieldSource=/* glsl */`
uniform sampler2D streetDepth;
uniform vec2 span;
float levelAt(vec2 world){
  vec2 uv=world/span+.5;
  return dot(texture2D(streetDepth,uv).rg,vec2(65.28,.255));
}
`
const vert=/* glsl */`
${fieldSource}
uniform float uClock;
varying vec3 world;
void main(){
  world=position;
  world.xz*=span;
  float depth=levelAt(world.xz);
  float ripples=.004*sin(2.7*world.x+4.7*world.z+2.3*uClock)+.003*sin(1.9*world.x-6.*world.z+4.1*uClock);
  world.y=.15+depth+min(1.,depth*35.)*ripples;
  gl_Position=projectionMatrix*viewMatrix*vec4(world,1.);
}`
const frag=/* glsl */`
${fieldSource}
varying vec3 world;
uniform float uClock,uRain,uNight,echoOn,uFog;
uniform sampler2D streetEcho,skyNoise,hydro;
uniform mat4 streetProjection;
uniform vec3 uSunDir,uSun,uHaze,uSkyBase;
vec2 drop(vec2 p,float t){
  vec2 key=floor(p);
  float k=fract(52.982*fract(.06711*key.x+.00584*key.y));
  vec2 r=fract(p)-.5+.28*(vec2(fract(k*17.71),fract(k*21.17))-.5);
  float a=fract(t*1.36+17.1*k);
  float d=length(r),w=.36*a;
  float edge=d-w;
  return r*sin(edge*98.)*exp(-43.*abs(edge))*(1.-smoothstep(.36,.94,a))*step(k,.12+.84*uRain);
}
void main(){
  vec2 p=world.xz;
  float d=levelAt(p);
  if(d<.0025)discard;
  // Kerbs are impermeable faces. Do not feather the water across buildings.
  vec2 lane=abs(mod(p+vec2(70.,32.),vec2(70.,64.))-vec2(35.,32.));
  if(min(lane.x,lane.y)>6.98)discard;
  float t=uClock;
  vec3 view=cameraPosition-world;
  float distanceToEye=length(view);
  view=normalize(view);
  vec2 direction=vec2(levelAt(p-vec2(.34,0.))-levelAt(p+vec2(.34,0.)),levelAt(p-vec2(0.,.34))-levelAt(p+vec2(0.,.34)));
  vec2 noiseA=texture2D(hydro,p*.094+vec2(.018,-.007)*t).rg-.5;
  vec2 noiseB=texture2D(hydro,p.yx*.251+vec2(-.024,.013)*t).gr-.5;
  vec2 drops=drop(p*1.55,t)+drop(p.yx*2.3+.42,t*.82).yx;
  vec2 warp=direction*.84+noiseA*.087+noiseB*.048+.43*drops*uRain;
  warp+=.006*vec2(sin(9.*p.x+p.y*2.5+2.3*t),sin(7.*p.y+3.*p.x+2.7*t));
  vec3 normal=normalize(vec3(warp.x,1.,warp.y));
  float f=pow(1.-clamp(dot(normal,view),0.,1.),3.);
  vec3 sky=uSkyBase*.58+vec3(.04,.105,.145)*(.88-.6*uNight);
  vec3 reflected=sky;
  if(echoOn>.5){
    vec4 pin=streetProjection*vec4(p.x,.146,p.y,1.);
    vec2 uv=pin.xy/max(pin.w,.001)+warp*vec2(.042,.126);
    vec2 border=smoothstep(vec2(.0),vec2(.027),min(uv,1.-uv));
    vec3 mirror=texture2D(streetEcho,clamp(uv,.002,.998)).rgb;
    reflected=mix(sky,mirror,border.x*border.y);
  }
  float light=1.-.71*uNight;
  vec3 shallow=vec3(.042,.068,.081)*light;
  vec3 deep=vec3(.016,.055,.075)*light;
  vec3 base=mix(shallow,deep,smoothstep(.018,.24,d));
  vec3 c=mix(base,reflected,.46+.49*f);
  c+=vec3(.08,.15,.195)*length(drops)*uRain;
  vec3 sun=normalize(uSunDir);
  c+=uSun*pow(max(0.,dot(reflect(-view,normal),sun)),110.)*.43;
  float foam=(1.-smoothstep(.005,.017,d))*(.68+noiseA.x)*smoothstep(.002,.005,d);
  float ripple=smoothstep(.035,.09,length(drops))*uRain;
  c+=vec3(.35,.52,.61)*(.157*foam+.18*ripple)*(.83+.17*light);
  c=mix(c,uHaze,smoothstep(.03,1.,distanceToEye*uFog));
  float alpha=smoothstep(.0025,.014,d)*(.57+.35*smoothstep(.015,.13,d));
  gl_FragColor=vec4(c,alpha);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`

export function streetWater(air:Climate){
  const root=new T.Group()
  root.name='Predicted road water · finite volume grid'
  const span={value:new T.Vector2()}
  const streetDepth={value:null as T.DataTexture|null}
  const material=new T.ShaderMaterial({vertexShader:vert,fragmentShader:frag,
    uniforms:{...air.u,span,streetDepth},transparent:true,depthWrite:false,side:T.FrontSide,polygonOffset:true,
    polygonOffsetFactor:-1,polygonOffsetUnits:-1})
  let last:FloodField|undefined,mesh:T.Mesh|undefined,packed:Uint8Array<ArrayBuffer>
  function set(h?:FloodField){
    root.visible=!!h
    if(!h||last===h)return
    const {nx,nz,depth,dx,dz}=h
    if(!mesh||last?.nx!==nx||last?.nz!==nz){
      if(mesh){root.remove(mesh);mesh.geometry.dispose();streetDepth.value?.dispose()}
      packed=new Uint8Array(nx*nz*2)
      const texture=new T.DataTexture(packed,nx,nz,T.RGFormat,T.UnsignedByteType)
      texture.magFilter=texture.minFilter=T.LinearFilter
      texture.generateMipmaps=false;texture.flipY=false
      streetDepth.value=texture
      const plane=new T.PlaneGeometry(1,1,nx*3,nz*3).rotateX(-Math.PI/2)
      mesh=new T.Mesh(plane,material)
      mesh.frustumCulled=false
      mesh.renderOrder=11
      root.add(mesh)
    }
    span.value.set(nx*dx,nz*dz)
    for(let i=0;i<depth.length;i++){
      const mm=Math.min(65535,Math.round(depth[i]*1000))
      packed[2*i]=mm>>8;packed[2*i+1]=mm&255
    }
    streetDepth.value!.needsUpdate=true
    last=h
  }
  return {root,set,dispose(){streetDepth.value?.dispose();mesh?.geometry.dispose();material.dispose()}}
}
