import {splinters} from './waterJets'
import * as T from 'three'
import {inlets,type StormLayer} from '../storm'
import {mobilePump} from './response'
import {streetWater} from './streetWater'
import {generator} from './kit'
import type {Climate} from './atmosphere'

// Point spray is driven by manhole flux. The separate continuous sheet below
// it samples the routed surface grid only in the autonomous scenario.
export function streetWeather(air:Climate,city:T.Group){
 const root=new T.Group()
 root.name='Street weather and storm inlets'
 const sheet=streetWater(air)
 const pump=mobilePump(air)
 root.add(sheet.root,pump.group)
 const rng=generator(4621)
 const dropGeo=new T.BufferGeometry()
 const coords:number[]=[]
 for(let i=0;i<11200;i++){
   const x=rng(),y=rng(),z=rng()
   coords.push(x,y,z,x,y,z)
 }
 dropGeo.setAttribute('position',new T.Float32BufferAttribute(coords,3))
 const rain=new T.LineSegments(dropGeo,new T.ShaderMaterial({
    transparent:true,depthWrite:false,uniforms:air.u,
    vertexShader:`
    uniform float uClock,uRain,uNight;
    varying float opacity;
    void main(){
      float high=smoothstep(12.,120.,cameraPosition.y);
      float span=mix(39.,270.,high);
      vec3 size=vec3(span,span*.64,span);
      vec3 offset=vec3(1.6,-10.6,.85);
      float seed=fract(position.y*135.128+position.z*4.23);
      vec3 at=position*size+offset*uClock*(.78+.32*seed);
      vec3 rel=mod(at-cameraPosition+size*.5,size)-size*.5;
      vec3 point=cameraPosition+rel;
      float distance=length(rel);
      float k=1.-smoothstep(.27,.485,distance/span);
      k*=smoothstep(.47,1.54,distance)*(1.-smoothstep(uRain*.76,uRain*.76+.1,fract(173.62*position.x)));
      float head=mod(float(gl_VertexID),2.);
      float len=(.007+.015*seed)*(1.+high*4.);
      point+=offset*head*len;
      if(point.y<.23&&abs(point.x)<153.&&abs(point.z)<110.)k=0.;
      opacity=(.18+.52*seed)*k*(.24+.76*head)*(.5+.19*uRain+.13*uNight);
      gl_Position=projectionMatrix*viewMatrix*vec4(point,1.);
    }`,
    fragmentShader:`
     varying float opacity;
     void main(){
       gl_FragColor=vec4(.58,.76,.89,opacity);
       #include <colorspace_fragment>
     }`
 }))
 rain.frustumCulled=false;rain.renderOrder=48;root.add(rain)
 const caps=new T.Group()
 root.add(caps)
 const stations=inlets.slice(0,12).map(n=>{
   const group=new T.Group()
   group.position.set(n.x,.186,n.z)
   caps.add(group)
   const flow={value:0},selected={value:0}
   const halo=new T.Mesh(new T.PlaneGeometry(6.6,6.6).rotateX(-Math.PI/2),new T.ShaderMaterial({
     transparent:true,depthWrite:false,uniforms:{...air.u,spill:flow,selected},
     vertexShader:`
      varying vec2 p;
      void main(){p=position.xz;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}
     `,
     fragmentShader:`
      uniform float uClock,spill,selected;
      varying vec2 p;
      float stripe(float d,float w){return 1.-smoothstep(w,w+max(.001,fwidth(d)),abs(d));}
      void main(){
        float dist=length(p);
        float theta=atan(p.y,p.x);
        vec3 c=mix(vec3(.025,.86,1.),vec3(1.,.14,.03),step(.00001,spill));
        float arcs=smoothstep(.18,.21,fract(theta*1.90986+.036*uClock));
        float ring=stripe(dist-.994,.01)+stripe(dist-1.101,.045)*arcs;
        float pulse=fract(uClock*.68);
        float outward=stripe(dist-1.25-pulse*1.6,.018)*(1.-pulse);
        float water=0.;
        float alpha=0.;
        if(spill>.00001){
          float wave=fract((dist-uClock*1.76+sin(theta*5.+uClock)*.08+sin(theta*13.)*.031)*2.6);
          float band=stripe(wave-.5,.015);
          water=(.032+.24*band)*(1.-smoothstep(.91,2.3,dist));
          alpha+=water;
        }
        float tracker=selected;
        alpha+=tracker*clamp(.86*ring+.66*outward,0.,1.);
        vec3 color=mix(c,vec3(.46,.85,1.),step(.025,water)*step(ring,.4));
        gl_FragColor=vec4(color,alpha);
        #include <colorspace_fragment>
      }
     `
   }))
   halo.renderOrder=14;group.add(halo)
   // Deform a polar surface with a rolling edge at the lip. Its footprint
   // stays local to the inspection point. No area is inferred from volume.
   const capGeo=new T.RingGeometry(.001,1,96,30).rotateX(-Math.PI/2)
   const volume=new T.Mesh(capGeo,new T.ShaderMaterial({
     transparent:true,depthWrite:false,side:T.DoubleSide,uniforms:{...air.u,spill:flow},
     vertexShader:`
       uniform float uClock,spill;
       varying vec3 p,v;
       varying float radial;
       void main(){
         float t=uClock;
         float a=atan(position.z,position.x);
         float strength=sqrt(min(1.,1.93*spill));
         float r=length(position.xz);
         float cap=sin(r*17.-4.3*t+.54*sin(5.*a-t))*sin(13.*a+t*4.);
         cap+=.76*sin(a*19.-r*24.+t*5.6)+.47*sin(7.*a+t*5.+r*8.);
         float height=(1.-smoothstep(.52,1.,r))*(.133+.087*sin(3.5*r)+.086*cap*smoothstep(.19,.53,r));
         height+=.076*sin(r*6.28-1.3)*sin(r*6.28-1.3);
         p=position*(.56+strength*.43);
         p.y=(.029+height)*strength*(1.-smoothstep(.87,1.,r));
         vec4 world=modelMatrix*vec4(p,1.);
         v=normalize(cameraPosition-world.xyz);
         radial=r;
         gl_Position=projectionMatrix*viewMatrix*world;
       }`,
     fragmentShader:`
       uniform sampler2D skyNoise,hydro;
       uniform float uClock,uNight;
       varying vec3 p,v;
       varying float radial;
       void main(){
         vec3 n=normalize(cross(dFdx(p),dFdy(p)));
         vec4 bubble=texture2D(hydro,p.xz*1.2-uClock*.17);
         vec4 foam=texture2D(hydro,p.xz*.58+uClock*.076+vec2(.13,.20)*bubble.rg);
         float bright=pow(clamp(1.-abs(dot(v,n)),.0,1.),.81);
         float froth=smoothstep(.49,.92,foam.r*.83+bubble.b*.21+foam.g*.19+.34*p.y);
         vec3 c=mix(vec3(.032,.067,.081),vec3(.54,.69,.72),.13*foam.r+.63*bright);
         c=mix(c,vec3(.86,.912,.93),froth);
         gl_FragColor=vec4(c*(.85-.54*uNight),.88*(1.-smoothstep(.51,1.,radial)));
         #include <colorspace_fragment>
       }`
   }))
   volume.renderOrder=15;group.add(volume)
   const jet=splinters(air,'shaft',flow,1448+n.id*33)
   group.add(jet)
   return {group,flow,selected,jet,volume}
 })
 // A second planar mirror, centred on road height. Exclude the receiver and
 // everything below it via an oblique near plane, so the target never sees itself.
 const echo=new T.WebGLRenderTarget(2,2,{depthBuffer:true,minFilter:T.LinearFilter})
 const lens=new T.PerspectiveCamera(),dims=new T.Vector2()
 const at=new T.Vector3(),dir=new T.Vector3(),up=new T.Vector3(0,1,0)
 const mirrorPlane=new T.Plane(),clip=new T.Vector4(),q=new T.Vector4()
 const road=city.getObjectByName('cube:tarmac')!
 const u=air.u
 const project=new T.Matrix4().set(.5,0,0,.5,0,.5,0,.5,0,0,.5,.5,0,0,0,1)
 let last=-2,wasDetail=false
 const set=(storm:StormLayer|undefined)=>{
    rain.visible=u.uRain.value>0
    caps.visible=!!storm?.surface
    const field=storm?.surface?storm.analysis?.field:undefined
    sheet.set(field)
    pump.set(storm)
    if(caps.visible&&storm){
      for(const [i,s] of stations.entries()){
        s.flow.value=storm.frame.items[i].spill
        const node=inlets[i]
        const level=field?.sample(node.x,node.z)??0
        s.group.position.y=field?Math.max(.184,.154+level):.186
        s.selected.value=Number(storm.focus===i)
        s.volume.visible=s.jet.visible=s.flow.value>.000001
        s.group.visible=s.jet.visible||s.selected.value===1
      }
    }
    root.visible=rain.visible||caps.visible
 }
 const reflect=(r:T.WebGLRenderer,scene:T.Scene,cam:T.PerspectiveCamera,active:boolean,refresh:boolean,quality:number,detail=false)=>{
    u.streetEcho.value=null
    u.echoOn.value=0
    if(!active||!road||(!detail&&!u.uWet.value)||cam.position.y>165)return
    const t=u.uClock.value
    if(!refresh&&detail===wasDetail&&t>=last&&t-last<(detail?.084:.06)){u.streetEcho.value=echo.texture;u.echoOn.value=1;return}
    last=t;wasDetail=detail
    r.getDrawingBufferSize(dims)
    const scale=Math.min(.58*quality,1280/dims.x)
    echo.setSize(Math.max(1,Math.floor(scale*dims.x)),Math.max(1,Math.floor(scale*dims.y)))
    lens.copy(cam,false)
    lens.position.y=.292-cam.position.y
    cam.getWorldDirection(dir).reflect(up)
    lens.up.set(0,1,0).applyQuaternion(cam.quaternion).reflect(up)
    lens.lookAt(at.copy(lens.position).add(dir));lens.updateMatrixWorld()
    const p=lens.projectionMatrix.elements
    mirrorPlane.set(up,-.254).applyMatrix4(lens.matrixWorldInverse)
    clip.set(mirrorPlane.normal.x,mirrorPlane.normal.y,mirrorPlane.normal.z,mirrorPlane.constant)
    q.set((Math.sign(clip.x)+p[8])/p[0],(Math.sign(clip.y)+p[9])/p[5],-1,(1+p[10])/p[14])
    const f=clip.dot(q)
    if(Math.abs(f)<.001)return
    clip.multiplyScalar(2/f)
    p[2]=clip.x;p[6]=clip.y;p[10]=clip.z+1;p[14]=clip.w
    lens.projectionMatrixInverse.copy(lens.projectionMatrix).invert()
    u.streetProjection.value.copy(project).multiply(lens.projectionMatrix).multiply(lens.matrixWorldInverse)
    const old=r.getRenderTarget(),vis=root.visible,hasRoad=road.visible
    root.visible=false;road.visible=false
    try{
      r.setRenderTarget(echo)
      r.render(scene,lens)
    }finally{
      r.setRenderTarget(old)
      root.visible=vis;road.visible=hasRoad
    }
    u.streetEcho.value=echo.texture;u.echoOn.value=1
 }
 return {root,set,reflect,dispose(){echo.dispose();sheet.dispose()}}
}
