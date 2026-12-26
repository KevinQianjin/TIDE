import {fountain} from './waterJets'
import * as T from 'three'
import {Kit,type Point} from './kit'
import type {Climate} from './atmosphere'

export function lightTrim(air:Climate){
 const m=new T.MeshBasicMaterial()
 m.onBeforeCompile=s=>{
   s.uniforms.uNight=air.u.uNight
   s.fragmentShader='uniform float uNight;\n'+s.fragmentShader.replace('#include <opaque_fragment>', 'outgoingLight*=.86+3.9*uNight;\n#include <opaque_fragment>')
 }
 return m
}
export function landmarks(plane:T.Plane,air:Climate){
 const frame=new Kit(plane),carriage=new Kit(plane,false)
 for(const k of [frame,carriage])k.material('bulbs',lightTrim(air))
 const base=new T.Group()
 base.name='Tide Wheel · Ferry promenade'
 base.position.set(-34.5,0,122.4)
 base.rotation.y=Math.PI
 base.scale.setScalar(.84)
 const cream='#e4e5dc',steel='#abb4c0',navy='#1f4254'
 const wheelRadius=23,height=29
 const rib=carriage.beam.bind(carriage)
 frame.box(0,-1.27,0,61,3.1,18,'#686e72')
 frame.box(0,.39,0,61.2,.39,18.5,'#cec8b9')
 frame.box(0,-.04,13,8,1.35,12,'#868e98')
 frame.box(0,.676,13,8,.117,12,'#d2c4a6')
 frame.box(0,1.55,0,24,1.96,13,cream)
 frame.box(0,3.08,0,16,1.33,9,'#386580')
 frame.box(0,3.88,0,19,.36,10,'#eeeeec')
 frame.sign(0,2.87,6.68,12.5,2.4,'TIDE  WHEEL','#15495b','#feefe3')
 for(let d of [-1,1]){
   frame.beam([0,height,3.12*d],[13.8,1.35,8*d],.79,cream)
   frame.beam([0,height,3.12*d],[-13.8,1.35,8*d],.79,cream)
   frame.beam([-12,4.6,7.5*d],[12,4.6,7.5*d],.46,steel)
   frame.beam([-2.9,height-4.6,4*d],[2.9,height-4.6,4*d],.38,steel)
   for(let i=-29;i<30;i+=3){
      frame.cyl(i,1.16,8.75*d,.06,1.15,steel)
      if(i%2!==0)frame.cyl(i,1.72,d*8.76,.098,.12,'#ffd17d',false,'bulbs')
   }
   frame.box(0,1.7,d*8.75,60,.103,.09,'#fadca7',0,'bulbs')
 }
 frame.beam([0,height,-4],[0,height,4],1.36,navy)
 const steps=72
 const v=(i:number,r:number,z:number):Point=>[Math.cos(i*Math.PI*2/steps)*r,Math.sin(i*Math.PI*2/steps)*r,z]
 for(let j=0;j<steps;j++){
   for(let d of [-1,1]){
     const p=1.36*d
     rib(v(j,23,p),v(j+1,23,p),.153,cream)
     rib(v(j,21.9,p),v(j+1,21.9,p),.083,cream)
     rib(v(j,23,p),v(j+1,21.9,p),.056,steel)
     rib(v(j,23.28,p),v(j+1,23.28,p),.078,j%6<3?'#f6c6a6':'#6dcdfa','bulbs')
     if(j%2===0)rib([0,0,p*.6],v(j,22,p),.043,'#c0cccb')
     if(j%6===0)rib([0,0,p*1.1],v(j,22,p),.103,cream)
   }
   if(j%3===0)rib(v(j,23,-1.43),v(j,23,1.43),.132,steel)
 }
 const wheel=carriage.finish();wheel.position.y=height
 const cabins=new T.InstancedMesh(new T.SphereGeometry(1,16,10),new T.MeshPhongMaterial({color:'#245269',specular:0x86b8e2,shininess:45,clippingPlanes:[plane]}),24)
 const roof=new T.InstancedMesh(new T.CylinderGeometry(1.25,1.26,.24,14),new T.MeshLambertMaterial({color:'#bb443c',clippingPlanes:[plane]}),48)
 const lit=lightTrim(air);lit.clippingPlanes=[plane]
 const windows=new T.InstancedMesh(new T.CylinderGeometry(1.18,1.18,.52,16),lit,24)
 for(let j=0;j<24;j++)windows.setColorAt(j,new T.Color(j%2?'#edb781':'#52a3b6'))
 for(const m of [cabins,roof,windows]){m.frustumCulled=false;m.instanceMatrix.setUsage(T.DynamicDrawUsage)}
 base.add(frame.finish(),wheel,cabins,roof,windows)
 const transform=new T.Matrix4()
 const root=new T.Group()
 root.add(base)
 root.add(fountain(air))
 function update(t:number){
    const angle=t*Math.PI/82
    wheel.rotation.z=angle
    for(let j=0;j<24;j++){
      const a=angle+j*Math.PI*2/24
      const x=Math.cos(a)*wheelRadius,y=height+Math.sin(a)*wheelRadius-1.4
      cabins.setMatrixAt(j,transform.makeScale(1.17,1.42,1.14).setPosition(x,y,0))
      windows.setMatrixAt(j,transform.makeTranslation(x,y+.18,0))
      roof.setMatrixAt(j*2,transform.makeTranslation(x,y+.94,0))
      roof.setMatrixAt(j*2+1,transform.makeTranslation(x,y-.87,0))
    }
    for(const m of [cabins,roof,windows])m.instanceMatrix.needsUpdate=true
 }
 update(0)
 return {root,update}
}