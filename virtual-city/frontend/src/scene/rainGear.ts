import * as T from 'three'
import type {Climate} from './atmosphere'

// Positions are in metres relative to the palm. Eight radial seams are cut
// separately so reflections break at the ribs, including on the underside.
const segments=8
const crown=1.254
const radius=.677
const sector=Math.PI*2/segments
function skin(angle:number,latitude:number,seam:number){
  const sag=Math.sin(seam*Math.PI)**2
  const u=Math.sin(latitude*1.186)/Math.sin(1.186)
  const r=radius*u*(1-.052*u*sag)
  const y=crown-.295*(1-Math.cos(latitude*1.186))/(1-Math.cos(1.186))+.018*sag*u-.014*sag*latitude**6
  return [Math.cos(angle)*r,y,Math.sin(angle)*r] as const
}
export function canopy(){
 const p:number[]=[],idx:number[]=[],uv:number[]=[],col:number[]=[]
 const rows=[0,.23,.46,.63,.79,.93,.985,1]
 for(let i=0;i<segments;i++){
   const offset=p.length/3
   for(let j=0;j<rows.length;j++)for(let k=0;k<=6;k++){
     const a=k/6,latitude=rows[j]
     const xyz=skin((i+a)*sector,latitude,a)
     p.push(...xyz)
     uv.push(a,latitude)
     const v=(.91+.09*Math.sin(Math.PI*a))*(i%2?.92:1.)
     col.push(v,v,v)
     if(k&&j){
       const h=offset+j*7+k
       if(j>1)idx.push(h-8,h-7,h-1)
       idx.push(h-1,h-7,h)
     }
   }
 }
 const g=new T.BufferGeometry()
 g.setAttribute('position',new T.Float32BufferAttribute(p,3))
 g.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
 g.setAttribute('color',new T.Float32BufferAttribute(col,3))
 g.setIndex(idx);g.computeVertexNormals()
 const normals=g.getAttribute('normal')
 for(let i=0;i<normals.count;i++)if(i%56<7)normals.setXYZ(i,0,1,0)
 return g
}

export function wetFabric(plane:T.Plane,air:Climate){
 const m=new T.MeshPhongMaterial({clippingPlanes:[plane],vertexColors:true,shininess:54,specular:0x486379,side:T.DoubleSide})
 m.customProgramCacheKey=()=>'rainCloth/v3'
 m.onBeforeCompile=s=>{
   s.uniforms.uClock=air.u.uClock
   s.uniforms.uRain=air.u.uRain
   s.uniforms.hydro=air.u.hydro
   s.vertexShader='varying vec2 panel; varying float stitch; \n'+s.vertexShader.replace('#include <begin_vertex>',
     '#include <begin_vertex>\n panel=uv;stitch=fract(float(gl_InstanceID)*.618034);')
   s.fragmentShader='varying vec2 panel; varying float stitch; uniform sampler2D hydro;uniform float uClock,uRain;\n'+s.fragmentShader.replace('#include <color_fragment>',`
     #include <color_fragment>
     float x=panel.x, r=panel.y;
     float far=1.-smoothstep(.026,.114,fwidth(r));
     float seam=1.-smoothstep(.0,.023,min(x,1.-x));
     float edge=smoothstep(.978,.995,r);
     float stripe=step(.58,stitch)*(1.-smoothstep(.009,.013,abs(r-.908)));
     float w=clamp((.39*seam+.86*edge+.72*stripe)*far,0.,1.);
     diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.71,.84,.86),w);
     vec2 folds=vec2(x*.85,1.54*r)+stitch;
     vec4 weave=texture2D(hydro,folds*3.3);
     vec4 rivulet=texture2D(hydro,vec2(folds.x*1.9+.028*weave.g,folds.y*.115-uClock*.177));
     float trail=smoothstep(.61,.88,rivulet.r+.16*rivulet.b);
     vec2 drip=vec2(x*26.+.21*rivulet.r,r*7.-uClock*(1.26+stitch+1.37*trail)+stitch*17.);
     vec3 cell=texture2D(hydro,(floor(drip)+.5)*.183).rgb;
     vec2 drop=(fract(drip)-.5+vec2(.43,.27)*(cell.xy-.5))*vec2(1.36,.69);
     float bead=length(drop);
     float water=(1.-smoothstep(.0,.067+.105*cell.g,bead))*smoothstep(.22,.66,cell.r)*far*r*uRain;
     float rib=exp(-32.*abs(x-.047))+.6*exp(-27.*abs(.953-x));
     diffuseColor.rgb*=.941+.115*weave.r-.13*trail*r-.078*rib;
     diffuseColor.rgb+=vec3(.37,.49,.60)*water*(.65+2.*drop.y);
     diffuseColor.rgb+=vec3(.016,.022,.030)*uRain;
   `).replace('#include <normal_fragment_maps>',`
      #include <normal_fragment_maps>
      normal=normalize(normal+vec3((rivulet.rg-.5)*.067*far+drop*water*2.9,.0));
   `)
 }
 return m
}

// Independent runoff from the eight rib tips. The initial position is
// transformed by the current grip, but gravity always acts in world space.
export function eaves(plane:T.Plane,air:Climate){
 const data:number[]=[],indices:number[]=[],ids:number[]=[]
 for(let j=0;j<16;j++){
   const tip=j%8,phi=tip*sector
   const point=skin(phi,1,0)
   for(let v=0;v<4;v++){
      data.push(...point)
      ids.push(v%2-.5,Math.floor(v/2)-.5,j,tip)
   }
   const p=j*4
   indices.push(p,p+1,p+2,p+1,p+3,p+2)
 }
 const geo=new T.BufferGeometry()
 geo.setAttribute('position',new T.Float32BufferAttribute(data,3))
 geo.setAttribute('phase',new T.Float32BufferAttribute(ids,4));geo.setIndex(indices)
 const mat=new T.ShaderMaterial({uniforms:air.u,clippingPlanes:[plane],clipping:true,transparent:true,depthWrite:false,
   vertexShader:`
     #include <clipping_planes_pars_vertex>
     attribute vec4 phase;
     uniform float uClock,uRain,uNight;
     varying float a;
     varying vec2 q;
     void main(){
       float n=float(gl_InstanceID)*.713+phase.z*.31417;
       float f=fract(sin(17.13*n+.1)*354.35);
       float time=uClock*(1.16+f*.85+uRain*.69)+n;
       float keep=fract(7.612*floor(time)+f*18.73);
       float age=fract(time)*.469;
       vec4 start=modelMatrix*instanceMatrix*vec4(position,1.);
       vec3 radial=normalize((modelMatrix*instanceMatrix*vec4(position.x,0.,position.z,0.)).xyz);
       start.xyz+=radial*(.013+age*(.14+.21*keep));
       start.x+=age*age*.54;
       start.y-=.013+age*(.19+age*4.905);
       vec4 mvPosition=viewMatrix*start;
       q=phase.xy*2.;
       mvPosition.xy+=phase.xy*vec2(.0064+.0032*f,.012+.13*age);
       gl_Position=projectionMatrix*mvPosition;
       a=(1.-smoothstep(.13,.46,age))*step(keep,.22+.5*uRain)*(.24+.53*f)*(1.-.35*uNight);
       #include <clipping_planes_vertex>
     }`,
   fragmentShader:`
    #include <clipping_planes_pars_fragment>
    varying float a;
    varying vec2 q;
    void main(){
      #include <clipping_planes_fragment>
      gl_FragColor=vec4(.68,.81,.95,a*(1.-smoothstep(.02,1.,dot(q,q))));
      #include <colorspace_fragment>
    }`})
 return {geo,mat}
}

// A single instanced rib assembly. The eight stays terminate on their ribs,
// the crown sits over the shaft, and the runner is directly below the crown.
export function ribFrame(){
 const pos:number[]=[],idx:number[]=[]
 const dir=new T.Vector3(),u=new T.Vector3(),v=new T.Vector3()
 function beam(a:readonly number[],b:readonly number[],r:number,sides=4){
    dir.set(b[0]-a[0],b[1]-a[1],b[2]-a[2]).normalize()
    u.set(0,Math.abs(dir.y)<.95?1:0,Math.abs(dir.y)<.95?0:1).cross(dir).normalize()
    v.crossVectors(dir,u)
    const start=pos.length/3
    for(const q of [a,b])for(let k=0;k<sides;k++){
       const x=r*Math.cos(k*2*Math.PI/sides),z=r*Math.sin(k*2*Math.PI/sides)
       pos.push(q[0]+u.x*x+v.x*z,q[1]+u.y*x+v.y*z,q[2]+u.z*x+v.z*z)
    }
    for(let i=0;i<sides;i++){
       const a=start+i,b=start+(i+1)%sides
       idx.push(a,b,a+sides,a+sides,b,b+sides)
    }
 }
 const under=(a:number,f:number)=>{
   const p=skin(a,f,0)
   return [p[0],p[1]-.012,p[2]]
 }
 for(let i=0;i<segments;i++){
   const a=i*sector
   for(let j=0;j<5;j++)beam(under(a,j*.2),under(a,(j+1)*.2),.0045)
   beam([0,.876,0],under(a,.4),.005)
   const end=under(a,1)
   beam(end,[end[0]*1.022,end[1]-.011,end[2]*1.022],.009)
 }
 beam([0,.084,0],[0,1.279,0],.0107,8)
 beam([0,.809,0],[0,.911,0],.022,8)
 beam([0,1.23,0],[0,1.316,0],.0195,8)
 const g=new T.BufferGeometry()
 g.setAttribute('position',new T.Float32BufferAttribute(pos,3))
 g.setIndex(idx);g.computeVertexNormals()
 return g
}

export function grip(){
 const pts=[new T.Vector3(0,.115,0),new T.Vector3(0,0,0),new T.Vector3(0,-.079,0)]
 for(let k=1;k<=9;k++){
    const t=k*Math.PI/9
    pts.push(new T.Vector3(.054*(1-Math.cos(t)),-.079-.054*Math.sin(t),0))
 }
 pts.push(new T.Vector3(.108,-.047,0))
 return new T.TubeGeometry(new T.CatmullRomCurve3(pts),16,.015,7,false)
}

const swatches=['#15689e','#aa303c','#183b68','#ed992e','#394b60','#138773','#eadfd0','#345476','#424c74','#8052a5','#df5c37','#28354a']
export function rainGear(id:number,staff:boolean){
 return {matrix:new T.Matrix4(),shade:staff?'#e99022':swatches[id%swatches.length],size:staff?1.084:.908+(id%7)*.032,staff}
}
type Gear=ReturnType<typeof rainGear>
const palm=new T.Matrix4(),angles=new T.Euler()
export function hold(gear:Gear,joint:T.Matrix4,angle:number,cycle:number,time:number,rate:number,phase:number){
 // Transform from the articulated hand, undo the forearm angle to keep the
 // shaft upright and add a small, wind-correlated roll around the grip.
 const lean=(gear.staff?.267:.139)+.021*rate+.045*Math.sin(2.21*time+phase)+.016*Math.cos(cycle)
 const sway=-.052+.021*Math.sin(cycle+.7)+.023*Math.sin(1.65*time+phase)
 if(gear.staff)palm.makeRotationZ(-angle).setPosition(.144,-.563,.005)
 else palm.makeRotationZ(-angle).setPosition(.016,-.268,-.007)
 gear.matrix.multiplyMatrices(joint,palm)
 gear.matrix.multiply(palm.makeRotationFromEuler(angles.set(sway,.063*Math.sin(time*.93+phase),lean)))
}
