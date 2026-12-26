import * as T from 'three'
import type {Display, Network, Site} from '../model'
import {Kit,paint,YAXIS,generator} from './kit'

const pos=(n:Site)=>new T.Vector3(n.x,-2-n.depth*2,n.z)
const cyl=new T.CylinderGeometry(1,1,1,18)
const unit=new T.SphereGeometry(1,10,7)
const identity=new T.Quaternion()
const turquoise=new T.Color('#04d0cf'),azure=new T.Color('#0396ed'),mint=new T.Color('#22ecc5'),white=new T.Color('#f2fcff'),amber=new T.Color('#ff7a25')
export function pipes(net:Network){
  const n=net.nodes
  const fg='#a0b4bf'
  const body=new Kit(undefined,false)
  const tubes=new T.InstancedMesh(cyl,new T.MeshPhongMaterial({specular:'#a0e9fa',shininess:50,emissive:'#0a4c74'}),net.edges.length)
  const flash=new T.InstancedMesh(unit,new T.MeshBasicMaterial({color:'#ffffff'}),net.edges.length*7)
  flash.instanceMatrix.setUsage(T.DynamicDrawUsage);flash.frustumCulled=false
  const lineDefs:{a:T.Vector3;v:T.Vector3;thickness:number;len:number}[]=[]
  const m=new T.Matrix4(),p=new T.Vector3(),dim=new T.Vector3()
  for(const [i,e] of net.edges.entries()){
    const a=pos(n[e.a]),b=pos(n[e.b]),v=b.clone().sub(a),len=v.length()
    const normal=v.clone().normalize()
    const q=new T.Quaternion().setFromUnitVectors(YAXIS,normal)
    const thickness=.88+e.diameter*.0033
    lineDefs.push({a,v,thickness,len})
    m.compose(a.clone().lerp(b,.5),q,new T.Vector3(thickness,len,thickness))
    tubes.setMatrixAt(i,m);tubes.setColorAt(i,azure)
    for(const u of [.14,.5,.86]){
      const at=a.clone().lerp(b,u)
      const wide=u===.5?1.8:1.22
      body.beam(at.clone().addScaledVector(normal,-.62).toArray(),at.clone().addScaledVector(normal,.62).toArray(),thickness*wide,u===.5?'#508997':fg)
      if(u===.5){
        body.cyl(at.x,at.y+2,at.z,.34,3,'#abb8c0')
        body.cyl(at.x,at.y+3.5,at.z,1.63,.48,'#e67b3f')
        body.cyl(at.x,at.y+3.81,at.z,.64,.18,'#6e503b')
      }
    }
  }
  const coverage=paint(128,128,c=>{
    const g=c.createRadialGradient(64,64,0,64,64,64)
    g.addColorStop(0,'rgba(255,255,255,.83)');g.addColorStop(.30,'rgba(255,255,255,.57)')
    g.addColorStop(.68,'rgba(255,255,255,.17)');g.addColorStop(1,'rgba(255,255,255,0)')
    c.fillStyle=g;c.fillRect(0,0,128,128)
  })
  const halo:T.Mesh<T.PlaneGeometry,T.MeshBasicMaterial>[]=[]
  const rings:T.Mesh<T.TorusGeometry,T.MeshBasicMaterial>[]=[]
  for(const node of n){
    const a=pos(node)
    body.cyl(a.x,a.y,a.z,node.id===14?4.3:2.65,4.4,'#80a0b6',true)
    body.cyl(a.x,a.y+2.42,a.z,2.96,.56,'#173d56',true)
    body.cyl(a.x,a.y+2.80,a.z,2.45,.31,'#dce9e9',true)
    body.cyl(a.x,a.y+3.06,a.z,1.92,.18,'#265168',true)
    const h=new T.Mesh(new T.PlaneGeometry(1,1),new T.MeshBasicMaterial({color:0xff9338,map:coverage,transparent:true,depthWrite:false}))
    h.rotation.x=-Math.PI/2
    h.position.set(a.x,-10.96,a.z)
    halo.push(h);body.root.add(h)
    const ring=new T.Mesh(new T.TorusGeometry(4,.45,6,48),new T.MeshBasicMaterial({color:'#82daff'}))
    ring.position.set(a.x,a.y+3.22,a.z);ring.rotation.x=-Math.PI/2
    rings.push(ring);body.root.add(ring)
  }
  const spray=new T.InstancedMesh(unit,new T.MeshBasicMaterial({color:'#baf4ff'}),90)
  const rng=generator(72)
  const drops=Array.from({length:90},()=>({a:rng()*6.283,v:.57+rng()*.55,d:2+rng()*6,o:rng()}))
  spray.frustumCulled=false
  const root=new T.Group()
  const tap=new T.Group()
  const orange=new T.MeshPhongMaterial({color:0xff872e,specular:'#f8dfc1',shininess:52,emissive:'#742c00'})
  const wheel=new T.Mesh(new T.TorusGeometry(3.27,.52,8,40),orange)
  wheel.rotation.x=-Math.PI/2
  tap.add(wheel)
  for(let j=0;j<3;j++){
    const spoke=new T.Mesh(new T.BoxGeometry(.48,.44,6.4),orange)
    spoke.rotation.y=j*Math.PI/3
    tap.add(spoke)
  }
  const dot=new T.Mesh(new T.SphereGeometry(.71,10,8),new T.MeshBasicMaterial({color:'#ffffed'}))
  dot.position.x=3.28
  tap.add(dot)
  const indicator=new T.Mesh(new T.TorusGeometry(5.4,.34,6,56),new T.MeshBasicMaterial({color:'#ffcf48'}))
  indicator.rotation.x=-Math.PI/2
  tap.add(indicator)
  root.add(body.finish(),tubes,flash,spray,tap)
  let target=0,spinning=0,last=0
  const specks=new Float32Array(net.edges.length)
  let leaks:number[]=[]
  const tint=new T.Color()
  function set(input:Display){
    const {summary:b,selected,reveal,view}=input
    const result=reveal?input.state.result:null
    const exact=result&&view==='compare'?(input.repaired?result.repair:result.truth):null
    const preview=(input.valve&&view!=='city')?input.state.pending?.restricted:null
    const valve=selected!==null&&input.state.pending?net.probes[selected].valve:null
    tap.visible=valve!==null
    if(valve!==null){
      const def=lineDefs[valve]
      tap.position.copy(def.a).addScaledVector(def.v,.5)
      tap.position.y+=4.23
      indicator.material.color.set(preview?'#ff8747':'#fff3b5')
    }
    target=preview?Math.PI*2.25:0
    if(!input.motion||!tap.visible)spinning=target
    leaks=exact?(exact.sites??[exact.site,exact.secondary]).filter(i=>i>=0):[]
    spray.visible=leaks.length>0
    flash.visible=input.flow
    const pressures=exact?.pressure??preview?.pressure??b.pressure
    for(const [i,edge] of net.edges.entries()){
      const flow=exact?.flow[i]??preview?.flow[i]??b.flow[i]
      specks[i]=flow
      const psi=pressures[edge.b]
      const measure=selected===null?null:net.probes[selected]
      const highlighted=measure?.valve===i||measure?.meters.includes(i)
      const risk=Math.max(b.location[edge.a]||0,b.location[edge.b]||0)
      tint.copy(azure).lerp(turquoise,T.MathUtils.clamp((psi-364)/29,0,1))
      if(view==='inference'||view==='compare')tint.lerp(amber, Math.sqrt(risk))
      if(highlighted)tint.lerp(white,.5)
      if(preview){
        const shift=flow-b.flow[i]
        tint.lerp(shift>0?mint:amber,Math.min(.86,Math.sqrt(Math.abs(shift))*.78))
        if(i===valve)tint.copy(amber)
      }
      if(input.repaired&&risk<.5)tint.lerp(mint,.42)
      tubes.setColorAt(i,tint)
    }
    tubes.instanceColor!.needsUpdate=true
    for(let i=0;i<halo.length;i++){
      const score=b.location[i]||0
      const focused=selected===i
      const actual=leaks.includes(i)
      const fixed=input.repaired&&result?.verification?.fixed.includes(i)
      const on=view==='compare'||view==='inference'
      halo[i].visible=on&&score>.002
      halo[i].scale.setScalar(34+49*Math.sqrt(score))
      halo[i].material.opacity=Math.min(actual?.48:.71,.14+.72*Math.sqrt(score))
      halo[i].material.color.set(actual?'#ff5049':'#ff8731')
      rings[i].material.color.set(actual?'#ff645e':fixed?'#24fcbe':focused?'#ffffff':on&&score>.13?'#fda444':'#55b8d4')
      rings[i].scale.setScalar(focused||actual?1.75:1.02)
    }
  }
  function update(time:number){
    const dt=Math.min(.1,time-last)
    last=time
    if(!root.visible)return
    if(tap.visible){
      spinning=T.MathUtils.lerp(spinning,target,1-Math.exp(-dt*4))
      tap.rotation.y=spinning
      indicator.scale.setScalar(1+.09*Math.sin(time*4.7))
    }
    if(flash.visible)for(const [i,{a,v,len,thickness}] of lineDefs.entries()){
      const q=specks[i]
      const speed=Math.sign(q)*(3+Math.sqrt(Math.abs(q))*4)/len
      const count=Math.abs(q)<.02?0:Math.max(2,Math.floor(len/11))
      for(let j=0;j<7;j++){
        const place=T.MathUtils.euclideanModulo(time*speed+j/Math.max(count,1),1)
        p.copy(a).addScaledVector(v,place);p.y+=thickness
        dim.setScalar(j<count ? .38+Math.min(.48,.14*Math.sqrt(Math.abs(q))):.00001)
        flash.setMatrixAt(i*7+j,m.compose(p,identity,dim))
      }
    }
    flash.instanceMatrix.needsUpdate=true
    if(spray.visible){
      for(let i=0;i<drops.length;i++){
        const drop=drops[i],t=(time*drop.v+drop.o)%1
        const dest=n[leaks[i%leaks.length]]
        p.set(dest.x+Math.cos(drop.a)*drop.d*t,-dest.depth*2+2+47*t*(1-t)-6*t,dest.z+Math.sin(drop.a)*drop.d*t)
        dim.setScalar(.15+(1-t)*.42)
        spray.setMatrixAt(i,m.compose(p,identity,dim))
      }
      spray.instanceMatrix.needsUpdate=true
    }
  }
  tubes.computeBoundingSphere()
  return {root,set,update,tubes}
}
