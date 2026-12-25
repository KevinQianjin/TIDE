import * as T from 'three'
import {cleanup} from './kit'
import {lossAt,conduits,hydraulicSection,type StormLayer} from '../storm'

// An enlarged local section of one outflow pipe. z+ points downstream.
// The geometry uses inner radius 1. Only the normalised segment depth and
// discharge come from the solver. The collar is a capacity dial, not debris.
const tube=2.15
const vertex=/* glsl */`
varying vec3 p;
varying vec3 v;
void main(){
  p=position;
  v=cameraPosition-p;
  gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
}`
const common=/* glsl */`
varying vec3 p;
varying vec3 v;
uniform float time,level,scan,wet,phase,lost,flowing;
const float tau=6.28318530718;
float line(float n,float thickness){
  return 1.-smoothstep(thickness,thickness+max(fwidth(n),.001),abs(n));
}
float grid(float x,float width){
  float a=max(fwidth(x),.00001);
  return (1.-smoothstep(width,width+a,abs(fract(x+.5)-.5)))*(1.-smoothstep(.27,.75,a));
}
float hash(vec2 x){
  vec3 p3=fract(vec3(x.xyx)*vec3(.1031,.103,.0973));
  p3+=dot(p3,p3.yzx+19.19);
  return fract((p3.x+p3.y)*p3.z);
}
float noise(vec2 x){
  vec2 f=fract(x);f=f*f*(3.-2.*f);
  vec2 i=floor(x);
  return mix(mix(hash(i),hash(i+vec2(1.,0.)),f.x),mix(hash(i+vec2(0.,1.)),hash(i+1.),f.x),f.y);
}
float laser(float z){
  float d=abs(z-scan);
  return exp(-d*14.)*.34+line(z-scan,.0055);
}
vec3 cyan=vec3(.07,.84,1.);
vec3 mint=vec3(.16,1.,.82);
vec3 edge=vec3(.42,.9,1.);
vec3 tint=vec3(.005,.13,.28);
vec3 amber=vec3(1.,.28,.058);
float angle(vec2 xy){return atan(xy.x,xy.y)/tau;}
`

export type SectionSample={level:number;lost:number;speed:number;wet:boolean}
export function sampleSection(storm:StormLayer):SectionSample{
  const {frame,event,focus}=storm
  const value=frame.items[focus],e=conduits[focus]
  const level=2*value.ratio-1
  const {area}=hydraulicSection(e.diameter,value.ratio,e.slope)
  const speed=area>1.e-6?value.flow/area:0
  return {level,lost:lossAt(event,focus)/100,speed,wet:value.stored>1.e-6}
}

export class SectionScan {
  private renderer:T.WebGLRenderer
  private scene=new T.Scene()
  private cam=new T.PerspectiveCamera(27,1,.1,50)
  private hover=false
  private width=0
  private height=0
  private t=0
  private rate=0
  private motion=true
  private last=0
  private dirty=true
  private frame=0
  private a=.945
  private b=.285
  private yaw=this.a
  private pitch=this.b
  private dx=0
  private dy=0
  private ratio=1
  private u={
    time:{value:0},level:{value:1},scan:{value:1},phase:{value:0},flowing:{value:0},lost:{value:.75},wet:{value:1},
  }
  constructor(private canvas:HTMLCanvasElement){
    const r=this.renderer=new T.WebGLRenderer({canvas,alpha:true,antialias:true,powerPreference:'high-performance'})
    r.setPixelRatio(Math.min(1.7,window.devicePixelRatio||1))
    r.setClearColor(0x001128,0)
    const u=this.u
    const add=(g:T.BufferGeometry,m:T.Material,order=0)=>{
      const obj=new T.Mesh(g,m);obj.renderOrder=order;this.scene.add(obj);return obj
    }
    const cylinder=(radius:number,length=2*tube,segments=144)=>{
      const g=new T.CylinderGeometry(radius,radius,length,segments,1,true)
      return g.rotateX(Math.PI/2)
    }
    const shader=(body:string,opts:T.ShaderMaterialParameters={})=>new T.ShaderMaterial({
      vertexShader:vertex,uniforms:u,depthWrite:false,transparent:true,side:T.DoubleSide,
      fragmentShader:common+'\nvoid main(){\n'+body+'\n#include <colorspace_fragment>\n}',...opts,
    })
    // Concrete and steel visible on the far side, scanning mesh on the near side.
    add(cylinder(1.023),shader(`
      float a=angle(p.xy);
      vec2 uv=vec2(a*8.,p.z);
      float layer=noise(uv*5.)*.2+noise(uv*31.)*.24+hash(floor(uv*320.))*.14;
      float grout=line(abs(p.z)-.89,.018);
      float bright=pow(abs(dot(normalize(v),normalize(vec3(p.xy,0.)))),.5);
      float light=laser(p.z);
      vec3 col=(vec3(.032,.09,.142)+vec3(.14,.19,.2)*layer)*(.31+.69*bright);
      col*=1.-.69*grout;
      col+=tint*(grid(a*40.,.011)+grid(p.z*6.,.006));
      col+=mint*light*.76+cyan*exp(-6.*abs(p.z+2.1))*.13;
      col+=cyan*line(p.y-level,.008)*wet;
      gl_FragColor=vec4(col,1.);
    `,{side:T.BackSide,transparent:false,depthWrite:true}))
    add(cylinder(1.065),shader(`
      float a=angle(p.xy);
      float fres=1.-abs(dot(normalize(vec3(p.xy,0.)),normalize(v)));
      float boundary=grid(a*24.,.01)*.35+grid(p.z*4.,.005)*.32;
      float light=laser(p.z);
      float alpha=clamp(.025+boundary*.34+pow(fres,3.)*.62+light*.7,0.,1.);
      gl_FragColor=vec4(mix(vec3(.045,.43,.68),mint,light),alpha);
    `,{side:T.FrontSide}),6)
    const metal=new T.MeshPhongMaterial({color:0x246081,specular:0xc1eaff,shininess:45})
    const dark=new T.MeshPhongMaterial({color:0x0d233b,specular:0x74cee6,shininess:24})
    const bolt=new T.MeshPhongMaterial({color:0x97b8c8,specular:0xadc8d9,shininess:55})
    const led=new T.MeshBasicMaterial({color:0x66edff})
    const torus=(radius:number,thick:number,z:number,m:T.Material)=>add(new T.TorusGeometry(radius,thick,10,140),m).position.z=z
    // Gaskets, double flange, fasteners, and a calibrated 100-part inner scale.
    for(const s of [-1,1]){
      const z=tube*s
      const ring=(lo:number,hi:number,k:number,m:T.Material)=>{
        const g=new T.RingGeometry(lo,hi,128)
        if(s<0)g.rotateY(Math.PI)
        add(g,m).position.z=z+k*s
      }
      ring(.998,1.162,.005,metal);ring(1.017,1.094,.012,dark)
      torus(1.016,.008,z+.023*s,led)
      torus(1.155,.021,z,metal)
      torus(1.109,.069,z-.055*s,dark)
      torus(1.164,.009,z-.105*s,led)
      torus(1.107,.038,z-.14*s,metal)
      const g=new T.CylinderGeometry(.027,.028,.034,6).rotateX(Math.PI/2)
      const nuts=new T.InstancedMesh(g,bolt,24)
      for(let n=0;n<24;n++){
        const a=Math.PI*n/12
        nuts.setMatrixAt(n,new T.Matrix4().makeRotationZ(a).setPosition(Math.cos(a)*1.122,Math.sin(a)*1.122,z+s*.017))
      }
      this.scene.add(nuts)
    }
    const disc=(r:number,z:number)=>new T.CircleGeometry(r,144).translate(0,0,z)
    const bezel=(lo:number,hi:number,z:number)=>new T.RingGeometry(lo,hi,192).translate(0,0,z)
    add(bezel(1.035,1.085,tube+.026),shader(`
       float t=angle(p.xy)+.5;
       float stepLength=step(.5,grid(t*10.,.005))*.018+.021;
       float a=grid(t*100.,.054)*step(length(p.xy),1.035+stepLength);
       gl_FragColor=vec4(edge,a*.85);
    `),8)
    add(bezel(1.226,1.295,tube+.045),shader(`
       float t=fract(angle(p.xy)+1.);
       float band=grid(t*100.,.022);
       float sweep=1.-smoothstep(0.,.12,fract(time*.14-t));
       vec3 c=t<lost?amber:cyan;
       gl_FragColor=vec4(c*(.73+.45*sweep),(.95-band*.78)*(t<lost?1.:.45));
    `),9)
    for(const z of [-1.27,-.42,.42,1.27]){
      torus(1.092,.007,z,new T.MeshBasicMaterial({color:0x31bcd4,transparent:true,opacity:.32,depthWrite:false}))
    }
    // Submerged skin and streamlines. Computation uses kinematic routing and a
    // shared depth per reach. The surrounding rim visualises nominal loss only.
    add(cylinder(.999),shader(`
      if(wet<.5||p.y>level)discard;
      float a=angle(p.xy);
      float r=dot(normalize(v),normalize(vec3(p.xy,0.)));
      float glint=noise(vec2(a*65.,p.z*2.-phase*2.));
      float deep=.29+.67*clamp(1.-.5*(level-p.y),0.,1.);
      vec3 col=mix(vec3(.003,.065,.18),vec3(.005,.44,.69),glint*deep);
      float light=laser(p.z);
      col+=edge*(.76*light+.52*pow(1.-abs(r),4.));
      col+=cyan*line(p.y-level,.016);
      float vline=grid(a*19.,.012)*smoothstep(.41,.99,fract(p.z*.68-phase*.68+floor(a*19.+.5)*.418));
      col+=mint*vline*.8;
      gl_FragColor=vec4(col,.34+.18*glint+.42*light+.15*vline);
    `),2)
    add(disc(.999,tube+.002),shader(`
      if(wet<.5||p.y>level)discard;
      float vertical=clamp((p.y+1.)*.5,0.,1.);
      float wave=noise(p.xy*4.+vec2(phase*.36,.3));
      float g=grid(p.y*5.,.008)+grid(p.x*5.,.008);
      vec3 col=mix(vec3(.004,.053,.128),vec3(.006,.43,.62),vertical)*(.67+wave*.46);
      col+=mint*(line(level-p.y,.012)+.09*g+.72*line(length(p.xy)-.99,.007));
      gl_FragColor=vec4(col,.64);
    `),7)

    const surface=new T.Mesh(new T.PlaneGeometry(2,2*tube,100,100).rotateX(-Math.PI/2),
      shader(`
        if(wet<.5||level>.997||dot(p.xy,p.xy)>1.)discard;
        float x=p.x*4.;
        float z=(p.z-phase)*3.;
        float n=noise(vec2(x,z))+.35*noise(vec2(x*8.,z*4.));
        float lineA=grid(sin(x*.94+time*.75)*.36+p.z*2.-phase*2.+n*1.51,.003);
        vec3 normal=normalize(cross(dFdx(p),dFdy(p)));
        float gloss=pow(1.-abs(dot(normalize(v),normal)),3.);
        float streak=pow(noise(vec2(p.x*18.,(p.z-phase)*5.)),6.);
        vec3 c=mix(vec3(.003,.17,.37),vec3(.015,.76,.88),n*.71);
        c+=edge*(.15*lineA+.75*laser(p.z)+.92*streak+.63*gloss);
        c+=mint*.35*smoothstep(.92,.999,length(p.xy));
        gl_FragColor=vec4(c,.89);
      `,{vertexShader:vertex.replace('p=position;',`p=position;
        float a=p.z-phase;
        float d=max(0.,1.-level*level-p.x*p.x);
        float wave=sin(a*12.+1.3*sin(5.*p.x+time))+.64*sin(p.x*16.-a*8.);
        wave+=.42*sin(29.*p.x+3.1*time+27.*a)*cos(p.x*11.-13.*a);
        p.y=level+.014*wave*d;
      `).replace('varying vec3 v;','varying vec3 v; uniform float level,phase,time;')}))
    surface.renderOrder=4;surface.frustumCulled=false;this.scene.add(surface)
    add(disc(1.068,0),shader(`
       float r=length(p.xy);
       float g=grid(p.x*6.,.02)+grid(p.y*6.,.02);
       float k=.026+.115*g+line(r-1.,.012)+line(r-1.055,.005);
       if(wet>.5&&p.y<level)k+=.08;
       gl_FragColor=vec4(mint,k);
    `,{vertexShader:vertex.replace('p=position;','p=position;p.z=scan;').replace('varying vec3 v;','varying vec3 v;uniform float scan;'),blending:T.AdditiveBlending}),5)
    // A stable seeded particle distribution. Each trace is culled at the waterline.
    const paths:number[]=[]
    for(let i=0;i<210;i++){
       const radius=.94*Math.sqrt((i+.5)/210),angle=2.399963*i
       const x=Math.sin(angle)*radius,y=Math.cos(angle)*radius,z=((i*.29455)%1)*4.1
       paths.push(x,y,z,x,y,z)
    }
    const g=new T.BufferGeometry()
    g.setAttribute('position',new T.Float32BufferAttribute(paths,3))
    const mat=shader(`
       if(wet<.5||p.y>level||flowing<.5)discard;
       gl_FragColor=vec4(.53,.98,1.,.83);
    `,{vertexShader:vertex.replace('p=position;',`p=position;
       float k=1.+.37*(1.-length(p.xy));
       p.z=mod(p.z+phase*k,4.1)-2.10+float(gl_VertexID%2)*.14;
    `).replace('varying vec3 v;','varying vec3 v;uniform float phase;'),blending:T.AdditiveBlending})
    const paths3d=new T.LineSegments(g,mat)
    paths3d.renderOrder=3;paths3d.frustumCulled=false;this.scene.add(paths3d)
    const lamp=new T.DirectionalLight(0xd5ecff,2.4)
    lamp.position.set(4,7,4)
    const rim=new T.DirectionalLight(0x36d8ff,1.8)
    rim.position.set(-4,1,-3)
    this.scene.add(lamp,rim,new T.HemisphereLight(0xbad4fc,0x1c4669,1.6))
    this.frame=requestAnimationFrame(this.animate)
  }
  set(storm:StormLayer,motion:boolean,estimatedLoss?:number){
    const current=sampleSection(storm)
    this.motion=motion
    this.u.level.value=current.level
    this.u.lost.value=estimatedLoss===undefined?current.lost:Math.max(0,Math.min(1,estimatedLoss/100))
    this.u.wet.value=Number(current.wet)
    this.rate=Math.min(3.5,current.speed*2/conduits[storm.focus].diameter)
    this.u.flowing.value=Number(current.speed>.00001)
    this.dirty=true
  }
  aim(front:boolean){
    this.a=front?0:.945
    this.b=front?0:.285
    this.dirty=true
  }
  grab(x:number,y:number){this.hover=true;this.dx=x;this.dy=y}
  move(x:number,y:number){
    if(!this.hover)return
    this.a=T.MathUtils.clamp(this.a+(this.dx-x)*.007,-1.55,1.55)
    this.b=T.MathUtils.clamp(this.b+(y-this.dy)*.005,-.75,.76)
    this.dx=x;this.dy=y;this.dirty=true
  }
  release(){this.hover=false}
  private animate=(now:number)=>{
    this.frame=requestAnimationFrame(this.animate)
    const {clientWidth:w,clientHeight:h}=this.canvas
    if(!w||!h||document.hidden)return
    if(this.width!==w||this.height!==h){
      this.width=w;this.height=h;this.ratio=w/h
      this.renderer.setSize(w,h,false)
      this.cam.aspect=this.ratio
      this.cam.updateProjectionMatrix()
      this.dirty=true
    }
    if(!this.dirty&&(!this.motion||now-this.last<16))return
    const dt=this.last?Math.min((now-this.last)/1000,.1):.016
    this.last=now
    this.dirty=false
    if(this.motion){
      this.t+=dt
      this.u.phase.value+=dt*this.rate
    }
    this.u.time.value=this.t
    this.u.scan.value=Math.sin(this.t*1.02)*tube*.977
    this.yaw=T.MathUtils.lerp(this.yaw,this.a,this.motion?1-Math.exp(-dt*9):1)
    this.pitch=T.MathUtils.lerp(this.pitch,this.b,this.motion?1-Math.exp(-dt*9):1)
    const x=Math.abs(Math.sin(this.yaw)),z=Math.cos(this.yaw)
    const up=Math.abs(Math.sin(this.pitch))
    // Fit the bounding cylinder in both portrait and landscape. Use the actual
    // projection of the end rims, including their distance to the camera.
    const tan=Math.tan(this.cam.fov*Math.PI/360)
    const f=2.36*z+1.31*x
    const horizontal=(2.18*x+1.31*z)/this.ratio
    const vertical=1.31+2.18*up*z
    const dist=f+Math.max(horizontal,vertical)*(x>.3?1.015:1.05)/tan
    this.cam.position.setFromSphericalCoords(dist,Math.PI*.5-this.pitch,this.yaw)
    this.cam.lookAt(0,0,0)
    this.renderer.render(this.scene,this.cam)
  }
  dispose(){
    cancelAnimationFrame(this.frame)
    cleanup(this.scene)
    this.renderer.dispose()
    this.renderer.forceContextLoss()
  }
}