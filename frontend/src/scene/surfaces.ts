import * as T from 'three'
import type {Climate} from './atmosphere'
import {Kit} from './kit'
import {carriageway} from './carriageway'

const world=`
  vec4 localVertex=vec4(transformed,1.);
  #ifdef USE_INSTANCING
     localVertex=instanceMatrix*localVertex;
  #endif
  pWorld=(modelMatrix*localVertex).xyz;`
type Standard=T.MeshLambertMaterial|T.MeshPhongMaterial|T.MeshStandardMaterial
function vary(material:Standard,inject:(shader:T.WebGLProgramParametersWithUniforms)=>void,name:string){
 material.customProgramCacheKey=()=>name
 material.onBeforeCompile=(s)=>{
   s.vertexShader='varying vec3 pWorld;\n'+s.vertexShader.replace('#include <project_vertex>',world+'\n#include <project_vertex>')
   s.fragmentShader='varying vec3 pWorld;\n'+s.fragmentShader
   inject(s)
 }
}
export function streetMaterials(k:Kit,air:Climate){
 k.material('tarmac',carriageway(air))
 k.material('paint',carriageway(air,true))
 const maps=air.surfaces
 const paving={value:maps.get('paving')},slope={value:maps.get('pavers')}
 const walkway=new T.MeshPhongMaterial({shininess:24,specular:0x323537})
 vary(walkway,s=>{
   Object.assign(s.uniforms,{paving,slope},air.u)
   s.fragmentShader='uniform sampler2D paving,slope,hydro,streetEcho;uniform mat4 streetProjection;uniform float uNight,uWet,echoOn;uniform vec3 uSkyBase;\n'+s.fragmentShader.replace('#include <color_fragment>',`
     #include <color_fragment>
     vec2 tile=pWorld.xz*.412;
     vec3 cement=texture2D(paving,tile).rgb;
     vec4 salt=texture2D(hydro,pWorld.xz*.019);
     float shade=dot(cement,vec3(.3,.5,.2));
     float wetWalk=uWet*smoothstep(.12,.62,salt.r+.12*salt.g);
     vec3 base=mix(cement,shade*vec3(1.1,1.09,1.035),.67);
     diffuseColor.rgb=base*(1.37+.48*salt.r)*(1.-.38*wetWalk);
   `).replace('#include <normal_fragment_maps>',`
     #include <normal_fragment_maps>
     vec2 relief=(texture2D(slope,tile).rg-.5)*(.49-.15*wetWalk);
     normal=normalize(normal+mat3(viewMatrix)*vec3(relief.x,0.,-relief.y));
   `).replace('#include <opaque_fragment>',`
     vec3 toEye=normalize(cameraPosition-pWorld);
     float grazing=pow(max(0.,1.-abs(toEye.y)),4.);
     if(wetWalk>.02){
       vec3 glint=uSkyBase*.45;
       if(echoOn>.5){
         vec4 skyAt=streetProjection*vec4(pWorld.x,.146,pWorld.z,1.);
         vec2 uv=skyAt.xy/skyAt.w+vec2(relief.x*.105,relief.y*.41)+vec2(.003,.021)*(salt.gb-.5);
         vec3 mirror=texture2D(streetEcho,clamp(uv,.002,.998)).rgb;
         glint=mix(glint,mirror,.81);
       }
       outgoingLight=mix(outgoingLight,glint,wetWalk*(.08+.31*grazing)*smoothstep(.085,.26,shade));
     }
     #include <opaque_fragment>`)
 },'harbour-block-paving')
 k.material('walk',walkway)
 const lawn=new T.MeshLambertMaterial()
 const grass={value:maps.get('grass')}
 vary(lawn,s=>{
   Object.assign(s.uniforms,{grass},air.u)
   s.fragmentShader='uniform sampler2D grass,hydro;uniform float uWet;\n'+s.fragmentShader.replace('#include <color_fragment>',`
     #include <color_fragment>
     vec3 mottle=texture2D(hydro,pWorld.xz*.024).rgb;
     vec3 turf=texture2D(grass,pWorld.xz*.207).rgb;
     float blade=smoothstep(.0,.145,turf.g-turf.r);
     float mottled=(.26+2.*turf.g)*(.59+.62*mottle.r+.24*mottle.g);
     diffuseColor.rgb=mix(diffuseColor.rgb*vec3(.77,.76,.56),vec3(.083,.204,.052),blade*.53)*mottled*(1.-.25*uWet);
   `)
 },'botanic-grass')
 k.material('turf',lawn)
 const concrete={value:maps.get('cement')},mineral={value:maps.get('aggregate')}
 const stone=new T.MeshPhongMaterial({shininess:24,specular:0x232728})
 vary(stone,s=>{
   Object.assign(s.uniforms,{concrete,mineral},air.u)
   s.fragmentShader='uniform sampler2D concrete,mineral,hydro;uniform float uWet,uNight;\n'+s.fragmentShader.replace('#include <normal_fragment_maps>',`
     #include <normal_fragment_maps>
     vec3 nw=inverseTransformDirection(normal,viewMatrix);
     vec2 proj=abs(nw.y)>.65?pWorld.xz:vec2(abs(nw.x)>.65?pWorld.z:pWorld.x,pWorld.y);
     vec2 uvStone=proj*vec2(.146,.18);
     vec2 relief=(texture2D(mineral,uvStone).rg-.5);
     float nearView=1.-smoothstep(43.,116.,distance(pWorld,cameraPosition));
     normal=normalize(normal+mat3(viewMatrix)*(abs(nw.y)>.65?vec3(relief.x,0.,relief.y):vec3(relief.x,relief.y,relief.x))*.38*nearView);
   `).replace('#include <opaque_fragment>',`
     vec3 grains=texture2D(concrete,uvStone).rgb;
     float patina=texture2D(hydro,proj*vec2(.117,.029)).g;
     float streak=smoothstep(.44,.73,patina);
     float foot=1.-smoothstep(.0,2.24,pWorld.y);
     outgoingLight*=.71+1.22*grains.g+.135*patina-.086*streak-.058*foot;
     outgoingLight*=1.-uWet*(.14+.08*streak+.09*foot);
     outgoingLight+=uNight*vec3(.032,.017,.007)*foot*diffuseColor.rgb;
     #include <opaque_fragment>`)
 },'granite-and-cast-stone')
 k.material('std',stone)
 const lamps=new T.MeshLambertMaterial({emissive:0xffbb6a})
 lamps.onBeforeCompile=s=>{
   s.uniforms.uNight=air.u.uNight
   s.fragmentShader='uniform float uNight;\n'+s.fragmentShader.replace('#include <opaque_fragment>',`
     outgoingLight=diffuseColor.rgb*(1.05+3.8*uNight);
     #include <opaque_fragment>`)
 }
 k.material('lamps',lamps)
}

export type Reflections=ReturnType<typeof windowReflections>
export function windowReflections(){
 const cube=new T.WebGLCubeRenderTarget(320,{generateMipmaps:true,minFilter:T.LinearMipmapLinearFilter})
 const capture=new T.CubeCamera(.55,4900,cube)
 capture.position.set(0,22,28)
 const sky={value:null as T.CubeTexture|null}
 let ready=false
 return {sky,
   invalidate(){ready=false},
   update(r:T.WebGLRenderer,scene:T.Scene){
     if(ready)return
     sky.value=null
     capture.update(r,scene)
     sky.value=cube.texture
     ready=true
   },
   dispose(){cube.dispose()}
 }
}

export function glazing(material:T.MeshPhongMaterial,air:Climate,cube:Reflections,nx:number,ny:number,office:boolean){
  const facadeSkin={value:air.surfaces.get(office?'office':'housing')}
  const inside={value:air.surfaces.get('rooms')}
  vary(material,s=>{
    s.uniforms.uDistrict=cube.sky
    s.uniforms.rooms=inside
    s.uniforms.facadeSkin=facadeSkin
    s.uniforms.uRain=air.u.uRain
    s.vertexShader='varying vec2 floorOffset;\n'+s.vertexShader.replace('#include <begin_vertex>',`
      #include <begin_vertex>
      floorOffset=floor(instanceMatrix[3].xz*3.72);
    `)
    s.uniforms.uNight=air.u.uNight
    s.uniforms.grit=air.u.skyNoise
    s.uniforms.panes={value:new T.Vector3(nx,ny,office?1:0)}
    s.fragmentShader='varying vec2 floorOffset;uniform sampler2D rooms,facadeSkin;uniform float uRain;uniform samplerCube uDistrict;uniform vec3 panes;uniform float uNight;uniform sampler2D grit;\n'+s.fragmentShader
    s.fragmentShader=s.fragmentShader.replace('#include <opaque_fragment>',`
      vec2 uv=vMapUv*panes.xy;
      vec2 id=floor(uv);
      vec2 pane=fract(uv);
      vec4 random=texture2D(grit,(id+floorOffset+vec2(18.5,92.5))/256.);
      float height=pWorld.y;
      vec3 viewDir=normalize(pWorld-cameraPosition);
      vec3 norm=inverseTransformDirection(normal,viewMatrix);
      vec3 reflected=reflect(viewDir,norm);
      float fresnel=pow(1.-abs(dot(-viewDir,norm)),3.);
      reflected.xz+=(random.rg-.5)*.009+sin(pane.xy*6.283)*.0022;
      vec3 reflections=textureCube(uDistrict,reflected).rgb;
      vec2 corner=mix(vec2(.124,.225),vec2(.018,.035),panes.z);
      vec2 inner=abs(pane-mix(vec2(.509,.535),vec2(.5),panes.z));
      vec2 dist=vec2(.5)-corner-inner;
      float glass=smoothstep(-.014,.012,min(dist.x,dist.y));
      float frame=(1.-smoothstep(.013,.03,abs(pane.x-.50)))*(1.-panes.z);
      // Trace a ray from this pane to the back or side of the room.
      // The atlas is sampled in the room projection. Blinds and mullions
      // remain on the front plane and reflections follow the camera.
      float nearFace=abs(dot(viewDir,norm));
      vec2 glassCentre=mix(vec2(.509,.535),vec2(.5),panes.z);
      vec2 roomPos=clamp((pane-glassCentre)/(.5-corner),-.999,.999);
      vec2 drift=vec2(viewDir.x*norm.z-viewDir.z*norm.x,viewDir.y);
      drift*=vec2(.86,1.13);
      vec2 hit=(sign(drift)-roomPos)/(drift+vec2(.00001));
      float rayLength=min(min(abs(hit.x),abs(hit.y)),1.32/max(.002,nearFace));
      float depth=clamp(nearFace*rayLength/1.32,.0,1.);
      vec2 uvRoom=(roomPos+drift*rayLength)*(.476-.153*depth)+.5;
      float idx=floor(random.b*15.96);
      vec2 cell=vec2(mod(idx,4.),floor(idx*.25));
      vec2 tile=(cell+clamp(uvRoom,vec2(.032),vec2(.968)))*.25;
      vec3 room=textureGrad(rooms,tile,dFdx(uv)*.17,dFdy(uv)*.17).rgb;
      float windowBorder=min(dist.x,dist.y);
      float reveal=smoothstep(.0,.09,windowBorder)*.43+.57;
      float lit=step(.59-.155*panes.z,random.x);
      vec3 roomTone=mix(vec3(1.,.67,.42),vec3(.72,.887,1.07),smoothstep(.31,.67,random.g));
      float energy=(.49+.77*random.a)*lit;
      vec3 interior=room*(.24+.14*random.g)*(1.-.84*uNight);
      interior+=mix(vec3(.004,.017,.029),vec3(.023,.056,.076),random.y)*(.72-.61*uNight);
      interior+=roomTone*(room*1.48+vec3(.063,.047,.035))*energy*(.21+uNight*1.84);
      float shade=mix(1.,.42,step(random.r*.8+.17,pane.y)*step(.52,random.b));
      float slats=.5+.5*cos(113.*pane.y);
      float thin=1.-smoothstep(.018,.067,fwidth(uv.y));
      interior=interior*shade+vec3(.077,.085,.096)*(1.-shade)*(.54+slats*thin*.66);
      float dust=texture2D(grit,pWorld.xy*.043+pWorld.zy*.006).g;
      vec3 colorGlass=mix(interior*reveal,reflections*vec3(.68,.89,1.025),
         clamp((.41+fresnel*.56+panes.z*.12+.082*uRain)*(1.-.46*uNight),.1,.94));
      float glare=exp(-87.*abs(windowBorder-.012))*thin;
      colorGlass+=.039*glare*mix(vec3(.59,.75,.92),roomTone,uNight*lit);
      // Keep the air conditioners, concrete streaks, window gaskets and
      // desk lamps fixed to the building while the view into the room moves.
      vec2 gridSize=mix(vec2(6.,9.),vec2(8.),panes.z);
      vec2 plateUV=(uv+mod(floorOffset,gridSize))/gridSize;
      vec3 plate=texture2D(facadeSkin,plateUV).rgb;
      float value=dot(plate,vec3(.26,.62,.12));
      float daylight=1.-.92*uNight;
      vec3 diffuseWall=outgoingLight*.87;
      vec3 paint=plate*(.47+.83*diffuseWall)*mix(vec3(1.),vec3(.75,.9,1.05),.32+random.g*.16);
      vec3 exterior=mix(diffuseWall,paint*daylight,mix(.73,.31,panes.z));
      colorGlass*=mix(.62+1.33*value,.63+2.21*value,panes.z)*(1.-uNight*.04)+.15*uNight;
      vec3 face=mix(exterior,colorGlass,glass*(1.-frame)*.96);
      float wallWeight=mix(.41,.27,panes.z)*(.9-.68*uNight)*(1.-.68*fresnel);
      outgoingLight=mix(face,plate*vec3(.93,1.,1.04)*(.74+.63*diffuseWall)*daylight,wallWeight);
      outgoingLight=mix(outgoingLight,diffuseWall,step(.72,abs(norm.y)));
      outgoingLight*=.943+dust*.11;
      outgoingLight*=.74+.26*smoothstep(2.,31.,height);
      #include <opaque_fragment>
    `)
  },'window-glass')
}