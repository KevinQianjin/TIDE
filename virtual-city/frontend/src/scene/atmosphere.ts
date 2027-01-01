import * as T from 'three'
import {generator} from './kit'

import {surfaceLibrary} from './materials'
import {turbulence} from './hydroNoise'
import {sunlight} from './solar'
export function noiseTile(){
 const rand=generator(5091),w=256
 const a=new Uint8Array(w*w*4)
 for(let i=0;i<a.length;i++)a[i]=Math.floor(rand()*256)
 const tex=new T.DataTexture(a,w,w,T.RGBAFormat)
 tex.wrapS=tex.wrapT=T.RepeatWrapping
 tex.magFilter=T.LinearFilter
 tex.minFilter=T.LinearMipmapLinearFilter
 tex.generateMipmaps=true
 tex.needsUpdate=true
 return tex
}
export type Climate=ReturnType<typeof atmosphere>
export function atmosphere(){
 const surfaces=surfaceLibrary()
 const u={
   uRain:{value:0},uWet:{value:0},streetEcho:{value:null as T.Texture|null},streetProjection:{value:new T.Matrix4()},echoOn:{value:0},
   hydro:{value:turbulence()},skyNoise:{value:noiseTile()},uSkyTop:{value:new T.Color()},uSkyBase:{value:new T.Color()},uHaze:{value:new T.Color()},
   uWater:{value:new T.Color()},uSunDir:{value:new T.Vector3()},uSun:{value:new T.Color()},uNight:{value:0},uClock:{value:0},uFog:{value:.001}
 }
 const fog=new T.FogExp2(0xbdd5de,.00084)
 const sun=new T.DirectionalLight(0xffffff,2)
 const fill=new T.HemisphereLight(0xffffff,0xa7a8b5,1.8)
 const dome=new T.Mesh(new T.SphereGeometry(4600,38,20),new T.ShaderMaterial({
   side:T.BackSide,depthWrite:false,fog:false,uniforms:u,
   vertexShader:`varying vec3 ray;
   void main(){
     ray=position;
     vec4 positionClip=projectionMatrix*viewMatrix*vec4(position+cameraPosition,1.);
     gl_Position=positionClip.xyww;
   }`,
   fragmentShader:`
   varying vec3 ray;
   uniform vec3 uSkyBase,uSkyTop,uHaze,uSunDir,uSun;
   uniform float uClock,uNight,uRain;
   uniform sampler2D skyNoise,hydro;
   float field(vec2 q){
     // Two wind scales and a warped high-frequency edge. Use mip levels for
     // grazing views to suppress subpixel cloud shimmer at the horizon.
     vec4 base=texture2D(hydro,q);
     vec4 curl=texture2D(hydro,q*3.27+.26*base.rg);
     return .73*base.r+.30*curl.g-.11*abs(base.g-.51);
   }
   void main(){
     vec3 v=normalize(ray);
     float c=clamp(dot(v,uSunDir),0.,1.);
     float y=max(.0,v.y),day=1.-uNight;
     float wet=sqrt(uRain);
     float haze=exp(-3.68*y);
     float horizontal=smoothstep(-.032,.056,v.y);
     vec3 zenith=uSkyTop*vec3(.84,.94,1.);
     vec3 sky=mix(zenith,uSkyBase,pow(haze,1.39));
     sky+=uSun*(.13+.31*day)*pow(c,6.)*(1.-wet*.86);
     float cover=0.;
     if(v.y>-.03){
        vec2 wind=vec2(uClock*.0018,-uClock*.00091);
        vec2 q=v.xz/(y+.13)*vec2(.162,.254)+vec2(.394,.586)+wind;
        vec2 light=uSunDir.xz*.069;
        float deck=field(q);
        float billow=field(q*2.28+.42*wind+.05*deck);
        float shape=deck*.67+billow*.33;
        float body=smoothstep(.448-.164*wet,.663-.15*wet,shape);
        float lit=clamp(.58+3.42*(deck-field(q+light))+.58*(billow-.52),.0,1.);
        float edge=pow(max(.0,4.*body*(1.-body)),1.5);
        vec3 shadow=mix(uHaze*vec3(.67,.82,.97),uSkyTop*vec3(.88,.91,1.),.42);
        vec3 highlight=mix(uSun*1.26+uHaze*.38,uHaze*(1.19-.34*wet),wet);
        vec3 cloud=mix(shadow,highlight,lit*.74+.21*smoothstep(.42,.72,billow));
        cloud*=.19+.81*day;
        vec2 wisps=q*vec2(.42,.94)+wind*.31;
        float thin=smoothstep(.495,.69,field(wisps))*.18*day;
        sky=mix(sky,uHaze*1.34,thin);
        sky=mix(sky,mix(uHaze,uSkyTop,.25+.51*y)*(.77+.23*lit),wet*.96);
        sky+=uSun*(.39*pow(c,22.)+.76*pow(c,184.)+.96*pow(c,1780.))*(1.-.94*wet);
        float disk=smoothstep(.999904,.999989,c);
        sky+=mix(uSun*11.4,vec3(1.68,1.98,2.28),uNight)*disk*(1.-wet);
        cover=body*smoothstep(.0,.125,y);
        sky=mix(sky,cloud,cover*(.81+.15*wet));
        sky+=edge*pow(c,16.)*uSun*.55*(1.-wet);
        vec2 stars=v.xz/(.80+y)*179.;
        vec4 seed=texture2D(skyNoise,(floor(stars)+.5)/256.);
        float point=(1.-smoothstep(.0,.128,length(fract(stars)-.5))) * step(.982,seed.x);
        sky+=mix(vec3(.56,.71,1.),vec3(1.,.88,.73),seed.a)*point*uNight*smoothstep(.08,.61,y)*(.29+.46*seed.y)*(1.-cover)*(1.-wet);
     }
     sky=mix(uHaze,sky,horizontal);
     gl_FragColor=vec4(sky,1.);
     #include <colorspace_fragment>
   }`
 }))
 dome.frustumCulled=false
 dome.renderOrder=64
 dome.name='Atmospheric scattering and cloud cover'
 let baseFog=.00084
 function range(distance:number,plan:boolean){
   // A portrait layout and the blueprint lens both use a long focal distance.
   // Keep the perceived atmospheric depth proportional to the district.
   const density=baseFog*Math.min(1,(plan?155:350)/Math.max(1,distance))
   u.uFog.value=density;fog.density=density
 }
 function mode(minutes:number,rain=0,wet=0){
   u.uRain.value=rain;u.uWet.value=wet
   const v=sunlight(minutes)
   u.uSkyTop.value.copy(v.zenith);u.uSkyBase.value.copy(v.horizon);u.uHaze.value.copy(v.mist)
   u.uWater.value.copy(v.water);u.uSunDir.value.copy(v.sun)
   u.uSun.value.copy(v.sunColor);u.uNight.value=v.stars;u.uFog.value=v.fog
   fog.color.copy(u.uHaze.value);fog.density=v.fog;baseFog=v.fog
   sun.position.copy(u.uSunDir.value).multiplyScalar(349)
   sun.color.copy(u.uSun.value);sun.intensity=v.intensity
   fill.color.copy(v.secondary);fill.intensity=v.ambient+v.stars*.135
   fill.groundColor.set('#a9988d').lerp(new T.Color('#888697'),v.stars)
   if(rain>0){
     const influence=Math.sqrt(rain)
     const grey=new T.Color('#8f9fac').lerp(new T.Color('#20314b'),v.stars)
     u.uHaze.value.lerp(grey,influence*.89)
     u.uSkyTop.value.lerp(grey,influence*.68)
     u.uWater.value.lerp(grey,influence*.29)
     u.uSun.value.multiplyScalar(1-.68*influence)
     sun.intensity*=1-.74*influence
     fill.intensity*=1-.18*influence
     fill.color.lerp(grey,influence*.24)
     baseFog+=.00148*influence
     fog.color.copy(u.uHaze.value)
   }
 }
 mode(610)
 function releaseNoise(){u.skyNoise.value.dispose();u.hydro.value.dispose()}
 return {sun,fill,fog,dome,u,surfaces,mode,range,
   release(){surfaces.release();releaseNoise()},
   dispose(){surfaces.dispose();releaseNoise()}
 }
}
