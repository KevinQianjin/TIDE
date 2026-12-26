import * as T from 'three'
import type {Display, Network} from '../model'

// All vertices, including the moving scan sheet, are in survey world coordinates.
// A single phase drives the surface, structural returns and the pipe tracers.
const common=/* glsl */`
uniform float t, scanZ, entering, strength, streaming;
uniform vec3 focus, focusTint;
uniform float focused;
float aa(float d,float halfWidth){
 float w=max(.001,fwidth(d)*.66);
 return 1.-smoothstep(halfWidth-w,halfWidth+w,abs(d));
}
float lattice(vec2 p,float stepSize,float thickness){
 vec2 s=abs(mod(p+stepSize*.5,stepSize)-stepSize*.5);
 vec2 dw=clamp(fwidth(p),vec2(.01),vec2(stepSize));
 vec2 l=1.-smoothstep(vec2(-.24),vec2(.93),(s-thickness)/dw);
 return max(l.x,l.y);
}
float h(vec2 p){return fract(sin(dot(p,vec2(12.87,73.19)))*52426.188);}
float sweep(vec3 p){return p.z-.16*p.x-scanZ;}
float acquired(vec3 p){return 1.-smoothstep(entering-11.,entering+8.,p.z-.16*p.x);}
`
const ground=/* glsl */`
varying vec3 world;
`+common+/* glsl */`
void main(){
 vec2 p=world.xz;
 float d=length(p*vec2(.84,1.));
 float field=1.-smoothstep(100.,490.,d);
 vec2 edge=abs(p)-vec2(154.,111.);
 float e=max(edge.x,edge.y);
 float inside=1.-smoothstep(-.52,.52,e);
 float fine=lattice(p,5.,.033);
 float grid=lattice(p,20.,.104);
 vec2 tick=abs(mod(p+10.,20.)-10.);
 float crosses=1.-smoothstep(.59,1.,max(tick.x,tick.y));
 vec3 c=mix(vec3(.0014,.003,.011),vec3(.004,.026,.065),field*.88);
 c+=inside*vec3(.0004,.009,.02);
 c+=field*vec3(.003,.073,.16)*(.13*fine+.29*grid+.56*crosses);
 float boundary=aa(e,.225)+aa(e-1.08,.028)*.38;
 vec2 scaleMarks=abs(mod(p+1.,2.)-1.);
 float micro=(edge.x>edge.y?aa(scaleMarks.y,.078):aa(scaleMarks.x,.078));
 float major=edge.x>edge.y?aa(tick.y,.15):aa(tick.x,.15);
 float scale=step(.92,e)*(micro*(1.-step(2.44,e))+major*(1.-step(5.,e)));
 c+=vec3(.012,.43,.77)*(.62*boundary+.43*scale);
 float corner=step(143.,abs(p.x))*step(100.,abs(p.y));
 c+=vec3(.18,.79,.98)*corner*aa(e-1.41,.52);
 // Ranging reticle and concentric 25 metre rings, tied to the chosen sensor.
 vec2 r=p-focus.xz;
 float radius=length(r);
 float ring=aa(mod(radius+12.5,25.)-12.5,.157);
 float angle=atan(r.y,r.x);
 float radial=step(.44,cos(angle*14.))*.55+.45;
 float band=exp(-max(0.,radius-10.)*.035);
 float wave=mod(t*13.,58.);
 float pulse=exp(-.32*abs(radius-wave))*(1.-smoothstep(30.,58.,wave));
 c+=focusTint*focused*(.18*band+.07*ring*radial+.25*pulse)*field;
 float line=sweep(world);
 float sheen=exp(-abs(line)*.31)+.5*exp(-abs(line)*.059);
 c+=vec3(.018,.64,.92)*(.23*sheen+aa(line,.37)*.77)*inside;
 c+=vec3(.001,.044,.09)*exp(-abs(e)*.24);
 gl_FragColor=vec4(c,1.);
 #include <colorspace_fragment>
}`

const buildingVertex=/* glsl */`
varying vec3 world, cell, ext, side;
void main(){
  mat4 pose=modelMatrix*instanceMatrix;
  world=(pose*vec4(position,1.)).xyz;
  cell=position;side=abs(normal);
  ext=vec3(length(pose[0].xyz),length(pose[1].xyz),length(pose[2].xyz));
  gl_Position=projectionMatrix*viewMatrix*vec4(world,1.);
}`
const buildingFragment=/* glsl */`
varying vec3 world, cell, ext, side;
`+common+/* glsl */`
void main(){
 float scan=sweep(world);
 float hit=exp(-abs(scan)*.105);
 float linear=exp(-abs(scan)*1.35);
 vec3 margins=(.5-abs(cell))*ext+1000.*side;
 float outline=aa(min(margins.x,min(margins.y,margins.z)),.06);
 float height=clamp(world.y/77.,0.,1.);
 bool roof=side.y>.95;
 vec2 uv=roof?world.xz:vec2(side.x>.9?world.z:world.x,world.y);
 float slab=aa(mod(uv.y+1.66,3.32)-1.66,.057);
 vec2 tex=uv/vec2(2.18,3.32);
 vec2 q=abs(fract(tex)-.5);
 float points=1.-smoothstep(.08,.24,length(q));
 float data=smoothstep(.31,.86,h(floor(tex)));
 float across=1.-smoothstep(.07,.94,length(fwidth(tex)));
 float strips=aa(mod(uv.x+1.09,2.18)-1.09,.044);
 float glazing=across*(.23*strips+.30*slab+.36*points*data);
 float sky=roof?.41:.13;
 vec3 col=vec3(.004,.071,.19)*(sky+height*.32+glazing*1.76);
 col+=vec3(.008,.27,.49)*outline*(.43+height*.67);
 col+=vec3(.0,.43,.74)*(hit*(.14+glazing+outline*.89)+linear*.50);
 col+=vec3(.01,.12,.26)*(.6+.4*hit)*aa(100.*mod(uv.y+.3,.6)-30.,1.)*across;
 if(ext.y<1.)col*=.44;
 float a=acquired(world)*strength;
 gl_FragColor=vec4(col,a);
 #include <colorspace_fragment>
}`

const pipeVertex=/* glsl */`
attribute vec4 energy;
attribute float lineId;
varying vec3 world;
varying vec4 data;
varying float along, facing, edge;
void main(){
 mat4 pose=modelMatrix*instanceMatrix;
 world=(pose*vec4(position,1.)).xyz;
 vec3 n=normalize(mat3(pose)*normal);
 facing=abs(dot(n,normalize(cameraPosition-world)));
 data=energy;
 edge=lineId;
 along=(position.y+.5)*length(pose[1].xyz);
 gl_Position=projectionMatrix*viewMatrix*vec4(world,1.);
}`
const pipeFragment=/* glsl */`
varying vec3 world;
varying vec4 data;
varying float along, facing, edge;
uniform float picked;
`+common+/* glsl */`
void main(){
 float velocity=sign(data.w)*(3.+4.*sqrt(abs(data.w)));
 float u=fract((along-t*velocity)/12.);
 float trail=smoothstep(.54,.99,u)*step(.02,abs(data.w))*streaming;
 float scan=exp(-abs(sweep(world))*.125);
 float hover=1.-step(.2,abs(picked-edge));
 vec3 c=data.rgb;
 float glow=pow(clamp(facing,0.,1.),6.2);
 float a=(.095+glow*(.52+.58*trail+.95*scan+.66*hover));
 gl_FragColor=vec4(c+vec3(.15,.18,.19)*hover,a*acquired(world));
 #include <colorspace_fragment>
}`

const sheetFragment=/* glsl */`
varying vec2 st;
`+common+/* glsl */`
void main(){
  float y=st.y;
  float x=st.x;
  float band=1.-smoothstep(.0,.89,y);
  float nearGround=exp(-y*14.);
  float striation=step(.985,fract(st.x*117.))*.21;
  float c=band*(.052+.02*sin(y*329.)+striation)+nearGround*.25;
  float worldZ=scanZ+(x-.5)*49.28;
  c*=(1.-smoothstep(108.,111.,abs(worldZ)));
  gl_FragColor=vec4(.009,.51,.88,c);
  #include <colorspace_fragment>
}`
const detectorFragment=/* glsl */`
varying vec2 st;
`+common+/* glsl */`
void main(){
  vec2 p=(st-.5)*36.;
  float r=length(p);
  float u=atan(p.y,p.x);
  float disc=exp(-r*.20);
  float reticle=aa(r-6.3,.22)+aa(r-8.,.16)*step(-.5,cos(u*4.+t*1.6));
  float dials=aa(r-10.9,.87)*step(.75,cos(u*48.));
  float frames=aa(r-12.,.18)*step(.5,cos(u*3.-t));
  float ring=aa(r-14.3,.13)*step(.72,cos(u*4.));
  float w=reticle+.48*dials+.77*frames+.67*ring+.68*disc;
  gl_FragColor=vec4(focusTint,w);
  #include <colorspace_fragment>
}`
const planeVertex=/* glsl */`
varying vec2 st;
void main(){st=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}
`

function architecture(city:T.Group,mat:T.ShaderMaterial){
 const parts:T.Matrix4[]=[]
 const m=new T.Matrix4(),scale=new T.Vector3()
 city.updateMatrixWorld(true)
 // Read the same street blocks, towers, rooftop boxes and pavement the camera sees.
 city.traverse(obj=>{
   const mesh=obj as T.InstancedMesh
   if(!mesh.isInstancedMesh||!mesh.name.startsWith('cube:'))return
   for(let i=0;i<mesh.count;i++){
     mesh.getMatrixAt(i,m)
     m.premultiply(mesh.matrixWorld)
     scale.setFromMatrixScale(m)
     const area=scale.x*scale.z
     if(m.elements[13]<.2||area<33||area>4100||Math.min(scale.x,scale.z)<3.6)continue
     if(scale.y<.5&&area<540)continue
     parts.push(m.clone())
   }
 })
 const model=new T.InstancedMesh(new T.BoxGeometry(),mat,parts.length)
 parts.forEach((pose,i)=>model.setMatrixAt(i,pose))
 model.name='Survey · surface returns';model.renderOrder=5;model.frustumCulled=false
 return model
}
export function scanScene(net:Network,city:T.Group){
 const root=new T.Group()
 root.visible=false;root.name='Network tomography'
 const u={
   t:{value:0},entering:{value:333},scanZ:{value:0},strength:{value:1},streaming:{value:1},picked:{value:-1},
   focus:{value:new T.Vector3()},focusTint:{value:new T.Color('#49edff')},focused:{value:0}
 }
 const add={uniforms:u,blending:T.AdditiveBlending,transparent:true,depthWrite:false}
 const plate=new T.Mesh(new T.PlaneGeometry(6400,6400),new T.ShaderMaterial({
   uniforms:u,vertexShader:'varying vec3 world;void main(){world=(modelMatrix*vec4(position,1.)).xyz;gl_Position=projectionMatrix*viewMatrix*vec4(world,1.);}',fragmentShader:ground
 }))
 plate.rotation.x=-Math.PI/2;plate.position.y=-11.2;plate.renderOrder=-5
 const structures=architecture(city,new T.ShaderMaterial({...add,vertexShader:buildingVertex,fragmentShader:buildingFragment}))
 const sheet=new T.Mesh(new T.PlaneGeometry(308,105),new T.ShaderMaterial({...add,side:T.DoubleSide,vertexShader:planeVertex,fragmentShader:sheetFragment}))
 sheet.rotation.y=-Math.atan(.16);sheet.scale.x=Math.hypot(1,.16)
 sheet.renderOrder=7
 const target=new T.Mesh(new T.PlaneGeometry(36,36),new T.ShaderMaterial({...add,vertexShader:planeVertex,fragmentShader:detectorFragment}))
 target.rotation.x=-Math.PI/2;target.renderOrder=8
 const shell=new T.CylinderGeometry(1,1,1,24,1,true)
 const data=new T.InstancedBufferAttribute(new Float32Array(net.edges.length*4),4)
 const ids=new T.InstancedBufferAttribute(Float32Array.from(net.edges,(_,i)=>i),1)
 shell.setAttribute('energy',data);shell.setAttribute('lineId',ids)
 const aura=new T.InstancedMesh(shell,new T.ShaderMaterial({...add,vertexShader:pipeVertex,fragmentShader:pipeFragment}),net.edges.length)
 aura.renderOrder=6
 const pos=(i:number)=>{const n=net.nodes[i];return new T.Vector3(n.x,-2-2*n.depth,n.z)}
 const vec=new T.Vector3(0,1,0)
 for(const [i,item] of net.edges.entries()){
   const a=pos(item.a),b=pos(item.b),dir=b.clone().sub(a),l=dir.length()
   const r=3.22+item.diameter*.008
   aura.setMatrixAt(i,new T.Matrix4().compose(a.lerp(b,.5),new T.Quaternion().setFromUnitVectors(vec,dir.normalize()),new T.Vector3(r,l,r)))
 }
 root.add(plate,aura,structures,sheet,target)
 let began=-10,entered=false
 const tint=new T.Color(),orange=new T.Color('#ff7324')
 function set(d:Display){
   root.visible=d.view!=='city'&&d.layer!=='surface'&&!d.storm?.surface
   if(!root.visible){entered=false;return}
   if(!entered){began=u.t.value;entered=true}
   aura.visible=!d.storm
   u.strength.value=d.storm ? .55 : d.view==='network' ? 1 : .56
   u.streaming.value=d.flow?1:0
   const r=d.reveal&&d.view==='compare'?d.state.result:null
   const groundTruth=r?(d.repaired?r.repair:r.truth):null
   const source=groundTruth??(d.valve?d.state.pending?.restricted:null)??d.summary
   const k=groundTruth?groundTruth.site:d.selected
   const found=!d.storm&&k!==null&&k>=0
   target.visible=found
   u.focused.value=found?1:0
   if(found){
     u.focus.value.copy(pos(k!))
     target.position.copy(u.focus.value);target.position.y+=3.7
   }
   u.focusTint.value.set(r?'#23ffc4':'#50ecfb')
   for(const [i,e] of net.edges.entries()){
     const flow=source.flow[i]
     const risk=Math.max(d.summary.location[e.a]||0,d.summary.location[e.b]||0)
     tint.set(d.repaired?'#13ffd2':'#1fcaff')
     if(d.view!=='network')tint.lerp(orange,Math.sqrt(risk))
     if(d.valve&&d.selected!==null&&i===net.probes[d.selected].valve)tint.copy(orange)
     data.setXYZW(i,tint.r,tint.g,tint.b,flow)
   }
   data.needsUpdate=true
 }
 function update(time:number,motion:boolean){
   u.t.value=time
   if(!root.visible)return
   const dt=time-began
   u.entering.value=motion?Math.min(180,dt*360-152):250
   u.scanZ.value=motion?(dt<.86?u.entering.value:(1-((dt-.86)/10.8)%1)*320-160):0
   sheet.position.set(0,41.4,u.scanZ.value)
 }
 return {root,set,update,pick:(i:number)=>{u.picked.value=i}}
}