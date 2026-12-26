import {cabin,fleetPlates} from './coachTrim'
import * as T from 'three'
import {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js'
import {generator,pick,type Point} from './kit'
import {transitDetails} from './transit'
import {coachwork,enamel,jacket} from './streetDetail'
import {canopy,wetFabric,eaves,ribFrame,grip,rainGear,hold} from './rainGear'
import type {Reflections} from './surfaces'
import {technician} from './worker'
import {FloodRoutes,crossingPlan} from './floodRoutes'
import {tyreSpray} from './tyreSpray'
import type {FloodLayer} from '../flood'
import {xs,zs,signalOffset,radius as bendRadius} from './road'
import type {Climate} from './atmosphere'

type Form='roof'|'estate'|'wagon'|'body'|'wheel'|'hub'|'glass'|'trunk'|'trim'|'glow'|'shadow'|'bus'|'coat'|'arm'|'head'|'foot'|'beam'|'spoke'|'busGlass'|'cloth'|'canopy'|'runoff'|'stick'|'rib'|'sole'|'tyre'
type Piece={matrix:T.Matrix4;color:T.Color;base:T.Matrix4;range:number}
type Fleet={parts:Piece[];mesh?:T.InstancedMesh}
function pool(plane:T.Plane,weather:Climate,shine:boolean){
 const mat=new T.MeshBasicMaterial({clippingPlanes:[plane],transparent:true,depthWrite:false,
   blending:shine?T.AdditiveBlending:T.NormalBlending,polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-1})
 mat.customProgramCacheKey=()=>shine?'headlampSpread':'groundContact'
 mat.onBeforeCompile=s=>{
    Object.assign(s.uniforms,weather.u)
    if(shine){
      s.vertexShader='varying vec2 vLocal;\n'+s.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\nvLocal=position.xz;')
      s.fragmentShader='varying vec2 vLocal;uniform float uNight,uWet;uniform sampler2D hydro;\n'+s.fragmentShader.replace('#include <opaque_fragment>',`
        float x=vLocal.x+.5;
        float lamps=abs(vLocal.y);
        float halfCone=.064+.43*x;
        float core=exp(-4.3*pow(lamps/halfCone,2.));
        float width=(1.-smoothstep(.0,halfCone,lamps));
        float strength=(.31*width+.72*core)*smoothstep(.0,.17,x)*(1.-smoothstep(.14,1.,x));
        strength*=.82+.42*texture2D(hydro,gl_FragCoord.xy*.0063).r;
        diffuseColor.a*=uNight*strength*(.45+.082*uWet);
        #include <opaque_fragment>`)
      return
    }
    // Extrude each moving footprint along the incident sunlight. This leaves
    // the static city shadow map cached and still connects feet and tyres to
    // the ground. Local XY below represents forward / lateral on the street.
    s.vertexShader='uniform vec3 uSunDir;varying vec2 relativeAt,shadowVector;varying float person;\n'+s.vertexShader.replace('#include <begin_vertex>',`
      #include <begin_vertex>
      vec2 dims=vec2(length(instanceMatrix[0].xyz),length(instanceMatrix[2].xyz));
      vec2 dir=vec2(dot(instanceMatrix[0].xyz,uSunDir),dot(instanceMatrix[2].xyz,uSunDir))/dims;
      person=1.-step(1.32,dims.x);
      float h=mix(1.45,3.74,step(8.,dims.x))+.15*person;
      shadowVector=-dir*h/max(.32,uSunDir.y)/dims;
      relativeAt=position.xz*(vec2(1.)+abs(shadowVector))+.5*shadowVector;
      transformed.xz=relativeAt;
    `)
    s.fragmentShader='varying vec2 relativeAt,shadowVector;varying float person;uniform float uNight,uRain;\n'+s.fragmentShader.replace('#include <opaque_fragment>',`
      vec2 edge=vec2(.366,.319)-person*vec2(.21,.104);
      float ambient=length(max(abs(relativeAt)-edge*.72,vec2(.0)));
      float ao=(.71-.31*person)*(1.-smoothstep(.02,.20,ambient));
      float shade=0.;
      for(int i=0;i<8;i++){
        float at=float(i)/7.;
        vec2 xy=abs(relativeAt-at*shadowVector);
        vec2 silhouette=mix(edge,vec2(.146,.22)*(.867+.21*sin(3.14159*at)),person);
        float penumbra=mix(.036,.135,at);
        float light=smoothstep(-penumbra,penumbra,max(xy.x-silhouette.x,xy.y-silhouette.y));
        shade=max(shade,1.-light);
      }
      diffuseColor.a*=ao+(.54-.38*uRain)*(1.-uNight)*shade*(1.-ao);
      #include <opaque_fragment>
    `)
 }
 return mat
}
function batches(plane:T.Plane,weather:Climate,reflect?:Reflections){
 const fleets=new Map<Form,Fleet>()
 const root=new T.Group(),m=new T.Matrix4()
 function part(base:T.Matrix4,kind:Form,pos:Point,size:Point,color:string,angle=0,roll=0){
   let fleet=fleets.get(kind)
   if(!fleet)fleets.set(kind,fleet={parts:[]})
   // The axle cylinder has already been rotated onto local Z.
   if(kind==='wheel'||kind==='hub')size=[size[0],size[2],size[1]]
   const matrix=new T.Matrix4().makeRotationFromEuler(new T.Euler(angle,0,roll,'XYZ')).scale(new T.Vector3(...size)).setPosition(...pos)
   // Distances are in world metres. Omit components smaller than a
   // pixel in a wide shot. Every vehicle and walking pose still advances.
   const extent=Math.max(...size)
   let range=Infinity
   if(kind==='head'&&extent<.094)range=extent<.047?26:55
   if(kind==='foot'||kind==='sole')range=51
   if(kind==='rib'||kind==='stick')range=61
   if(kind==='runoff')range=13
   if(kind==='spoke'||kind==='hub'||kind==='tyre')range=78
   if(kind==='trim')range=extent<.093?47:extent<.41?92:extent<1?172:Infinity
   fleet.parts.push({base,matrix,color:new T.Color(color),range:range**2})
 }
 function seal(){
  const glossy=enamel(plane,weather,reflect),glazing=enamel(plane,weather,reflect,true)
  const parasol=wetFabric(plane,weather)
  const fringe=fleets.has('runoff')?eaves(plane,weather):null
  const rubber=new T.MeshLambertMaterial({clippingPlanes:[plane]})
  const glowing=new T.MeshBasicMaterial({clippingPlanes:[plane]})
  glowing.onBeforeCompile=s=>{
    s.uniforms.uNight=weather.u.uNight
    s.fragmentShader='uniform float uNight;\n'+s.fragmentShader.replace('#include <opaque_fragment>','outgoingLight*=1.2+3.1*uNight;\n#include <opaque_fragment>')
  }
  for(const [kind,fleet] of fleets){
   let geo:T.BufferGeometry
   if(kind==='shadow'||kind==='beam')geo=new T.PlaneGeometry(1,1).rotateX(-Math.PI/2)
   else if(kind==='wheel'||kind==='hub')geo=new T.CylinderGeometry(1,1,1,16).rotateX(Math.PI*.5)
   else if(kind==='trunk')geo=new RoundedBoxGeometry(1,1,1,1,.14)
   else if(kind==='bus')geo=new RoundedBoxGeometry(1,1,1,1,.045)
   else if(kind==='body')geo=coachwork()
   else if(kind==='cloth')geo=jacket()
   else if(kind==='runoff')geo=fringe!.geo
   else if(kind==='canopy')geo=canopy()
   else if(kind==='stick')geo=grip()
   else if(kind==='rib')geo=ribFrame()
   else if(kind==='sole')geo=new T.SphereGeometry(1,9,6)
   else if(kind==='tyre')geo=new T.TorusGeometry(1,.108,6,30)
   else if(kind==='busGlass')geo=new RoundedBoxGeometry(1,1,1,1,.024)
   else if(kind==='glass'||kind==='wagon'||kind==='roof'||kind==='estate')geo=cabin(kind==='wagon'||kind==='estate',kind==='estate'||kind==='roof')
   else if(kind==='head')geo=new T.SphereGeometry(1,9,7)
   else if(kind==='coat')geo=new T.CylinderGeometry(.98,.92,1,9)
   else if(kind==='arm')geo=new T.CylinderGeometry(.99,.8,1,7)
   else if(kind==='foot')geo=new RoundedBoxGeometry(1,1,1,1,.22)
   else geo=new T.BoxGeometry()
   const material=kind==='shadow'||kind==='beam'?pool(plane,weather,kind==='beam'):kind==='glow'?glowing:['body','bus','hub','trunk','roof','estate'].includes(kind)?glossy:kind==='glass'||kind==='wagon'||kind==='busGlass'?glazing:kind==='runoff'?fringe!.mat:kind==='canopy'?parasol:rubber
   const o=new T.InstancedMesh(geo,material,fleet.parts.length)
   fleet.parts.forEach((piece,i)=>o.setColorAt(i,piece.color))
   o.frustumCulled=false
   o.instanceMatrix.setUsage(T.DynamicDrawUsage)
   o.receiveShadow=!['glow','shadow','beam'].includes(kind)
   o.name='Street traffic · '+kind
   root.add(o);fleet.mesh=o
  }
 }
 function update(eye?:T.Vector3){
   for(const [kind,{parts,mesh}] of fleets.entries()){
     if(!mesh)continue
     if(kind==='canopy'||kind==='stick'||kind==='rib'||kind==='runoff'){
       mesh.visible=weather.u.uRain.value>0
       if(!mesh.visible)continue
     }
     let n=0
     for(let i=0;i<parts.length;i++){
       const piece=parts[i]
       const e=piece.base.elements
       if(eye){
         if(e[13]<-90)continue
         if(piece.range<Infinity&&((eye.x-e[12])**2+(eye.z-e[14])**2+eye.y**2)>piece.range)continue
         mesh.setColorAt(n,piece.color)
       }
       mesh.setMatrixAt(n++,m.multiplyMatrices(piece.base,piece.matrix))
     }
     mesh.count=n
     if(n>0){
       mesh.instanceMatrix.needsUpdate=true
       if(eye&&mesh.instanceColor)mesh.instanceColor.needsUpdate=true
     }
   }
 }
 return {root,part,seal,update}
}

const move=T.MathUtils.euclideanModulo
const red='#cd2924',cream='#e3e9e4',ink='#132632',silver='#b1c0cb'

export function traffic(plane:T.Plane,air:Climate,reflect?:Reflections){
 const batch=batches(plane,air,reflect),rng=generator(191)
 const actors:{matrix:T.Matrix4;wheels:{pose:T.Matrix4;x:number;y:number;z:number;r:number}[];bus:boolean;axis:number;lane:number;dir:number;slot:number;offset:number;length:number;span:number}[]=[]
 const colors=[cream,'#34485c','#f6f5e8','#96a1a5',red,'#193450','#9198a2','#d2c3b7',red,'#2b5a57']
 let idx=0
 for(const axis of [0,1])for(const lane of axis?xs:zs)for(const dir of [-1,1]){
  const length=axis?215:286,span=axis?64:70
  const count=axis?5:8
  for(let j=0;j<count;j++){
    const bus=idx++%10===3
    const matrix=new T.Matrix4().makeRotationY((axis?-Math.PI/2:0)+(dir<0?Math.PI:0))
    const a:typeof actors[number]={matrix,axis,lane,dir,bus,wheels:[],slot:Math.floor(j/2),offset:j%2?15+rng()*2:0,length,span}
    actors.push(a)
    const add=(form:Form,x:number,y:number,z:number,w:number,h:number,d:number,c:string,angle=0,roll=0)=>batch.part(matrix,form,[x,y,z],[w,h,d],c,angle,roll)
    const body=bus?pick(rng,['#c03828','#cb9c53','#1a5864']):pick(rng,colors)
    const taxi=body===red&&!bus
    const estate=!taxi&&!bus&&(idx%4===0||idx%7===2)
    const half=bus?5.49:2.23
    const halfW=bus?1.24:.918
    const radius=bus?.48:.324
    add('shadow',0,.158,0,half*2.47,.018,halfW*3.22,'#0a1017')
    for(const side of [-1,1]){
      add('beam',half+5,.252,side*.74,10.5,.01,6.2,'#ffd994')
      add('beam',-half-1.2,.254,side*.75,2.45,.01,2.25,'#ed3122')
    }
    if(bus){
       add('bus',0,2.38,0,10.98,3.96,2.46,body)
       add('bus',0,4.37,0,10.9,.22,2.45,'#e9dda9')
       add('trim',0,.434,0,10.57,.284,2.116,'#232e36')
       for(const axle of [-3.92,-2.48,3.6]){
         add('wheel',axle,.597,0,.154,2.26,.154,'#1c2529')
         for(const j of [-1,1]){
            add('trim',axle-.57,.424,j*1.121,.07,.393,.32,'#1c292f')
            add('trim',axle-.575,.266,j*1.121,.078,.047,.312,'#303a3f')
            for(let n=0;n<9;n++){
              const theta=Math.PI*(n+.5)/9
              add('trim',axle+.525*Math.cos(theta),.62+.525*Math.sin(theta),j*1.241,.191,.059,.069,'#20282b',0,theta-Math.PI/2)
            }
         }
       }
       add('trunk',-3.35,4.61,0,2.4,.31,1.75,'#adb8bd')
       for(const y of [1.74,3.47]){
         add('busGlass',0,y,0,11.045,1.1,2.496,'#36536a')
         for(let j=-5;j<=5;j++)add('trim',j,y,0,.063,1.13,2.52,j===-5||j===5?body:'#8c9aa0')
       }
       for(const j of [-1,1]){
         add('trim',-.5,2.62,j*1.246,9,.44,.055,'#ece6cf')
         add('trim',-1.35,2.62,j*1.282,6.4,.29,.021,'#0d807c')
         for(const x of [.83,4.61]){
           add('trim',x,1.33,-1.252,1.06,1.8,.066,ink)
           for(const u of [-1,1]){
             add('trim',x+u*.249,1.369,-1.293,.42,1.537,.027,'#346070')
             add('trim',x+u*.249,1.418,-1.31,.415,.06,.02,'#d7ad52')
           }
         }
       }
       add('trim',5.535,2.62,0,.04,.51,2.13,ink)
       for(const x of [-3.95,-2.9]){
         add('trim',x,4.774,0,.84,.045,1.24,'#34424b')
         for(let n=0;n<9;n++)add('trim',x,4.803,-.53+n*.13,.789,.032,.031,silver)
       }
       for(const j of [-1,1]){
         add('glow',-5.538,4.17,j*.968,.05,.075,.202,'#fd5842')
         add('trim',5.11,2.48,j*1.38,.15,.094,.384,ink)
         add('trunk',5.19,2.27,j*1.51,.18,.41,.185,ink)
         add('trim',5.066,2.27,j*1.51,.025,.357,.14,silver)
         add('trim',0,.507,j*1.242,10.72,.054,.022,'#888f91')
         add('trim',-5.477,1.885,j*1.228,.084,2.61,.042,'#343b41')
         for(const x of [-4.42,-1.73,2.95,4.27])add('trim',x,.842,j*1.237,.017,.71,.021,'#352126')
         for(const x of [-4.92,-1.86,2.34,4.54])add('glow',x,.733,j*1.249,.124,.036,.016,'#faa13b')
         for(let i=0;i<2;i++)add('trim',-5.511,1.074+.037*i,j*.79,.041,.019,.597,'#b1b7b3')
         add('trim',-5.52,.927,j*.858,.058,.21,.506,'#1c2224')
         add('trim',-5.514,.547,j*.849,.06,.065,.487,'#c6cacc')
         add('trim',-5.509,.906,j*1.19,.043,.43,.034,'#f1db9a')
         add('trim',-5.498,4.041,1.18*j,.051,.17,.031,'#d2c6b1')
         add('trim',0,3.91,j*1.25,10.05,.039,.044,'#85969e')
         for(let i=0;i<5;i++)add('trim',-2.3+i,1.29,j*1.249,.42,.128,.031,'#314553')
       }
       add('trim',5.541,1.87,0,.029,1.45,.055,'#899896')
       add('trim',5.53,3.46,0,.027,1.02,.035,'#889296')
    }else{
       add('body',0,0,0,1,1,1,body)
       add('trim',2.228,.865,0,.024,.078,.63,'#323b43')
       add('trim',2.245,.875,0,.017,.013,.621,'#dae4e7')
       add('trim',2.248,.844,0,.012,.024,.1,silver)
       add('trim',-2.225,.845,0,.046,.026,1.56,'#80949e')
       add('trim',-2.225,1.008,0,.036,.027,.131,silver)
       add('trim',-2.219,.752,0,.02,.14,.62,body)
       for(const x of [-1,1]){
          add('trunk',x*2.124,.56,0,.243,.16,1.705,body)
          add('trim',x*2.228,.522,0,.056,.056,1.581,ink)
          add('trim',x*2.242,.479,0,.029,.024,1.579,silver)
       }
       const ht=estate?.78:taxi?.646:.589
       const xCab=estate?-.301:-.116, lenCab=estate?3.387:3.064
       add(estate?'wagon':'glass',xCab,1.09+ht*.5,0,lenCab,ht,1.778,'#142631')
       add(estate?'estate':'roof',xCab,1.09+ht*.5,0,lenCab,ht,1.778,taxi?cream:body)
       if(estate)for(const z of [-.586,.586]){
          add('trim',-.63,1.918,z,1.73,.047,.045,'#444748')
          for(const i of [-1,1])add('trim',-.63+.746*i,1.872,z,.155,.085,.048,'#333739')
       }
       add('trim',2.225,.839,0,.033,.19,.85,'#131c23')
       add('trim',2.259,.631,0,.048,.164,1.14,'#0f151b')
       for(let i=0;i<4;i++)add('trim',2.252,.767+.046*i,0,.027,.013,.78,i===3?'#b8c4c7':'#404952')
       add('trim',2.27,.852,0,.033,.064,.114,'#adbdc7')
       add('trim',-2.241,.919,0,.052,.047,1.421,'#6c1819')
       add('trim',-2.231,.953,0,.026,.014,1.348,'#d1ccbf')
       add('trim',-2.21,1.008,.442,.023,.019,.166,'#d8dbdb')
       for(let i=0;i<2;i++)add('trim',-2.22,.465,.576+.104*i,.086,.048,.079,silver)
       for(const side of [-1,1]){
         const pillar=estate?-.41:-.253
         add('trim',pillar,1.09+ht*.47,side*.842,.103,ht*.864,.046,ink,-side*.241)
         add('trim',estate?.802:.936,1.104+ht*.5,side*.803,.048,estate?1.16:1.014,.054,body,-side*.151,estate?.858:.901)
         add('trim',estate?-1.82:-1.308,1.09+ht*.466,side*.792,estate?.142:.099,ht*1.15,.056,body,-side*.172,estate?-.245:-.741)
         if(estate)add('trim',-1.29,1.47,.838*side,.067,.628,.036,ink,-side*.245,-.215)
         add('trim',.04,.568,side*.914,2.152,.066,.025,silver)
         add('trim',-.165,.999,side*.913,2.476,.017,.022,body)
         add('trim',-.31,.792,side*.915,.012,.40,.008,'#35404a')
         add('trim',.842,.794,side*.915,.012,.4,.008,'#35404a')
         add('trim',-.153,1.144,side*.871,2.72,.026,.024,'#bbc3c5')
         add('trim',1.853,.92,side*.908,.148,.045,.017,'#f9941c')
         add('trim',1.957,.927,side*.896,.152,.135,.036,'#d5e3ed')
         add('trim',-2.012,.913,side*.876,.213,.145,.043,'#ae2617')
         add('trim',.757,1.288,side*1.003,.035,.096,.214,'#a1b4c1')
         for(const x of [-.92,.06])add('trim',x,1.04,.931*side,.209,.038,.023,silver)
         add('trunk',.85,1.287,1.00*side,.22,.165,.27,body)
       }
       if(taxi)add('glow',-.2,1.86,0,.235,.18,.64,'#fff1cf')
    }
    for(const end of [-1,1]){
      add('trim',end*(half+.018),.669,0,.08,.25,halfW*1.12,ink)
      add('trim',end*(half+.066),.64,0,.033,.133,.49,end>0?'#eae8d9':'#e5a924')
      add('trim',end*(half+.04),.475,0,.105,.069,halfW*1.7,'#334149')
      for(const side of [-1,1]){
        add('trunk',end*(half+.013),.915,side*halfW*.68,.084,.165,.438,end>0?'#354555':'#992332')
        add('glow',end*(half+.045),.939,side*halfW*.688,.035,.077,.376,end>0?'#faeed5':'#ed2716')
        add('glow',end*(half+.045),.882,side*halfW*.65,.034,.024,.312,end>0?'#e0f6ff':'#bb100c')
        add('glow',end*(half+.028),.905,side*halfW*.92,.054,.11,.08,'#fd9235')
      }
    }
    for(const x of bus?[3.6,-2.48,-3.92]:[1.483,-1.425])for(const s of [-1,1]){
      const pose=new T.Matrix4()
      a.wheels.push({pose,x,y:.146+radius,z:s*(halfW+.066),r:radius})
      add('tyre',x,.146+radius,s*(halfW+.036),radius*.884,radius*.884,radius*.76,'#19212a')
      for(let j=0;j<5;j++)batch.part(pose,'spoke',[0,0,0],[radius*1.22,radius*.081,.019],'#56626a',0,j*Math.PI/5)
      add('wheel',x,.146+radius,s*(halfW-.079),radius,.24,radius,'#141820')
      add('hub',x,.146+radius,s*(halfW+.042),radius*.63,.039,radius*.63,silver)
      add('wheel',x,.146+radius,s*(halfW+.067),radius*.32,.023,radius*.32,ink)
      add('hub',x,.146+radius,s*(halfW+.083),radius*.16,.028,radius*.16,silver)
    }
  }
 }
 batch.seal()
 const plates=fleetPlates(actors,batch.root,air,plane)
 const panels=transitDetails(batch.root,actors.filter(a=>a.bus).map(a=>a.matrix),plane,air)
 const spin=new T.Matrix4()
 const tyreWater=tyreSpray(air)
 batch.root.add(tyreWater.root)
 const trafficPlan=new FloodRoutes()
 function update(t:number,analysis?:FloodLayer,eye?:T.Vector3){
   if(analysis?.field){
     // A reduced fleet is dispatched onto wet streets. Park unassigned models
     // outside the view, including their tyres, signage and headlamp meshes.
     const active=trafficPlan.update(t,analysis.field,analysis.episode??'')
     for(let i=0;i<actors.length;i++){
       const a=actors[i],driver=active[i]
       if(driver){
         const pose=driver.pose
         a.matrix.makeRotationY(-pose.heading).setPosition(pose.x,0,pose.z)
       }else a.matrix.makeTranslation(0,-1200,0)
       for(const w of a.wheels)w.pose.multiplyMatrices(a.matrix,spin.makeRotationZ(-(driver?.distance??0)/w.r).setPosition(w.x,w.y,w.z))
     }
     tyreWater.update(t,actors,analysis.field,analysis.episode??'forecast')
     panels();plates()
     batch.update(eye)
     return
   }
   if(trafficPlan.drivers.length)trafficPlan.reset()
   const phase=(t+2.5)/14
   for(const a of actors){
      const clock=phase+(a.axis?.5:0)
      const across=T.MathUtils.smoothstep(clock%1,.03,.47)
      const stop=a.axis?-64:-105
      // A two-lane racetrack per avenue. A half-turn takes the driver
      // to the other lane at the quay. No vehicles respawn across the map.
      const d=stop+(Math.floor(clock)+across+a.slot)*a.span-a.offset-15
      const half=a.axis?192:280
      const distance=move(d+half*.5,2*half)
      const sign=a.dir*(distance>=half?-1:1)
      const u=(distance%half)-half*.5
      const radius=bendRadius,turn=half*.5-Math.PI*radius*.5
      const angle=Math.sign(u)*Math.max(0,Math.abs(u)-turn)/radius
      const here=T.MathUtils.clamp(u,-turn,turn)+radius*Math.sin(angle)
      const lane=2.72+(radius-2.72)*T.MathUtils.smoothstep(Math.abs(u),turn-15,turn)
      const lateral=-lane*Math.cos(angle)
      a.matrix.makeRotationY((a.axis?-Math.PI/2:0)+(sign<0?Math.PI:0)-angle)
      if(a.axis)a.matrix.setPosition(a.lane-lateral*sign,0,here*sign)
      else a.matrix.setPosition(here*sign,0,a.lane+lateral*sign)
      for(const w of a.wheels)w.pose.multiplyMatrices(a.matrix,spin.makeRotationZ(-d/w.r).setPosition(w.x,w.y,w.z))
   }
   tyreWater.update(t,actors)
   panels();plates()
   batch.update(eye)
 }
 update(0)
 const coach=actors.find(a=>a.bus&&!a.axis&&a.lane===64&&a.dir===1)||actors.find(a=>a.bus&&!a.axis)!
 return {root:batch.root,update,coach:coach.matrix,trafficPlan,tyreWater}
}

type Walk={umbrella:ReturnType<typeof rainGear>;elbows:T.Matrix4[];x:number;z:number;angle:number;cross?:{axis:number;centre:number;sign:number;index:number};phase:number;speed:number;length:number;scale:number;root:T.Matrix4;legs:T.Matrix4[];arms:T.Matrix4[];calves:T.Matrix4[];ankles:T.Matrix4[]}
export function residents(plane:T.Plane,air:Climate){
 const batch=batches(plane,air),rand=generator(472)
 const people:Walk[]=[]
 const outfits=['#e6e7df','#5b707a','#aa775b','#3f4d68','#97989c','#ede3d0','#ede0da','#0d7178','#964233','#213c5a','#bf7536']
 const shades=['#ad7358','#b58871','#e5b599','#dfad84','#ba8669','#db9371']
 const p=(x:number,z:number,angle:number,length:number,worker=false)=>{
   const root=new T.Matrix4()
   const walker:Walk={x,z,angle,umbrella:rainGear(people.length,worker),elbows:[],phase:rand()*5.7,speed:.89+rand()*.48,length,scale:.89+rand()*.18,root,legs:[],arms:[],calves:[],ankles:[]}
   const shade=walker.umbrella
   const wide:Point=[shade.size,worker?1.075:1,shade.size]
   batch.part(shade.matrix,'canopy',[0,0,0],wide,shade.shade)
   batch.part(shade.matrix,'rib',[0,0,0],wide,'#84949c')
   batch.part(shade.matrix,'runoff',[0,0,0],wide,'#ffffff')
   batch.part(shade.matrix,'stick',[0,0,0],[1,1,1],people.length%3?'#273341':'#7b5238')
   if(worker){
     walker.scale=1
     for(const list of [walker.legs,walker.arms,walker.calves,walker.ankles])list.push(new T.Matrix4(),new T.Matrix4())
     batch.part(root,'shadow',[0,-.006,0],[.81,.015,.57],'#101c26')
     people.push(walker);return walker
   }
   const top=pick(rand,outfits),pants=pick(rand,['#3b4f69','#424045','#505559','#aba48a','#272f3d'])
   const skin=pick(rand,shades),hair=pick(rand,['#2b2627','#382e27','#1d252b','#58463f'])
   const b=batch.part
   const id=people.length
   const packColor=[ink,'#5b4339','#547671','#2b4e76'][id%4]
   b(root,'cloth',[0,1.19,0],[.14,.516,.207],top)
   b(root,'head',[0,1.394,0],[.112,.066,.192],top)
   if(id%5===0){
     b(root,'trim',[.13,1.227,0],[.011,.379,.031],'#f7e5ca')
     b(root,'trim',[.14,1.336,.079],[.018,.062,.061],packColor)
   }
   if(id%5===2){
     b(root,'foot',[.01,1.279,-.21],[.112,.38,.034],packColor)
     b(root,'foot',[-.038,.953,-.21],[.131,.202,.095],packColor)
   }
   b(root,'coat',[.012,1.513,0],[.063,.173,.066],skin)
   b(root,'head',[.013,1.651,0],[.105,.145,.105],skin)
   b(root,'head',[-.008,1.699,0],[.117,.112,.116],hair)
   b(root,'head',[.115,1.633,0],[.017,.027,.019],skin)
   b(root,'head',[.103,1.551,0],[.02,.026,.031],skin)
   b(root,'head',[.11,1.584,0],[.01,.005,.031],'#8e5549')
   b(root,'coat',[0,1.462,0],[.105,.044,.12],pants)
   b(root,'coat',[0,.938,0],[.138,.084,.18],pants)
   b(root,'coat',[0,.957,0],[.141,.037,.181],packColor)
   if(rand()<.14){
     b(root,'head',[0,1.753,0],[.128,.077,.126],top)
     b(root,'head',[.119,1.742,0],[.086,.015,.11],top)
   }
   if(rand()<.29)b(root,'head',[-.075,1.562,0],[.071,.17,.119],hair)
   if(rand()<.36){
     const bag=pick(rand,[ink,'#639ca7','#695c42'])
     b(root,'foot',[-.155,1.23,0],[.17,.357,.292],bag)
     b(root,'foot',[-.229,1.18,0],[.06,.171,.257],packColor)
     b(root,'trim',[-.261,1.225,0],[.007,.015,.201],'#898e82')
     for(let s of [-1,1])b(root,'head',[.091,1.34,s*.113],[.026,.123,.026],packColor)
   }
   const shoes=rand()<.36?'#efede0':ink
   const glasses=rand()<.17
   const long=rand()<.43
   for(const side of [-1,1]){
     const leg=new T.Matrix4(),calf=new T.Matrix4(),arm=new T.Matrix4(),ankle=new T.Matrix4()
     const elbow=new T.Matrix4()
     walker.elbows.push(elbow)
     walker.ankles.push(ankle)
     walker.legs.push(leg);walker.arms.push(arm);walker.calves.push(calf)
     b(leg,'arm',[0,-.209,0],[.091,.46,.087],pants)
     b(calf,'arm',[0,-.194,0],[.073,.4,.066],pants)
     b(leg,'head',[0,-.404,0],[.072,.082,.069],pants)
     b(ankle,'sole',[.048,.006,0],[.145,.058,.067],shoes)
     b(ankle,'foot',[.047,-.026,0],[.264,.027,.135],id%3?'#e8e5de':ink)
     b(arm,'arm',[0,-.136,0],[.067,.285,.064],top)
     b(arm,'head',[0,-.012,0],[.071,.072,.067],top)
     b(arm,'arm',[0,-.214,0],[.068,.121,.061],long?top:skin)
     b(elbow,'head',[0,0,0],[.052,.055,.052],long?top:skin)
     b(elbow,'arm',[0,-.119,0],[.048,.251,.045],long?top:skin)
     b(elbow,'head',[0,-.273,0],[.041,.069,.035],skin)
     b(elbow,'head',[.034,-.262,-.014*side],[.018,.034,.021],skin)
     b(root,'head',[.11,1.663,.042*side],glasses?[.017,.026,.044]:[.012,.008,.013],ink)
     b(root,'head',[.105,1.685,.044*side],[.012,.006,.022],hair)
     if(glasses)b(root,'trim',[.063,1.667,.088*side],[.104,.012,.009],ink)
     b(root,'head',[.0,1.637,.097*side],[.026,.04,.019],skin)
     b(root,'head',[0,.918,.09*side],[.10,.095,.095],pants)
   }
   b(root,'shadow',[0,-.006,0],[.81,.015,.57],'#101c26')
   people.push(walker)
   return walker
 }
 for(const x of xs)for(const z of [-32,32])for(let d of [-1,1]){
   for(let i=-2;i<=2;i++){
     if(rand()<.36)continue
     p(x+d*7.56,z+i*8+rand()*3,Math.PI*.5,5.8)
   }
 }
 for(let d of [-1,1])for(let x=-140;x<140;x+=9){
   if(rand()<.2)continue
   p(x,104.65*d+rand()*.18,0,6+rand()*2)
 }
 for(const z of zs)for(let side of [-1,1])for(let i=-4;i<=4;i++){
   const x=i*16
   if(xs.some(u=>Math.abs(x-u)<11))continue
   p(x,z+7.48*side,0,6)
 }
 // A second group follows long footpaths and uses the striped crossings.
 // Their centre-line times lie inside the parallel traffic phase. One trip
 // spans three whole signal cycles, including deceleration at the far corner.
 const crossing:Walk[]=[]
 for(const x of xs)for(const z of zs){
   const {axis,sign:direction,centre}=crossingPlan(xs.indexOf(x),zs.indexOf(z))
   const a=p(x+(axis?8.37*direction:0),z+(axis?0:8.37*direction),axis?-Math.PI/2:0,48,x===-35&&z===0)
   a.cross={axis,index:xs.indexOf(x)+zs.indexOf(z)*4,centre,sign:direction}
   crossing.push(a)
 }
 const target=crossing.find(a=>a.x===-35&&a.z===8.37)!
 const local=new T.Matrix4(),scale=new T.Vector3()
 const illuminate=technician(batch.root,plane,air,target)
 batch.seal()
 function update(time:number,blocked?:boolean[],eye?:T.Vector3){
  for(const a of people){
    const walk=move(time*a.speed+a.phase,a.length*2)
    let pos=(walk<a.length?walk:a.length*2-walk)-a.length*.5
    let cycle=2*Math.PI*(time*a.speed/1.38+a.phase)
    let turn=T.MathUtils.smoothstep(walk,a.length-.27,a.length+.27)-T.MathUtils.smoothstep(walk,a.length*2-.46,a.length*2-.06)
    let y=.414+.022*Math.cos(cycle*2)
    if(a.cross){
      const elapsed=time-a.cross.centre
      const n=Math.floor((elapsed+21)/42)
      const side=(n%2?-1:1)*a.cross.sign
      const u=elapsed-42*n,h=Math.abs(u)
      const tail=Math.max(0,h-19.65)
      const s=h*1.08+Math.min(h,5)*.49-.4*tail*tail
      pos=side*Math.sign(u)*s
      turn=(side===1?0:1)+Math.sign(u)*.5*T.MathUtils.smoothstep(h,20.18,21)
      cycle=(s*Math.sign(u)+n*2*(21*1.08+2.45-.4*1.35*1.35))*2*Math.PI/1.43+a.phase
      if(blocked?.[a.cross.index]){
        // Turn before the wet crossing. Keep walking and swinging the umbrella
        // on the dry pavement instead of hiding the pedestrian.
        pos=a.cross.sign*(8.63+.58*s)
        turn=Math.acos(T.MathUtils.clamp(a.cross.sign*Math.sin(u*Math.PI/21)*12,-1,1))/Math.PI
        cycle=(s*Math.sign(u)+n*2*(21*1.08+2.45-.4*1.35*1.35))*.58*2*Math.PI/1.43+a.phase
      }
      y=.168+.246*T.MathUtils.smoothstep(Math.abs(pos),6.65,7.25)+.022*Math.cos(cycle*2)
    }
    const phase=cycle/(Math.PI*2)
    const ground=y-.022*Math.cos(cycle*2)
    const rise=.020*Math.cos(cycle*2)
    let alongX=a.x+Math.cos(a.angle)*pos,alongZ=a.z-Math.sin(a.angle)*pos
    if(a.cross){
      const nearEnd=a.cross.axis?Math.abs(alongZ)-64:Math.abs(alongX)-105
      const offset=T.MathUtils.smoothstep(nearEnd,8.15,13.45)*1.22*a.cross.sign
      if(a.cross.axis)alongX+=offset
      else alongZ+=offset
    }
    a.root.makeRotationY(a.angle+turn*Math.PI).scale(scale.setScalar(a.scale)).setPosition(alongX,ground+rise,alongZ)
    for(let i=0;i<2;i++){
      const sign=2*i-1
      const theta=move(phase+i*.5+.25,1)
      // Plant the shoe during the support half-stride. The other foot clears the
      // ground, with flexion solved using a two-link hip / knee chain.
      const swing=theta>.5
      const u=swing?(theta-.5)*2:theta*2
      const lift=swing?Math.sin(u*Math.PI):0
      const dx=(swing?(u*u*(3-2*u))-.5:.5-u)*.67
      const dy=.819+rise/a.scale-.041-.136*lift
      const distance=T.MathUtils.clamp(Math.hypot(dx,dy),.21,.82999)
      const hip=Math.atan2(dx,dy)+Math.acos((.425**2+distance**2-.405**2)/(.85*distance))
      const knee=-Math.acos((distance**2-.425**2-.405**2)/(2*.425*.405))
      a.legs[i].multiplyMatrices(a.root,local.makeRotationZ(hip).setPosition(0,.819,sign*.093))
      a.calves[i].multiplyMatrices(a.legs[i],local.makeRotationZ(knee).setPosition(0,-.425,0))
      a.ankles[i].multiplyMatrices(a.calves[i],local.makeRotationZ(-hip-knee-.31*lift*(1-u)).setPosition(0,-.405,0))
      const holding=air.u.uRain.value>0&&i===1
      const reach=holding?(a===target?.697:.208)+Math.sin(cycle)*.045:-dx*1.17-(a===target?.235:.12)
      a.arms[i].multiplyMatrices(a.root,local.makeRotationZ(reach).setPosition(0,1.391,sign*.215))
      if(a.elbows[i]){
        const flex=holding?1.05-.04*Math.cos(cycle):.27+Math.max(0.,-.41*dx)
        a.elbows[i].multiplyMatrices(a.arms[i],local.makeRotationZ(flex).setPosition(0,-.279,0))
        if(holding)hold(a.umbrella,a.elbows[i],reach+flex,cycle,time,air.u.uRain.value,a.phase)
      }else if(holding)hold(a.umbrella,a.arms[i],reach,cycle,time,air.u.uRain.value,a.phase)
    }
  }
  batch.update(eye)
 }
 update(0)
 return {root:batch.root,update,follow:target.root,illuminate,crossing,people:people.length,inspector:target}
}

export function signals(plane:T.Plane){
 const bulbShape=new T.SphereGeometry(.145,8,6)
 const lights=new T.InstancedMesh(bulbShape,new T.MeshBasicMaterial({clippingPlanes:[plane]}),xs.length*zs.length*12)
 const colors=['#ff3020','#ffd63b','#19ffab'].map(c=>new T.Color(c))
 const shade=new T.Color('#222926')
 let ix=0,last=-1
 const transform=new T.Matrix4()
 for(const x of xs)for(const z of zs)for(let approach of [-1,1])for(const axis of [0,1]){
   for(let j=0;j<3;j++){
     const px=x+signalOffset*approach+(axis?0:.305*approach)
     const pz=z+signalOffset*approach+(axis?.305*approach:0)
     lights.setMatrixAt(ix++,transform.makeTranslation(px,4.007-j*.45,pz))
   }
 }
 return {root:lights,update(t:number){
   const phase=(t+2.5)%14
   const next=phase<.35?0:phase<5.65?1:phase<6.65?2:phase<7.35?0:phase<12.65?3:phase<13.65?4:0
   if(last===next)return
   last=next
   for(let i=0;i<ix;i++){
     const axis=Math.floor(i/3)%2
     const state=axis?(next===3?2:next===4?1:0):(next===1?2:next===2?1:0)
     lights.setColorAt(i,i%3===state?colors[state]:shade)
   }
   lights.instanceColor!.needsUpdate=true
 }}
}
