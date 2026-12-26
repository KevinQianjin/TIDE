import * as T from 'three'
import {rainField} from './rainField'
import {lossAt,conduits,inlets,type StormLayer} from '../storm'
import {hazardColours,riskClass} from '../flood'
import {Kit} from './kit'

const vertex=/* glsl */`
attribute vec4 gauge; // water depth fraction, relative flux, surcharge, obstruction
attribute float channel;
attribute vec3 signalColour;
varying vec3 tint;
varying vec4 state;
varying float distanceAlong, side, wall, top, station;
varying vec3 eyeNormal;
uniform float clock;
void main(){
 vec3 p=position;
 state=gauge;
 tint=signalColour;
 float level=clamp(2.*state.x-1.+.021*sin(29.*p.y-3.*clock)*smoothstep(.04,.25,state.x),-.999,.999);
 top=step(level-.012,p.z);
 #ifdef WATER
  if(p.z>level){
    p.z=level;
    p.x=clamp(p.x,-sqrt(1.-level*level),sqrt(1.-level*level));
  }
  p.xz*=.935;
 #endif
 distanceAlong=p.y+.5;
 side=p.x;
 wall=p.z;
 station=channel;
 eyeNormal=normalize(normalMatrix*mat3(instanceMatrix)*vec3(normal.x,.0,normal.z+.00001));
 gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(p,1.);
}`
const fragment=/* glsl */`
varying vec4 state;
varying float distanceAlong, side, wall, top,station;
varying vec3 eyeNormal;
uniform float clock,flowOn,selected,picked,blind,checking;
varying vec3 tint;
void main(){
 vec3 ink=mix(vec3(.002,.34,.24),vec3(.0,1.,.45),state.x);
 ink=mix(ink,vec3(1.,.315,.015),step(.9999,state.x));
 ink=mix(ink,vec3(1.0,.07,.017),state.z);
 ink=mix(ink,tint,blind);
 float scan=1.-step(.2,abs(station-checking));
 float pulse=scan*(1.-smoothstep(.0,.15,abs(fract(distanceAlong-clock*.69)-.5)));
 float focus=1.-step(.2,min(abs(station-selected),abs(station-picked)));
 float t=distanceAlong;
 float direction=(3.+state.y*3.)*t-(.32+.64*state.y)*clock;
 float light=smoothstep(.16,.6,fract(direction-.17*abs(side)))*(1.-smoothstep(.6,.74,fract(direction-.17*abs(side))));
 float stripe=1.-smoothstep(.032,.074,abs(fract(t*5.+.246*abs(side)-clock*(.85+state.y))-.5));
 float s=state.y;
 #ifdef WATER
   if(state.x<.002)discard;
   float edge=1.-pow(clamp(abs(eyeNormal.z),0.,1.),.6);
   float flow=step(.0001,s)*flowOn;
   vec3 c=ink*(.23+.72*edge+.35*top+.48*light*flow);
   c+=vec3(.60,1.,.86)*(.09*focus+.83*stripe*flow);
   c+=vec3(.00,.09,.035)*step(.95,top);
   gl_FragColor=vec4(c+tint*pulse,1.);
 #else
   float fresnel=pow(max(0.,1.-abs(eyeNormal.z)),2.);
   float seam=1.-smoothstep(.006,.019,abs(fract(t*8.-.5)-.5));
   float band=step(.84,t)*step(t,.935)*step(.01,state.w);
   float warning=fract((t+side*.021)*51.);
   float hatch=smoothstep(.2,.27,warning)*(1.-smoothstep(.72,.79,warning));
   vec3 c=mix(ink,vec3(.05,.92,.61),.12)+vec3(.12,.24,.19)*seam;
   c=mix(c,vec3(1.,.15+hatch*.38,.02),band);
   c=mix(c,tint*(1.03+pulse*2.)+vec3(.2,.15,.3)*seam,blind);
   float a=.125+.25*blind+.21*pulse+.63*fresnel+.26*seam+.17*focus+.71*band;
   gl_FragColor=vec4(c,min(1.,a));
 #endif
 #include <colorspace_fragment>
}`
const floodWave=/* glsl */`
varying vec2 at;
uniform float clock;
void main(){
 float r=length(at);
 float circle=fract(r*2.7-clock*.59);
 float ring=1.-smoothstep(.0,.085,abs(circle-.5));
 float corners=step(.15,cos(atan(at.y,at.x)*12.+clock))*step(.81,r)*step(r,.85);
 float a=(.23+ring*.71)*(1.-smoothstep(.12,1.,r))+.9*corners;
 gl_FragColor=vec4(1.,.125,.023,a);
 #include <colorspace_fragment>
}`

export function stormGeometry(){
 const root=new T.Group(),kit=new Kit(undefined,false)
 root.name='Gravity drains · hydraulic state and posterior risk';root.visible=false
 const g=new T.CylinderGeometry(1,1,1,48,1,false)
 const gauge=new T.InstancedBufferAttribute(new Float32Array(4*conduits.length),4)
 const channel=new T.InstancedBufferAttribute(Float32Array.from(conduits,e=>e.a),1)
 g.setAttribute('gauge',gauge);g.setAttribute('channel',channel)
 const signal=new T.InstancedBufferAttribute(new Float32Array(conduits.length*3),3)
 g.setAttribute('signalColour',signal)
 const uniforms={blind:{value:0},checking:{value:-1},clock:{value:0},flowOn:{value:1},picked:{value:-1},selected:{value:-1},rain:{value:0}}
 function material(water:boolean){
   return new T.ShaderMaterial({uniforms,defines:water?{WATER:1}:{},vertexShader:vertex,fragmentShader:fragment,
     transparent:!water,side:T.DoubleSide,depthWrite:water,blending:water?T.NormalBlending:T.AdditiveBlending})
 }
 const skin=new T.InstancedMesh(g,material(false),conduits.length)
 const water=new T.InstancedMesh(g,material(true),conduits.length)
 skin.renderOrder=4
 const flow=new T.InstancedMesh(new T.CylinderGeometry(1,1,1,24),new T.MeshBasicMaterial({color:'#ffffff'}),inlets.length)
 flow.frustumCulled=false
 const shafts=new T.InstancedMesh(new T.CylinderGeometry(1,1,1,32),
    new T.MeshBasicMaterial({transparent:true,opacity:.34,color:'#68ffd2',depthWrite:false}),inlets.length)
 shafts.renderOrder=3
 const rings=new T.InstancedMesh(new T.TorusGeometry(1,.089,6,40),new T.MeshBasicMaterial(),inlets.length)
 const waves=new T.InstancedMesh(new T.PlaneGeometry(1,1),new T.ShaderMaterial({
   uniforms,vertexShader:'varying vec2 at;void main(){at=position.xy*2.;gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);}',
   fragmentShader:floodWave,transparent:true,depthWrite:false,blending:T.AdditiveBlending
 }),inlets.length)
 waves.frustumCulled=false;waves.renderOrder=9
 const basis=new T.Matrix4(),v=new T.Vector3(),up=new T.Vector3(0,1,0)
 const center=(id:number)=>{const n=inlets[id];return new T.Vector3(n.x,-1.4-n.depth*2,n.z)}
 for(const pipe of conduits){
    const a=center(pipe.a),b=center(pipe.b),d=b.clone().sub(a),len=d.length()
    const radius=1.61+3.24*pipe.diameter
    d.normalize()
    const x=d.clone().cross(up).normalize(),z=x.clone().cross(d).normalize()
    basis.makeBasis(x,d,z).scale(v.set(radius,len,radius)).setPosition(a.lerp(b,.5))
    skin.setMatrixAt(pipe.a,basis);water.setMatrixAt(pipe.a,basis)
 }
 for(const {id,x,z,depth} of inlets){
    const y=-1.4-2*depth
    const r=id===12?5.45:4.42
    const h=1.21-y
    shafts.setMatrixAt(id,basis.makeScale(r,h,r).setPosition(x,1.21-h*.5,z))
    rings.setMatrixAt(id,basis.makeRotationX(-Math.PI/2).scale(v.set(r,r,r)).setPosition(x,1.22,z))
    for(let j=0;j<14;j++){
      const angle=j*Math.PI/7
      kit.box(x+r*Math.cos(angle),.83,z+r*Math.sin(angle),.65,.44,.135,'#9bdef4',-angle,'flat')
    }
    kit.cyl(x,y-.22,z,r+.19,.56,'#124575',true,'flat')
 }
 const rainGeometry=new T.BufferGeometry()
 const coords:number[]=[]
 for(let i=0;i<844;i++){
   const hash=(seed:number)=>((Math.sin(i*71.335+seed)*4573.762)%1+1)%1
   const x=hash(1)*310-155,z=hash(3)*211-106,y=hash(4)*45
   coords.push(x,y,z,x,y+.85,z)
 }
 rainGeometry.setAttribute('position',new T.Float32BufferAttribute(coords,3))
 const radar=rainField(rainGeometry,uniforms.clock)
 const rain=new T.LineSegments(rainGeometry,new T.ShaderMaterial({
   uniforms,transparent:true,depthWrite:false,blending:T.AdditiveBlending,
   vertexShader:`uniform float clock,rain;attribute float exposure;varying float power;
    void main(){
     float base=mod(position.y-clock*37.,45.);
     float cap=mod(position.y-clock*37.+(gl_VertexID%2==1?-.85:0.),45.);
     float seed=fract(sin(position.x*64.132+position.z*1.55)*639.45);
     float intensity=rain*exposure;
      power=smoothstep(seed-.05,seed+.05,intensity)*(1.-smoothstep(42.,44.,cap))*(.22+.22*intensity);
     gl_Position=projectionMatrix*modelViewMatrix*vec4(position.x,base,position.z,1.);
    }`,
   fragmentShader:'varying float power;void main(){gl_FragColor=vec4(.38,.85,1.,power);}'
 }))
 rain.frustumCulled=false;rain.renderOrder=5
 root.add(kit.finish(),skin,water,flow,shafts,rings,waves,rain,radar.field)
 const colour=new T.Color()
 return {root,skin,select:(i:number)=>{uniforms.picked.value=i},
  apply(layer:StormLayer|undefined,markers:boolean){
   root.visible=!!layer&&!layer.surface
   if(!layer)return
   const {frame,event,focus,analysis}=layer
   uniforms.blind.value=analysis?1:0
   uniforms.checking.value=analysis?.active??-1
   const hazard=(i:number)=>hazardColours[riskClass(i===12?0:analysis?.risk[i]??0,analysis?.active===i)]
   uniforms.selected.value=focus;uniforms.flowOn.value=markers?1:0
   radar.apply(layer)
   uniforms.rain.value=frame.rain/150
   rain.visible=markers&&frame.rain>0
   for(const e of conduits){
     const s=frame.items[e.a]
     const flood=s.spill>1e-8
     colour.set(hazard(e.a));signal.setXYZ(e.a,colour.r,colour.g,colour.b)
     gauge.setXYZW(e.a,s.ratio,s.flow/e.full,flood?1:s.depth>e.diameter?.78:0,lossAt(event,e.a)/100)
   }
   for(const {x,id,z,depth} of inlets){
     const s=frame.items[id]
     const level=s?s.depth/depth:frame.outflow/conduits[10].full*.92
     const spilled=s&&s.spill>1e-8
     const high=s&&s.depth>conduits[id].diameter
     const color=analysis?hazard(id):spilled?'#ff4923':high?'#ff922e':id===12?'#00f0b4':'#33f8c6'
     rings.setColorAt(id,colour.set(id===focus&&!analysis?'#f3ffff':color))
     flow.setColorAt(id,colour.set(color))
     const h=Math.max(.00001,level*(2.59+2*depth)),r=level>.002?(s?3.98:5.1):.001
     flow.setMatrixAt(id,basis.makeScale(r,h,r).setPosition(x,-1.4-2*depth+h*.5,z))
     const width=spilled?Math.min(64,24+90*s.spill):.00001
     waves.setMatrixAt(id,basis.makeRotationX(-Math.PI/2).scale(v.set(width,width,1)).setPosition(x,2.2,z))
   }
   gauge.needsUpdate=true;signal.needsUpdate=true
   waves.instanceMatrix.needsUpdate=true;flow.instanceMatrix.needsUpdate=true
   flow.instanceColor!.needsUpdate=true;rings.instanceColor!.needsUpdate=true
  },
  update(time:number){uniforms.clock.value=time}
 }
}
