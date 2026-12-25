import * as T from 'three'
import type {Climate} from './atmosphere'
import type {Reflections} from './surfaces'

// Cross sections of a stamped body in metres. The rolling tyres clear two
// real recesses, and the shoulder of the metal curves under the windows.
export function coachwork(){
  const xyz:number[]=[],indices:number[]=[]
  const x=[-2.225,-2.194,-2.114,-1.924,-1.78,-.94,-.55,-.02,.48,1.06,1.923,2.074,2.181,2.218]
  for(const axle of [-1.425,1.483])for(let n=0;n<=16;n++)x.push(axle+.365*Math.cos(n*Math.PI/16))
  x.sort((a,b)=>a-b)
  let count=0
  for(let i=0;i<x.length;i++){
    const along=x[i]
    const d=Math.min(Math.abs(along-1.483),Math.abs(along+1.425))
    const arch=Math.sqrt(Math.max(0,.365**2-d**2))
    const nose=T.MathUtils.smoothstep(Math.abs(along),1.97,2.24)
    const bottom=.472+arch*1.095
    const top=1.16-.047*nose-.076*T.MathUtils.smoothstep(along,.96,2.21)
    const w=.916-.094*nose+.021*arch
    const section=[
      [bottom-.01,-w+.064],[bottom+.014,-w+.012],[bottom+.048,-w],[.962,-w-.001],
      [top-.072,-w+.012],[top-.035,-w+.043],[top-.008,-w+.112],[top+.018,-.48],
      [top+.029,0],[top+.018,.48],[top-.008,w-.112],[top-.035,w-.043],[top-.072,w-.012],
      [.962,w+.001],[bottom+.048,w],[bottom+.014,w-.012],[bottom-.01,w-.064]
    ]
    count=section.length
    for(const [y,z] of section)xyz.push(along,y,z)
    if(i>0)for(let j=0;j<count;j++){
       const a=(i-1)*count+j,b=(i-1)*count+(j+1)%count
       indices.push(a,b,a+count,b,b+count,a+count)
    }
  }
  for(let i=1;i<count-1;i++){
    const tail=(x.length-1)*count
    indices.push(0,i+1,i,tail,tail+i,tail+i+1)
  }
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.Float32BufferAttribute(xyz,3))
  g.setIndex(indices);g.computeVertexNormals()
  return g
}

export function enamel(plane:T.Plane,weather:Climate,cube?:Reflections,glass=false){
 const m=new T.MeshPhongMaterial({clippingPlanes:[plane],specular:glass?0x516376:0x73797a,shininess:glass?120:78})
 m.customProgramCacheKey=()=>glass?'coach-glazing':'clearcoat'
 m.onBeforeCompile=s=>{
   const {uRain,uNight,uSkyTop,uSkyBase,skyNoise,hydro}=weather.u
   Object.assign(s.uniforms,{uRain,uNight,uSkyTop,uSkyBase,skyNoise,hydro,streetCube:cube?.sky??{value:null}})
   s.vertexShader='varying float busPanel,deck; varying vec3 panel,toPassenger;\n'+s.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\n panel=position;busPanel=step(6.,length(instanceMatrix[0].xyz)); deck=step(2.6,instanceMatrix[3].y); vec3 rel=normalize(cameraPosition-instanceMatrix[3].xyz); toPassenger=vec3(dot(normalize(instanceMatrix[0].xyz),rel),rel.y,dot(normalize(instanceMatrix[2].xyz),rel));')
   s.fragmentShader=`
     uniform samplerCube streetCube;
     uniform sampler2D skyNoise,hydro;
     varying float busPanel,deck;
     varying vec3 toPassenger;
     uniform vec3 uSkyTop,uSkyBase;
     uniform float uRain,uNight;
     varying vec3 panel;
   `+s.fragmentShader.replace('#include <opaque_fragment>',`
      vec3 surf=inverseTransformDirection(normal,viewMatrix);
      vec3 dir=inverseTransformDirection(normalize(vViewPosition),viewMatrix);
      vec3 ray=reflect(-dir,surf);
      float upg=abs(surf.y);
      vec2 panelUv=vec2(panel.x+panel.z*.46,panel.y);
      vec3 beads=texture2D(hydro,panelUv*vec2(1.18+.76*busPanel,1.14)).rgb;
      ray.xy+=.006*(beads.rg-.5)*uRain;
      vec3 reflected=textureCube(streetCube,ray).rgb;
      vec3 sky=mix(uSkyBase,uSkyTop,smoothstep(.0,1.,ray.y));
      reflected=mix(reflected,sky,.18+.24*smoothstep(-.025,.63,ray.y));
      float fres=pow(1.-abs(dot(dir,surf)),3.);
      float rainGlints=texture2D(skyNoise,panel.xz*.371+panel.yy*.48).r;
      float coat=${glass?'(.39+.465*fres)':'(.141+.46*fres)'}+.042*uRain;
      float edgeSky=smoothstep(-.34,.33,ray.y);
      reflected*=mix(vec3(.46,.55,.62),vec3(1.1,1.15,1.18),edgeSky);
      outgoingLight=mix(outgoingLight,reflected,clamp(coat,.0,.96));
      outgoingLight+=vec3(.092,.109,.139)*pow(max(0.,1.-abs(ray.y-.21)),27.)*(.23+.72*fres);
      float wash=smoothstep(.46,.74,beads.g*.62+.36*beads.b);
      outgoingLight*=1.-.09*wash*(1.-upg);
      outgoingLight+=uRain*smoothstep(.91,.99,rainGlints)*(.126+.089*fres)*sky;
      ${glass?`
        if(busPanel>.5){
          // Three depths behind the laminated glass. Different parallax
          // for the far windows, seated travellers and the handrails.
          float side=1.-smoothstep(.46,.498,abs(panel.x));
          float windowX=panel.x*11.045;
          vec2 slope=toPassenger.xy/max(.36,abs(toPassenger.z));
          vec2 farRow=vec2(windowX,panel.y*1.1)-slope*2.06;
          vec2 nearRow=vec2(windowX,panel.y*1.1)-slope*.32;
          vec2 railRow=vec2(windowX,panel.y*1.1)-slope*.157;
          vec3 inner=mix(vec3(.021,.053,.081),vec3(.047,.06,.076),uNight);
          float panelFrame=smoothstep(.035,.058,abs(fract(farRow.x+.5)-.5));
          float farOpening=(1.-smoothstep(.38,.48,abs(farRow.y)))*panelFrame;
          inner=mix(inner,vec3(.095,.184,.222)*(1.-.89*uNight),farOpening);
          float downlight=exp(-32.*abs(farRow.y-.401));
          vec3 warm=mix(vec3(.95,.82,.61),vec3(.78,.89,.92),deck);
          inner+=warm*(.014+.47*uNight)*downlight;
          inner+=warm*(.021+.18*uNight)*smoothstep(-.39,.41,panel.y);
          float across=nearRow.x*1.18+deck*.323;
          float seat=fract(across)-.5;
          float pick=fract(sin(floor(across)*47.538+deck*76.19)*643.12);
          float seated=step(.22,pick)*step(abs(nearRow.x),4.81);
          vec2 head=vec2(seat-.046,nearRow.y+.132-pick*.14);
          float face=1.-smoothstep(.099,.126,length(head*vec2(.95,.89)));
          float body=1.-smoothstep(.22,.262,length((head+vec2(.047,.452))*vec2(1.,.66)));
          float seatBack=(1.-smoothstep(-.17,-.12,nearRow.y))*(1.-smoothstep(.074,.112,abs(seat+.244)));
          vec3 shape=mix(vec3(.014,.021,.029),vec3(.14,.079,.044),.67*face*(1.-smoothstep(-.031,.042,head.y-.66*head.x)));
          inner=mix(inner,shape,max(seated*max(face,body),seatBack));
          float pole=1.-smoothstep(.012,.024,abs(fract(railRow.x*.5+.491)-.5));
          float rail=1.-smoothstep(.012,.023,abs(railRow.y-.238));
          float hookX=fract(railRow.x*2.12)-.5;
          float hook=1.-smoothstep(.009,.023,abs(length(vec2(hookX*.48,railRow.y-.164))-.049));
          inner=mix(inner,vec3(.45,.27,.048)*(.57+.57*uNight),.84*max(max(rail,pole),hook*(1.-deck)));
          float blend=mix(.19,.63+.17*uNight,side)*(1.-.62*fres);
          outgoingLight=mix(outgoingLight,inner,blend);
          outgoingLight+=warm*(.017+.47*uNight)*exp(-51.*abs(panel.y-.389));
          outgoingLight*=.39+.61*(1.-smoothstep(.425,.486,abs(panel.y)));
        }else{
          float silhouette=1.-smoothstep(.088,.13,length((panel.xy-vec2(.137,-.026))*vec2(2.7,1.32)));
          float seat=(1.-smoothstep(-.21,-.092,panel.y))*(1.-smoothstep(.106,.147,abs(panel.x-.089)));
          outgoingLight=mix(outgoingLight,vec3(.014,.023,.031),(.23+.21*uNight)*max(seat,silhouette)*(1.-fres));
          outgoingLight*=.82+.19*pow(abs(panel.y)*1.8,2.);
        }
        float top=smoothstep(.31,.47,panel.y);
        float sill=1.-smoothstep(-.36,-.22,panel.y);
        outgoingLight*=1.-.17*top-.37*sill;
        outgoingLight+=vec3(.014,.026,.039)*(.38+uNight);
      `:''}
      #include <opaque_fragment>
   `)
 }
 return m
}

export function jacket(){
 const p:number[]=[],idx:number[]=[]
 const bands=[[-.53,.94,.88],[-.48,.99,.93],[-.39,.995,.94],[-.2,.92,.84],[.03,.885,.847],[.31,.945,.91],[.418,.91,.98],[.486,.86,1.0],[.528,.68,.84],[.584,.48,.37],[.59,0,0]]
 for(const [i,[y,rx,rz]] of bands.entries()){
   for(let j=0;j<14;j++){
     const v=j*2*Math.PI/14
     p.push(Math.cos(v)*rx,y,Math.sin(v)*rz)
     if(!i)continue
     const a=(i-1)*14+j,b=(i-1)*14+(j+1)%14
     idx.push(a,a+14,b,b,a+14,b+14)
   }
 }
 const g=new T.BufferGeometry()
 g.setAttribute('position',new T.Float32BufferAttribute(p,3))
 g.setIndex(idx);g.computeVertexNormals()
 return g
}
