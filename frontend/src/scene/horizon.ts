import * as T from 'three'
import {lightTrim} from './landmarks'
import type {Climate} from './atmosphere'
import {Kit, generator, paint, pick, type Point} from './kit'

function landform(x:number,z:number){
 const d=Math.hypot(x,z),a=Math.atan2(z,x)
 const ridge=1450+185*Math.sin(a*5)+218*Math.cos(a*3-2)
 const bump=(scale:number)=>Math.sin(x*scale+Math.sin(z*scale*.56))*Math.cos(z*scale*.96)
 const crags=Math.abs(bump(.0047))*155+Math.abs(bump(.012))*65+32*bump(.019)+13*bump(.054)+4*bump(.112)
 const rim=1.0+Math.sin(a*7)*.18+Math.cos(a*4-.8)*.18
 const weight=Math.exp(-Math.pow((d-ridge)/618,2))
 return (150+crags)*weight*rim+48*Math.sin(a*4+1.1)+18*Math.sin(a*11)-40
}

function mountains(weather:Climate){
 const count=748,bands=96,vertices=[],index=[],tints=[]
 const t=new T.Color(),left=new T.Color('#224c3b'),right=new T.Color('#789349')
 for(let ring=0;ring<=bands;ring++){
  const distance=462+ring*23
  for(let i=0;i<=count;i++){
    const a=i/count*Math.PI*2-Math.PI
    const x=Math.cos(a)*distance,z=Math.sin(a)*distance
    let h=landform(x,z)
    const margin=664+80*Math.cos(a*3)
    h=.765*h*T.MathUtils.smoothstep(distance,margin,margin+288)-24*(1-T.MathUtils.smoothstep(distance,margin,margin+116))
    // Fractured ridge tops, fading to a low headland at the water.
    h+=T.MathUtils.smoothstep(h,12,138)*(4.2*Math.sin(x*.113+Math.sin(.11*z))+3.3*Math.sin(.182*z+.051*x))
    vertices.push(x,h,z)
    t.copy(left).lerp(right,.28+.16*Math.sin(z*.02)+.13*Math.sin(.118*x-.05*z)+h*.00075)
    if(h>210)t.lerp(new T.Color('#736b58'),T.MathUtils.smoothstep(h,196,378)*.48)
    tints.push(t.r,t.g,t.b)
    const j=ring*(count+1)+i
    if(i<count&&ring<bands)index.push(j,j+1,j+count+1,j+1,j+count+2,j+count+1)
  }
 }
 const mesh=new T.BufferGeometry()
 mesh.setAttribute('position',new T.Float32BufferAttribute(vertices,3))
 mesh.setAttribute('color',new T.Float32BufferAttribute(tints,3))
 mesh.setIndex(index);mesh.computeVertexNormals()
 const material=new T.ShaderMaterial({side:T.DoubleSide,vertexColors:true,
   uniforms:{...weather.u,bedrock:{value:weather.surfaces.get('ridge')}},
   vertexShader:`
    varying vec3 hill,face,pigment;
    void main(){hill=position;face=normal;pigment=color;gl_Position=projectionMatrix*modelViewMatrix*vec4(hill,1.);}
   `,
   fragmentShader:`
     varying vec3 hill,face,pigment;
     uniform float uClock,uNight,uRain,uFog;
     uniform sampler2D hydro,bedrock;
     uniform vec3 uHaze,uSun,uSunDir,uSkyBase;
     void main(){
       vec3 eye=cameraPosition-hill;
       float d=length(eye);
       vec3 n=normalize(face);
       vec2 p=hill.xz+hill.y*vec2(.32,.59);
       vec4 broad=texture2D(hydro,p/550.);
       vec4 rock=texture2D(hydro,p/110.);
       vec3 cliffs=texture2D(bedrock,p*vec2(.0048,.0038)+hill.y*.008).rgb;
       float cliff=smoothstep(.31,.76,(1.-abs(n.y))+.51*broad.g+.42*rock.r-.21);
       float growth=clamp(.71+.63*(rock.g-.52)+.69*(broad.r-.55),.19,1.3);
       vec3 vegetation=mix(pigment*vec3(.68,.79,.77),vec3(.028,.083,.069),broad.r)*growth;
       vec3 albedo=mix(vegetation,cliffs*vec3(.67,.73,.73),cliff*.69);
       float horizon=clamp(1.-hill.y/320.,.0,1.);
       float band=texture2D(hydro,p*.00063+vec2(uClock*.0007,0.)).g;
       float light=smoothstep(-.29,.97,dot(n,uSunDir))*(.52+.64*band);
       vec3 col=albedo*((.47+.63*light)*uSun+vec3(.17,.28,.34))*(1.-.73*uNight);
       float rim=pow(max(0.,dot(uSunDir,-normalize(eye))),6.);
       float fogScale=clamp(uFog,.00032,.00114);
       float mist=1.-exp(-max(.0,d-265.)*fogScale*(.42+.83*horizon+.33*sqrt(uRain)));
       float low=smoothstep(.25,.74,band+rock.g*.19)*horizon;
       vec3 blue=mix(uHaze*vec3(.52,.76,.95),uHaze,.31+.66*rim);
       vec3 air=mix(blue,uHaze,clamp(.42*low+.61*smoothstep(1220.,2110.,d)+.21*rim,.0,1.));
       col=mix(col,air,clamp(mist+.116*low+.081*rim,.0,.94));
       gl_FragColor=vec4(col,1.);
       #include <colorspace_fragment>
     }`})
 const result=new T.Mesh(mesh,material)
 result.name='Folded coastal ridges'
 return result
}

function facadeAtlas(){
 const rng=generator(2597)
 return paint(256,512,c=>{
  c.fillStyle='#d6e2e9';c.fillRect(0,0,256,512)
  for(let y=0;y<512;y+=13)for(let x=0;x<256;x+=13){
   c.fillStyle=pick(rng,['#667b93','#738da2','#6a829a','#8d99aa','#8095a4'])
   c.fillRect(x+1,y+1,11,9)
   c.fillStyle=rng()<.24?'#ffc880':'#879ab1';c.fillRect(x+2,y+2,8,3)
  }
  for(let x=32;x<256;x+=52){c.fillStyle='#c6d3d9';c.fillRect(x,0,3,512)}
 })
}
export function horizon(weather:Climate){
 const root=new T.Group()
 root.name='Victoria Reach · Outer islands'
 const city=new Kit(undefined,false)
 const rnd=generator(502),colors=['#cdc5bd','#bdcad4','#8dabbc','#b0bdc7','#d6cec2','#ecd1af']
 const cityMat=new T.MeshLambertMaterial({map:facadeAtlas()})
 cityMat.onBeforeCompile=(s)=>{
    Object.assign(s.uniforms,weather.u,{outskirts:{value:weather.surfaces.get('housing')}})
    s.vertexShader='varying vec3 localFace;varying float streetNumber;\n'+s.vertexShader.replace('#include <begin_vertex>',`
      #include <begin_vertex>
      vec3 dimensions=vec3(length(instanceMatrix[0].xyz),length(instanceMatrix[1].xyz),length(instanceMatrix[2].xyz));
      localFace=vec3(vMapUv*vec2(abs(normal.x)>.5?dimensions.z:dimensions.x,dimensions.y),abs(normal.y));
      streetNumber=fract(dot(instanceMatrix[3].xz,vec2(.1542,.2763)));
    `)
    s.fragmentShader='varying vec3 localFace;varying float streetNumber;uniform sampler2D outskirts,skyNoise;uniform float uNight,uRain;uniform vec3 uHaze;\n'+s.fragmentShader.replace('#include <opaque_fragment>',`
      vec3 cell=texture2D(map,vMapUv).rgb;
      vec2 windows=localFace.xy/vec2(3.46,3.14);
      vec3 wall=texture2D(outskirts,windows/vec2(6.,9.)).rgb;
      vec4 unit=texture2D(skyNoise,(floor(windows)+floor(streetNumber*136.)+.5)/256.);
      vec2 edge=abs(fract(windows)-.5);
      float mask=(1.-smoothstep(.244,.41,edge.x))*(1.-smoothstep(.171,.343,edge.y));
      float rare=smoothstep(.69+.18*streetNumber,.91,unit.g)*mask*(1.-localFace.z);
      vec3 lamp=mix(vec3(.52,.73,.99),vec3(1.,.617,.255),smoothstep(.17,.51,unit.a));
      outgoingLight*=mix(vec3(1.),.38+wall*1.9,.71*streetNumber);
      outgoingLight+=lamp*uNight*(.74*rare+.41*smoothstep(.051,.4,cell.r-cell.b));
      outgoingLight+=vec3(.064,.103,.16)*(.18+.51*streetNumber)*(1.-uNight);
      float trim=1.-smoothstep(.057,.236,abs(localFace.y-1.69));
      outgoingLight+=vec3(.62,.43,.275)*trim*uNight;
      #include <opaque_fragment>`).replace('#include <fog_fragment>',`
      float mist=1.-exp(-vFogDepth*min(.00221,fogDensity)*(.88+.16*uRain));
      gl_FragColor.rgb=mix(gl_FragColor.rgb,uHaze*vec3(.86,.94,1.),mist*.81);
    `)
 }
 city.material('skyline',cityMat)
 for(let i=0;i<285;i++){
    const a=i/285*Math.PI*2
    const coast=609+38*Math.cos(a*3.0)+28*Math.sin(a*7.0)
    const gap=Math.sin(a*3.0+1.6)>.79||Math.sin(a*8-.26)>.90
    if(gap&&i%4!==0)continue
    const x=Math.cos(a),z=Math.sin(a)
    city.box(x*(coast+67),-2,z*(coast+67),154,6,22,'#53606b',-a)
    city.box(x*(coast+11),1,z*(coast+11),23,3,23,'#c2bab0',-a)
    for(let j=0;j<3;j++){
     if(rnd()<.19)continue
     const dist=coast+21+j*43+rnd()*9
     const w=13+rnd()*12,d=16+rnd()*19
     const tall=Math.pow(.5+.5*Math.cos(a*3.87-.6),7)
     const h=10+(34+tall*89+Math.pow(.5+.5*Math.sin(a*5.3+3),4)*85)*Math.pow(rnd(),1.41)+(j===2?12:0)
     const xx=x*dist,zz=z*dist,r=-a+rnd()*.16
     city.box(xx,h*.5,zz,w,h+4,d,pick(rnd,colors),r,'skyline')
     if(h>64){
       city.box(xx,h+4,zz,w*.82,7,d*.8,'#b3beca',r)
       if(h>104){
         city.box(xx,h+13,zz,w*.66,14,d*.63,'#90a5b2',r,'skyline')
         city.box(xx,h+21,zz,w*.63,2,d*.59,'#d7dbda',r)
       }
       if(rnd()>.6)city.cyl(xx,h+13,zz,.36,14,'#748798')
     }
    }
 }
 root.add(mountains(weather),city.finish(),crossing(weather))
 return root
}

function crossing(weather:Climate){
 const k=new Kit(undefined,false)
 k.material('skybulb',lightTrim(weather))
 const deck='#83969f',frame='#bec8c4',cable='#cad3d6',red='#ca624c'
 const length=882,h=22
 const rod=k.beam.bind(k)
 for(let i=0;i<2;i++){
   const z=i?7:-7
   k.box(0,h,z,length,2.2,13,deck)
   for(const side of [-1,1])k.box(0,h+1.7,z+side*6.3,length,1,.33,frame)
   k.box(0,h+1.74,z+6.54,length,.49,.14,'#fff2bc',0,'skybulb')
   for(let x=-427;x<430;x+=18){
      k.cyl(x,h+4.3,z,.12,6,deck)
      k.box(x,h+7.33,z,1.3,.51,1.5,'#ffcf86',0,'skybulb')
   }
 }
 for(const x of [-132,132]){
   k.box(x,0,0,19,14,49,'#90979a')
   for(let z of [-14.5,14.5]){
     rod([x,1,z],[x,104,z*.76],6,frame,'std',true)
     k.box(x,104,z*.76,6,2,6,red,0,'skybulb')
     rod([x+3.06,1,z],[x+3.06,104,z*.76],.51,'#98cafb','skybulb')
     for(let side of [-1,1]){
       for(let i=1;i<=15;i++){
         const span=side*(i*7.2+16)
         const p:Point=[x,h+33+i*3.1,z*.84],q:Point=[x+span,h+.5,z*.94]
         rod(p,q,.25,cable)
       }
     }
   }
   for(let y of [17,67,102])k.box(x,y,0,6.2,4,26,frame)
 }
 for(const x of [-397,-338,-274,-208,208,274,338,397]){
   k.box(x,8,0,6.8,24,17,'#9fa9ab')
   k.box(x,19,0,9,4.5,26,'#84898f')
 }
 const root=k.finish()
 root.position.set(-326,0,-242)
 root.rotation.y=.98
 root.name='Cable-stayed harbour crossing'
 return root
}