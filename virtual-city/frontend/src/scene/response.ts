import * as T from 'three'
import {Kit,type Point} from './kit'
import {inlets,type StormLayer} from '../storm'
import type {Climate} from './atmosphere'

// A portable pump on the upstream pavement. The same dispatch offset used in
// the simulation gates its arrival. Hoses are illustrative, not extra links in
// the hydraulic graph. The amber beacon shares the scene's motion clock.
export function mobilePump(air:Climate){
 const k=new Kit(undefined,false),b=k.box.bind(k),tube=k.beam.bind(k)
 const steel='#75828a',rubber='#1b2329',cream='#e5e4c8',body='#ffab17',black='#1d3139'
 const lamp=new T.ShaderMaterial({uniforms:{clock:air.u.uClock},
   vertexShader:'void main(){gl_Position=projectionMatrix*modelViewMatrix*instanceMatrix*vec4(position,1.);}',
   fragmentShader:`uniform float clock;
   void main(){
     float f=pow(max(0.,cos(clock*7.6)),6.);
     gl_FragColor=vec4(1.,.19+.55*f,.018+.28*f,1.);
     #include <colorspace_fragment>
   }`})
 k.material('warning',lamp)
 b(0,.525,0,2.37,.19,1.29,black)
 b(0,.661,0,2.22,.09,1.25,steel)
 b(.29,1.18,0,1.55,1.04,1.12,body)
 b(.29,1.69,0,1.56,.07,1.16,cream)
 b(-.71,1.09,0,.51,.79,1,black)
 for(const sign of [-1,1]){
   const z=sign*.694
   tube([.02,.705,z-.11],[.02,.705,z+.11],.32,rubber)
   tube([.02,.705,z-.116],[.02,.705,z+.116],.17,steel)
   tube([.02,.705,z-.12],[.02,.705,z+.12],.064,black)
   b(0,1.058,z,.81,.056,.32,steel)
   b(.52,1.34,sign*.568,.78,.45,.034,black)
   for(let i=0;i<7;i++)b(.52,1.15+i*.064,sign*.593,.74,.021,.04,steel)
   b(-.72,1.03,sign*.54,.49,.166,.04,body)
   for(const s of [-1,1])k.cyl(1.085*s,.99,sign*.61,.034,1.21,steel)
   tube([-1.085,1.59,sign*.61],[1.085,1.59,sign*.61],.036,steel)
   k.cyl(.87*sign,.47,0,.079,.16,black)
 }
 k.cyl(-.26,1.79,0,.092,.216,black)
 k.cyl(-.26,1.947,0,.082,.118,body,true,'warning')
 k.sign(.27,.916,.58,1.07,.242,'P · 145','#162929','#faebc4')
 for(const [x,z] of [[-1.5,.34],[1.7,-.3]]){
   b(x,.433,z,.37,.066,.37,black)
   k.shape('tip',x,.719,z,.165,.57,.165,'#ff5426')
   k.cyl(x,.72,z,.091,.092,cream,false,'flat')
 }
 const group=k.finish()
 function hose(points:Point[],diameter:number,colour:string){
   const curve=new T.CatmullRomCurve3(points.map(v=>new T.Vector3(...v)))
   const g=new T.TubeGeometry(curve,45,diameter,12,false)
   const mat=new T.MeshStandardMaterial({color:colour,metalness:.19,roughness:.55})
   group.add(new T.Mesh(g,mat))
 }
 hose([[-.7,1.02,.57],[-.82,.8,1.17],[-.37,.502,1.63],[1.52,.50,1.28],[2.36,.477,1.63],[3.16,.34,2.77],[3.66,.244,3.65]],.091,'#2378a1')
 hose([[-1.12,1.01,0],[-1.56,.85,-.36],[-2,.52,-.27],[-2.87,.48,.32],[-4.3,.48,.2],[-4.82,.4,-.45]],.084,'#253e51')
 group.name='Auxiliary pump · 145 L/s'
 group.visible=false
 return {group,set(layer?:StormLayer){
   const a=layer?.analysis
   group.visible=!!(a?.pumping&&layer?.surface&&a.target!==undefined)
   if(group.visible){
     const n=inlets[a!.target!]
     group.position.set(n.x-9.6,0,n.z-9.36)
   }
 }}
}
