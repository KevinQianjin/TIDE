import * as T from 'three'
import {type StormLayer,rainCells,peakRain,localRate} from '../storm'

// Draw isolines over the X-ray such that every contour and every rain
// streak is driven by the boundary field used for the transport solver.
// Geometry stays fixed while the user drags a slider or scrubs in time.
export function rainField(streaks:T.BufferGeometry,clock:{value:number}){
 const geo=new T.PlaneGeometry(318,218,82,56)
 geo.rotateX(-Math.PI/2)
 const measure=(g:T.BufferGeometry)=>{
   const attr=new T.BufferAttribute(new Float32Array(g.getAttribute('position').count),1)
   attr.setUsage(T.DynamicDrawUsage)
   g.setAttribute('exposure',attr)
   return attr
 }
 const level=measure(geo),streakPower=measure(streaks)
 const uniforms={clock,strength:{value:0}}
 const field=new T.Mesh(geo,new T.ShaderMaterial({
   transparent:true,blending:T.AdditiveBlending,depthWrite:false,uniforms,
   vertexShader:`attribute float exposure;varying float amount;varying vec2 loc;
     void main(){
       amount=exposure;loc=position.xz;
       gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);
     }`,
   fragmentShader:`varying float amount;varying vec2 loc;
     uniform float clock,strength;
     void main(){
       vec2 bounds=abs(loc)/vec2(159.,109.);
       float edge=1.-smoothstep(.85,1.,max(bounds.x,bounds.y));
       float w=smoothstep(.20,.96,amount);
       float iso=amount*5.8;
       float contour=1.-smoothstep(.25,1.35,abs(fract(iso)-.5)/max(fwidth(iso),.004));
       float arc=1.-smoothstep(.0,.072,abs(fract(amount+clock*.28)-.5));
       float dotField=1.-smoothstep(.055,.17,length(fract(loc/4.)-.5));
       float alpha=pow(amount,1.7)*.105+contour*.34+arc*.055+dotField*.17;
       vec3 colour=mix(vec3(.20,.48,1.),vec3(.56,.39,1.),w);
       colour=mix(colour,vec3(.61,.85,1.),contour*.34);
       gl_FragColor=vec4(colour,edge*w*alpha*(.42+.58*strength));
     }`
 }))
 field.name='Rain intensity contours'
 field.renderOrder=2
 field.position.y=.66
 field.frustumCulled=false
 let cached=''
 function apply({event,frame}:StormLayer){
   const centres=rainCells(event)
   const peak=peakRain(event)
   const zoned=centres.length>0||!!event.gauges
   field.visible=zoned&&frame.rain>0&&peak>0
   uniforms.strength.value=Math.min(1,frame.rain/126)
   const key=event.gauges?.join(':')||centres.map(c=>c.site+'@'+c.rain+'@'+c.at).join(',')||'uniform'
   if(key===cached)return
   cached=key
   const fill=(g:T.BufferGeometry,attr:T.BufferAttribute)=>{
     const pos=g.getAttribute('position')
     if(!zoned)attr.array.fill(1)
     else for(let i=0;i<pos.count;i++)attr.setX(i,peak?localRate(event,pos.getX(i),pos.getZ(i))/peak:0)
     attr.needsUpdate=true
   }
   if(zoned)fill(geo,level)
   fill(streaks,streakPower)
 }
 return {field,apply}
}
