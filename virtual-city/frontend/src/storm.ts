// One network description drives the public lab, the blind diagnostic bank
// and the synthetic judge. No candidate index is stored in this public file.
import geometry from '../../app/harbour/flood/network.json'
export const RAIN_END=480
export const DURATION=900
export const ROUGHNESS=geometry.roughness
export const SHAFT_AREA=geometry.shaftArea
const {to:route,diameters,catchments,coefficients}=geometry
export const inlets=Array.from({length:13},(_,i)=>{
  if(i===12)return {id:i,code:'OUT',x:geometry.outfall[0],z:geometry.outfall[1],depth:geometry.outfall[2]}
  const x=geometry.x[i%4],z=geometry.z[Math.floor(i/4)]
  const depth=geometry.depthBase+Math.floor(i/4)*geometry.depthStep+geometry.offsets[i%4]
  return {id:i,code:'D'+String(i+1).padStart(2,'0'),x,z,depth}
})
export function hydraulicSection(d:number,ratio:number,slope:number){
  // Circular segment area and wetted perimeter. Cap at full-pipe conveyance
  // in the routing table to avoid treating surcharge as extra capacity.
  const theta=2*Math.acos(1-2*Math.max(0,Math.min(1,ratio)))
  const area=d*d*(theta-Math.sin(theta))/8
  const perimeter=theta*d/2
  const radius=perimeter>0?area/perimeter:0
  const q=area*Math.pow(radius,2/3)*Math.sqrt(slope)/ROUGHNESS
  return {area,q}
}
export const conduits=route.map((b,a)=>{
  const from=inlets[a],to=inlets[b]
  const length=Math.hypot(to.x-from.x,to.z-from.z)
  const slope=(to.depth-from.depth)/length
  const diameter=diameters[a]
  const full=hydraulicSection(diameter,1,slope).q
  const rating=Array.from({length:101},(_,i)=>{
    const h=diameter*i/100
    const {area,q}=hydraulicSection(diameter,i/100,slope)
    return {volume:area*length+SHAFT_AREA*h,q:Math.min(full,q)}
  })
  const pipeVolume=rating[100].volume
  const max=pipeVolume+SHAFT_AREA*(from.depth-diameter)
  const area=catchments[a],factor=coefficients[a]
  return {a,b,diameter,length,slope,full,rating,pipeVolume,max,area,factor}
})
export type Blockage={clog:number;site:number}
export type RainCell={site:number;rain:number;at?:[number,number]}
export type StormEvent=Blockage&{rain:number;points?:Blockage[];centre?:number;cells?:RainCell[];gauges?:number[]}
export const rainCells=(e:StormEvent):RainCell[]=>e.cells?.length?e.cells:e.centre===undefined||e.centre===12?[]:[{site:e.centre,rain:e.rain}]
export const peakRain=(e:StormEvent)=>e.gauges?Math.max(...e.gauges):Math.max(e.rain,...(e.cells??[]).map(c=>c.rain))
export function localRate(e:StormEvent,x:number,z:number){
  if(e.gauges){
    // After sealing only the interpolated rain gauges drive graphics. The
    // raw editing coordinates and original precipitation never come back.
    const a=Math.min(3,Math.max(0,(x+105)/70)),b=Math.min(2,Math.max(0,(z+64)/64))
    const i=Math.min(2,Math.floor(a)),j=Math.min(1,Math.floor(b)),g=e.gauges
    const row=(r:number)=>g[4*r+i]*(1-a+i)+g[4*r+i+1]*(a-i)
    return row(j)*(1-b+j)+row(j+1)*(b-j)
  }
  if(!e.cells?.length)return e.rain*rainScale(e.centre,x,z)
  let rate=0
  for(const cell of e.cells)rate=Math.max(rate,cell.rain*rainScale(cell.site,x,z,cell.at))
  return rate
}
export function setIntensity(e:StormEvent,rain:number):StormEvent{
  return {...e,rain,cells:e.cells?.map(c=>c.site===e.centre?{...c,rain}:c)}
}
// Pick an existing cell to change the slider target. The location menu
// relocates the selected cell, while the map can add or remove a cell.
export function placeRain(e:StormEvent,site:number,mode:'pick'|'move'|'toggle'):StormEvent{
  const cells=rainCells(e),active=cells.find(c=>c.site===site)
  if(site===12)return {...e,centre:12,cells:undefined}
  if(active&&mode!=='toggle')return {...e,rain:active.rain,centre:site}
  if(mode==='pick')return e
  if(active){
    const rest=cells.filter(c=>c.site!==site)
    const fallback=rest.find(c=>c.site===e.centre)??rest[0]
    return {...e,centre:fallback?.site??12,rain:fallback?.rain??e.rain,cells:rest.length?rest:undefined}
  }
  const kept=mode==='toggle'?cells:cells.filter(c=>c.site!==e.centre)
  return {...e,centre:site,cells:[...kept,{site,rain:e.rain}].sort((a,b)=>a.site-b.site)}
}
export const blocked=(e:StormEvent)=>e.points??(e.clog?[{site:e.site,clog:e.clog}]:[])
export const lossAt=(e:StormEvent,i:number)=>e.points?.find(p=>p.site===i)?.clog??(e.site===i?e.clog:0)
export function setLoss(e:StormEvent,site:number,clog:number):StormEvent{
  const points=blocked(e).filter(p=>p.site!==site)
  if(clog)points.push({site,clog})
  return {...e,site,clog,points:points.sort((a,b)=>a.site-b.site)}
}
export function catchment(x:number,z:number){
  let distance=Infinity,nearest=0
  for(let i=0;i<12;i++){
    const r=(x-inlets[i].x)**2+(z-inlets[i].z)**2
    if(r<distance){nearest=i;distance=r}
  }
  return nearest
}
export function dropRain(e:StormEvent,x:number,z:number):StormEvent{
  const site=catchment(x,z),all=rainCells(e)
  const rain=all.find(c=>c.site===site)?.rain??e.rain
  const cell:RainCell={site,rain,at:[x,z]}
  return {...e,centre:site,rain,cells:[...all.filter(c=>c.site!==site),cell].sort((a,b)=>a.site-b.site)}
}
export function rainScale(centre:number|undefined,x:number,z:number,at?:[number,number]){
  if(centre===undefined||centre===12)return 1
  const c=at?{x:at[0],z:at[1]}:inlets[centre]
  return .12+.88*Math.exp(-((x-c.x)**2+(z-c.z)**2)/(2*65**2))
}
export type DrainValue={depth:number;ratio:number;flow:number;capacity:number;spill:number;stored:number}
export type StormFrame={second:number;rain:number;inflow:number;outflow:number;input:number;output:number;stored:number;spill:number;spilled:number;items:DrainValue[]}
export type StormLayer={analysis?:import('./flood').FloodLayer;surface?:boolean;frame:StormFrame;event:StormEvent;focus:number}
export const initialRain:StormEvent={rain:90,clog:0,site:10,points:[]}
function state(i:number,vol:number,clog:number){
  const pipe=conduits[i]
  const {diameter,pipeVolume,rating,full}=pipe
  const capacity=full*(1-clog/100)
  if(vol>=pipeVolume)return {depth:diameter+(vol-pipeVolume)/SHAFT_AREA,ratio:1,flow:capacity,capacity}
  let lo=0,hi=100
  while(hi-lo>1){
    const mid=(hi+lo)>>1
    if(rating[mid].volume<=vol)lo=mid
    else hi=mid
  }
  const a=rating[lo],b=rating[hi]
  const u=(vol-a.volume)/(b.volume-a.volume)
  const ratio=(lo+u)*.01
  const gravity=a.q+u*(b.q-a.q)
  return {depth:diameter*ratio,ratio,flow:gravity*(1-clog/100),capacity}
}
export function routeRain(event:StormEvent):StormFrame[]{
  const {rain,clog,site}=event
  if(!Number.isFinite(rain)||!Number.isFinite(clog)||rain<0||rain>180||clog<0||clog>100||
    !Number.isInteger(site)||site<0||site>=conduits.length)throw Error('Invalid storm boundary')
  const points=blocked(event)
  if(points.some(p=>!Number.isInteger(p.site)||p.site<0||p.site>=12||!Number.isFinite(p.clog)||p.clog<=0||p.clog>100)||
    new Set(points.map(p=>p.site)).size!==points.length||
    event.centre!==undefined&&(!Number.isInteger(event.centre)||event.centre<0||event.centre>12)||
    event.points&&clog!==(event.points.find(p=>p.site===site)?.clog??0))throw Error('Invalid storm points')
  const cells=event.cells
  if(cells?.length&&(!cells.some(c=>c.site===event.centre&&c.rain===rain)||
    cells.some(c=>!Number.isInteger(c.site)||c.site<0||c.site>=12||!Number.isInteger(c.rain)||c.rain<0||c.rain>180)||
    cells.some(c=>c.at&&(c.at.length!==2||!c.at.every(Number.isInteger)||Math.abs(c.at[0])>140||Math.abs(c.at[1])>96||catchment(...c.at)!==c.site))||
    new Set(cells.map(c=>c.site)).size!==cells.length))throw Error('Invalid storm cells')
  const peak=peakRain(event)
  const runoff=conduits.map((e,i)=>localRate(event,inlets[i].x,inlets[i].z)*e.area*e.factor/3600000)
  const volumes=conduits.map(()=>0)
  const masks=conduits.map((_,i)=>lossAt(event,i))
  const frames:StormFrame[]=[]
  let input=0,output=0,spilled=0
  // One-second explicit volume routing. Outflow at time t is available to
  // the receiving manhole at t+1, independent of node ordering.
  for(let s=0;s<=DURATION;s++){
    const raining=s>0&&s<=RAIN_END
    const incoming=runoff.map(q=>raining?q:0)
    const inflow=incoming.reduce((a,b)=>a+b,0)
    input+=inflow
    const transfers=volumes.map((v,i)=>Math.min(v,state(i,v,masks[i]).flow))
    let outflow=0,stored=0,spill=0
    for(const {a,b} of conduits){
      if(b===12)outflow+=transfers[a]
      else incoming[b]+=transfers[a]
    }
    const items=conduits.map((pipe,i)=>{
      const water=volumes[i]-transfers[i]+incoming[i]
      const loss=Math.max(0,water-pipe.max)
      volumes[i]=Math.min(pipe.max,water)
      spill+=loss;stored+=volumes[i]
      return {...state(i,volumes[i],masks[i]),flow:transfers[i],spill:loss,stored:volumes[i]}
    })
    output+=outflow;spilled+=spill
    frames.push({second:s,rain:raining?peak:0,inflow,outflow,input,output,stored,spill,spilled,items})
  }
  return frames
}
export const mmss=(s:number)=>String(Math.floor(s/60)).padStart(2,'0')+':'+String(s%60).padStart(2,'0')
