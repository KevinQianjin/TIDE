import * as T from 'three'
import {type Display,type Network} from '../model'
import {inlets} from '../storm'
import {SWEEP_MS,EXPAND_MS} from '../useInspection'

const v=new T.Vector3()
const point=new T.Vector3()
const ease=(x:number)=>T.MathUtils.smoothstep(x,0,1)
const clamp=T.MathUtils.clamp
type Region={x:number;y:number}
export function districtLens(d:Display,cam:T.Camera,time:number){
 const progress=d.shot==='sweep'?ease(time/SWEEP_MS):1
 const move=d.motion&&d.shot==='sweep'
 const x=move?-78*Math.sin(2*Math.PI*progress):0
 const z=move?-61+progress*122-61*ease((progress-.79)/.21):0
 const widen=d.shot==='expand'&&d.motion?ease(time/EXPAND_MS):0
 const enter=move?.05+.95*ease(time/480):1
 return {anchor:point.set(x,-4,z).project(cam),enter,widen}
}

// Both endpoints and labels are projected from the same camera as the lens.
// The two overlapping south drain districts deliberately use different offsets.
export function districtLabels(app:HTMLElement,d:Display,net:Network,cam:T.Camera,w:number,h:number){
 const panel=app.querySelector<HTMLElement>('.districtOverlay')
 if(!panel||!d.district)return
 const sites=d.storm?inlets:net.nodes
 const points=sites.map(n=>{
   v.set(n.x,-1.6-n.depth*2,n.z).project(cam)
   return {x:Math.round(w*(.5+v.x*.5)),y:Math.round(h*(.5-v.y*.5))}
 })
 const strip=app.querySelector<HTMLElement>('.floatingInspector .island')
 const shelf=strip?.getBoundingClientRect().top??h-85
 const badge=panel.querySelector<HTMLElement>('.sweepStatus')!
 const top=badge.getBoundingClientRect().bottom+5
 const parts=Array.from(panel.querySelectorAll<HTMLElement>('.meterPair'))
 const width=parts[0]?.offsetWidth??82,height=parts[0]?.offsetHeight??39
 const reserved:Region[]=[]
 function place(node:HTMLElement,index:number){
   const [a,b]=d.district!.pairs[index].map(i=>points[i])
   const outer=d.storm&&index===4
   const cx=(a.x+b.x)*.5
   const cy=(a.y+b.y)*.5+(outer?height*.94:d.storm&&index===5?-height*.58:-height*.36)
   let score=Infinity,x=cx,y=cy
   const left=width/2+5,limit=height/2+4
   const consider=(tx:number,ty:number)=>{
     const X=Math.round(clamp(tx,left,w-left)),Y=Math.round(clamp(ty,top+limit,shelf-limit-6))
     const cost=(X-cx)**2+(Y-cy)**2+reserved.reduce((sum,a)=>sum+
       (Math.abs(a.x-X)<width+4&&Math.abs(a.y-Y)<height+3?1e6:0),0)
     if(cost<score){x=X;y=Y;score=cost}
   }
   consider(cx,cy)
   if(score>=1e6){
    for(let i=-4;i<=4;i++)for(let j=-4;j<=4;j++)consider(cx+i*(width+4)*.51,cy+j*(height+4)*.54)
    if(score>=1e6)for(let u=left;u<=w-left;u+=width+4)for(let z=top+limit;z<=shelf-limit;z+=height+4)consider(u,z)
   }
   reserved.push({x,y})
   node.style.transform='translate3d('+x+'px,'+y+'px,0) translate(-50%,-50%)'
   for(let k=0;k<2;k++){
      const p=k?b:a
      const r=node.children[k] as HTMLElement
      r.style.transform='rotate('+Math.atan2(p.y-y,p.x-x)+'rad) scaleX('+Math.hypot(p.x-x,p.y-y)+')'
      const dot=node.children[2+k] as HTMLElement
      if(dot.className==='meterDot')dot.style.transform='translate('+(p.x-x)+'px,'+(p.y-y)+'px)'
   }
 }
 parts.forEach(place)
}
