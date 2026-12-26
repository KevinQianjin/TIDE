import * as T from 'three'
import {Kit} from './kit'
import {ferryModel} from './ferry'

export function waterfront(plane:T.Plane){
  const k=new Kit(plane)
  const b=k.box.bind(k),cy=k.cyl.bind(k),s=k.shape.bind(k)
  const cabinLights:((night:number)=>void)[]=[]
  const boats:{o:T.Group;speed:number;seed:number;lane:number}[]=[]
  const trails=[new T.Vector4(),new T.Vector4(),new T.Vector4()]
  const path=(coords:number[][])=>new T.CatmullRomCurve3(coords.map(([x,z])=>new T.Vector3(x,-2.04,z)),true,'centripetal')
  // Three disjoint fairways. Offsetting the corner arcs keeps the routes
  // separate even after hundreds of laps with incommensurate cruise speeds.
  function fairway(offset:number,start:number,reverse=false){
    const a=228+offset,b=156+offset,r=59+offset,q=r*Math.SQRT1_2
    const corners=[
      [0,b],[98,b],[a-r,b],[a-r+q,b-r+q],[a,b-r],[a,0],
      [a,-b+r],[a-r+q,-b+r-q],[a-r,-b],[98,-b],[0,-b],[-98,-b],
      [-a+r,-b],[-a+r-q,-b+r-q],[-a,-b+r],[-a,0],[-a,b-r],
      [-a+r-q,b-r+q],[-a+r,b],[-98,b]
    ]
    const route=path(corners.map((_,i)=>corners[(start+(reverse?-i:i)+corners.length)%corners.length]))
    route.arcLengthDivisions=1024
    return route
  }
  const lanes=[fairway(0,0),fairway(34,9,true),fairway(69,18)]
  const length=lanes.map(l=>l.getLength())
  const forward=new T.Vector3(),point=new T.Vector3()
  const dock='#a87e5e',white='#f8f2e9',navy='#244862'
  function pier(x:number,length:number,width:number){
    b(x,-.35,111+length/2,width,1.24,length,dock)
    b(x,.34,111+length/2,width-.7,.18,length,'#c89e73')
    for(let z=112;z<112+length;z+=4.5){
      b(x,.45,z,width-.9,.05,.12,'#785841')
      for(const v of [-1,1]){
        cy(x+v*(width/2-.41),-.43,z,.34,3.14,navy)
        cy(x+v*(width/2-.41),1.25,z,.39,.22,white)
      }
    }
  }
  for(const x of [12,58]){
    pier(x,11,7)
    b(x,1.6,118,3.8,2.4,4.2,'#d6dfde')
    b(x,3.05,118,4.2,.42,4.55,'#3d7889')
    b(x,1.85,120.2,2.76,.85,.27,navy)
    cy(x+2.55,1.02,114,.5,1.34,'#e89d41')
  }
  pier(-75,24,12)
  b(-75,2.9,123,8,4.4,12,white);b(-75,5.3,123,9,.44,13,navy)
  b(-75,3.2,129.2,7.2,1.64,.38,'#77a9b9')
  for(let x of [-111,-132]){
    pier(x,18,5)
    for(let z of [117,124])b(x+5.1,-.79,z,9.84,.65,1.22,'#eed4aa')
  }
  function vessel(x:number,z:number,ferry:boolean,speed:number,yaw:number,scale=1){
    const ship=new Kit(plane)
    const box=ship.box.bind(ship)
    const lane=boats.filter(entry=>entry.speed!==0).length
    if(ferry){
      cabinLights.push(ferryModel(ship,plane,speed?lane:3))
    }else{
      ship.shape('ball',0,.89,0,4.03,1.85,12.8,navy)
      ship.shape('ball',0,1.59,0,4.14,1.03,12.72,white)
      box(0,2.85,0,7.4,2.45,18.1,white)
      box(0,3.25,0,7.65,1.23,17.1,'#285a6e')
      box(0,3.26,8.97,6.9,1.23,.33,navy)
      for(let i=-7;i<9;i+=2.1)box(0,3.34,i,7.74,1.56,.18,white)
      box(0,4.12,0,7.87,.42,19.16,'#ffffff')
      ship.cyl(0,10.05,1,.21,13.5,'#8b8a85')
      ship.shape('tri',0,10.,-1.1,1.25,11.87,5.3,'#f2efe5',.1)
    }
    const o=ship.finish()
    o.position.set(x,-2.04,z);o.rotation.y=yaw;o.scale.setScalar(scale)
    o.name=speed?'Ferry '+(lane+1):'Moored vessel'
    boats.push({o,speed,lane,seed:z*.033+x})
    k.root.add(o)
  }
  vessel(-87.66,124,true,0,0,.87)
  vessel(-3,149,true,4.2,Math.PI/2,1.21)
  vessel(101,-138,true,5.2,-Math.PI/2,.85)
  vessel(-125,145,true,6.9,0,.62)
  vessel(-182,14,false,0,-.37,1.03)
  vessel(172,-28,false,0,.54,1.3)
  for(let x of [-105,-126])for(let z of [120.5,127.6])vessel(x,z,false,0,Math.PI/2,.4)
  for(let i=0;i<12;i++){
    const u=i<6?-170:170,z=-112+i%6*45
    cy(u,-1.64,z,.98,1.16,'#e2653d')
    cy(u,-.40,z,.21,1.64,'#f0db96')
    cy(u,.55,z,.48,.32,'#e44830',false,'flat')
  }
  return {root:k.finish(),trails,update(t:number,night=0){
    for(const apply of cabinLights)apply(night)
    for(const {o,speed,lane,seed} of boats){
      if(speed){
        const u=T.MathUtils.euclideanModulo(speed*t/length[lane],1)
        const course=lanes[lane]
        course.getPointAt(u,point)
        course.getTangentAt(u,forward)
        o.position.copy(point)
        o.rotation.y=Math.atan2(forward.x,forward.z)
        trails[lane].set(point.x,point.z,forward.x,forward.z)
      }
      o.position.y=-2.04+Math.sin(t*1.36+seed)*.078
      o.rotation.z=Math.sin(t*.92+seed)*.024
    }
  }}
}

