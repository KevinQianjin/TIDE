import * as T from 'three'
import type {Climate} from './atmosphere'

// Survey coordinates run straight through white paint, tire paths and water.
// Textures are dimensioned in metres, not stretched across each marking.
export function carriageway(air:Climate,paint=false){
 const m=new T.MeshPhongMaterial({
   specular:0x31363d,shininess:26,polygonOffset:paint,
   polygonOffsetFactor:paint?-1:0,polygonOffsetUnits:paint?-2:0
 })
 const stone=air.surfaces
 const maps={baseRoad:{value:stone.get('asphalt')},bitumen:{value:stone.get('fine')},
   aggregate:{value:stone.get('normal')},roughnessMapRoad:{value:stone.get('rough')}}
 m.customProgramCacheKey=()=>paint?'worn-lines':'bitumen'
 m.onBeforeCompile=s=>{
   Object.assign(s.uniforms,air.u,maps)
   s.vertexShader='varying vec3 roadAt;\n'+s.vertexShader.replace('#include <project_vertex>',`
     vec4 sitePosition=vec4(transformed,1.);
     #ifdef USE_INSTANCING
       sitePosition=instanceMatrix*sitePosition;
     #endif
     roadAt=(modelMatrix*sitePosition).xyz;
     #include <project_vertex>
   `)
   s.fragmentShader=`
     ${paint?'#define ROAD_PAINT':''}
     varying vec3 roadAt;
     uniform sampler2D baseRoad,bitumen,aggregate,roughnessMapRoad,hydro,streetEcho,skyNoise;
     uniform mat4 streetProjection;
     uniform float uNight,uRain,uWet,uClock,echoOn;
     uniform vec3 uSkyBase,uHaze,uSun,uSunDir;
     vec3 strike(vec2 at,float t){
       vec4 key=texture2D(skyNoise,(floor(at)+.5)/256.);
       vec2 p=fract(at)-.5+(key.xy-.5)*.31;
       float age=fract(t*(1.92+key.x*.9)+key.z);
       float len=length(p);
       float q=(len-age*.302);
       float band=sin(92.*q)*exp(-37.*abs(q));
       float amp=step(key.w,.86*uRain)*(1.-smoothstep(.0,.99,age));
       return vec3(p*band*amp*3.4,amp*band);
     }
   `+s.fragmentShader
   s.fragmentShader=s.fragmentShader.replace('#include <color_fragment>',`
     #include <color_fragment>
     vec2 road=roadAt.xz;
     vec2 coord=road*.19;
     vec2 avenue=abs(mod(road+vec2(70.,32.),vec2(70.,64.))-vec2(35.,32.));
     float lane=min(avenue.x,avenue.y);
     float kerb=smoothstep(5.43,7.18,lane);
     float distEye=length(cameraPosition-roadAt);
     float detailed=1.-smoothstep(34.,107.,distEye);
     vec4 cover=texture2D(hydro,road*.037);
     vec4 sampleA=texture2D(hydro,road*.147);
     vec4 coarse=texture2D(baseRoad,coord);
     vec3 gravel=texture2D(bitumen,road*mat2(.428,-.21,.21,.428)).rgb;
     vec2 normalSlope=texture2D(aggregate,coord).rg-.50;
     float roughRoad=texture2D(roughnessMapRoad,coord).r;
     float darken=1.-smoothstep(.015,.086,coarse.g);
     float scar=darken*smoothstep(.21,.73,cover.r);
     float tracks=1.-smoothstep(.085,.50,abs(abs(lane-2.74)-.764+.105*(cover.g-.51)));
     float tone=dot(coarse.rgb,vec3(.31,.57,.12));
     vec3 pigment=mix(gravel*vec3(.84,.99,1.18),vec3(tone)*vec3(.84,.93,1.02),.42+.42*cover.g);
     pigment*=.96+.37*(cover.r-.5)-.21*tracks-.28*scar-.32*kerb;
     vec3 skyLight=normalize(cameraPosition-roadAt);
     float basin=smoothstep(-.38,.71,.62*sin(road.x*.273+road.y*.62)+.38*cos(road.x*.89-road.y*.323));
     float patchiness=.33*cover.g+.35*basin+.28*sampleA.r+.42*(.73-roughRoad);
     float pool=smoothstep(.28,.69,patchiness+.25*kerb+.056*tracks);
     float film=uWet*(.35+.65*pool);
     #ifdef ROAD_PAINT
       float chip=clamp(.26+2.1*darken-.46*cover.r+.21*tracks+.27*(roughRoad-.67),0.,1.);
       float shoulder=smoothstep(.39,.52,max(abs(vRoadUv.x-.5),abs(vRoadUv.y-.5)));
       float gap=smoothstep(.24,.76,chip+shoulder*.39+sampleA.b*.21)*detailed;
       pigment=mix(diffuseColor.rgb*(.53+.83*tone+.20*sampleA.g-.13*tracks),pigment,gap);
       if(roadAt.y>.50)pigment=diffuseColor.rgb*.83;
     #endif
     diffuseColor.rgb=pigment*(1.-film*.49);
   `)
   s.vertexShader='varying vec2 vRoadUv;\n'+s.vertexShader.replace('roadAt=(modelMatrix','vRoadUv=uv;\n roadAt=(modelMatrix')
   s.fragmentShader='varying vec2 vRoadUv;\n'+s.fragmentShader
   s.fragmentShader=s.fragmentShader.replace('#include <normal_fragment_maps>',`
     #include <normal_fragment_maps>
     float angleSmooth=1.-smoothstep(.0,.28,skyLight.y);
     vec2 perturb=normalSlope*(1.07-film*.64)*detailed;
     normal=normalize(normal+mat3(viewMatrix)*vec3(perturb.x,0.,-perturb.y));
   `)
   s.fragmentShader=s.fragmentShader.replace('#include <opaque_fragment>',`
     vec2 local=vec2(mod(road.x+1.+12.,24.)-12.,avenue.y-6.49);
     vec2 vLocal=vec2(avenue.x-6.52,mod(road.y+5.+12.,24.)-12.);
     float poolX=exp(-.049*dot(local,local)),poolY=exp(-.055*dot(vLocal,vLocal));
     outgoingLight+=uNight*(vec3(.33,.179,.071)*(poolX+poolY+.02*pool))*(.45+tone*3.7);
     if(uWet>.003&&roadAt.y<.51){
       float nearRain=1.-smoothstep(10.,34.,distEye);
       vec3 impact=vec3(0.);
       if(uRain>.01&&nearRain>.01){
         impact=(strike(road*3.38,uClock)+strike(road.yx*2.12+34.,uClock*.82).yxz)*nearRain;
       }
       vec2 micro=normalSlope*(.375+.67*(1.-film));
       micro+=.079*(sampleA.rg-.5)+.043*(cover.rg-.5)+.31*impact.xy;
       vec3 n=normalize(vec3(micro.x*.44,1.,micro.y*.44));
       float facing=clamp(dot(n,skyLight),0.,1.);
       float f=.028+.91*pow(1.-facing,4.4);
       vec3 reflection=mix(uHaze,uSkyBase,.47)*(.38+.18*pool);
       if(echoOn>.5){
          vec4 screen=streetProjection*vec4(roadAt,1.);
          vec2 uv=screen.xy/max(screen.w,.0001);
          vec2 dx=micro*vec2(.034,.105)*(.43+roughRoad*.84);
          dx*=.48+.84*detailed;
          vec2 e=uv+dx;
          vec2 mask=smoothstep(vec2(.0),vec2(.032),min(e,1.-e));
          vec3 echo=texture2D(streetEcho,clamp(e,.001,.999)).rgb;
          vec2 blur=(.001+.0031*(1.-pool))*vec2(1.1,1.62);
          echo=mix(echo,.5*(texture2D(streetEcho,clamp(e+blur,.001,.999)).rgb+texture2D(streetEcho,clamp(e-blur,.001,.999)).rgb),.61-.51*pool);
          reflection=mix(reflection,echo,mask.x*mask.y);
       }
       float mirror=(.23+f*.71)*film*(1.-smoothstep(95.,223.,distEye));
       #ifdef ROAD_PAINT
         mirror=mix(mirror*.53,mirror,pool*.57);
       #endif
       outgoingLight=mix(outgoingLight,reflection*vec3(.86,.928,.99),mirror);
       outgoingLight+=uSun*pow(clamp(dot(reflect(-skyLight,n),uSunDir),.0,1.),86.)*film*.67;
       outgoingLight+=impact.z*(.036+.071*pool)*vec3(.62,.78,.95)*(.79-.46*uNight);
     }
     #include <opaque_fragment>
   `)
 }
 return m
}
