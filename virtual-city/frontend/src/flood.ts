import {useCallback,useEffect,useMemo,useRef,useState} from 'react'
import {useInspection,type Progress} from './useInspection'
import type {StormFrame,StormLayer,RainCell} from './storm'

type Sensor='district'|'drawdown'|'level'|'flow'|'surface'|'outlet'|'scan'
type Sample={kind:Sensor;purpose:'district'|'locate'|'control'|'repeat';site:number;cost:number;seconds:number;at:number;unit:string;gain:number;expected:number[];sd:number[]}
export type Instrument=Sample['kind']
type Visit=Sample&{manual?:boolean;delta:number;reading:number[];posterior:number[]}
export type Quality='normal'|'weak'
type Inference={
  gauges:number[][];rainRates:number[];losses:number[];paired:number[][];pairs:number[][];seconds:number[];fixedCost:number
  multi?:boolean;points?:number[];centre?:number;intensity?:number;cells?:RainCell[]
  quality:Quality;status:'ready'|'investigating'|'located'|'clear'|'uncertain'|'conflict'
  confidence:number;threshold:number;best:number;posterior:number[];entropy:number;consistent:boolean
  count:number;maxVisits:number;budget:number;spent:number;at:number;limit:number;elapsed:number;anomaly:boolean
  passive:number[];baseline:number[];initial:number[];history:Visit[]
}
type Grid={nx:number;nz:number;dx:number;dz:number;cells:number[];wet:number;closed:number;affected:number}
export type FloodFrame=StormFrame&{maxDepth:number;wetArea:number;roadWater:number;hotspot:[number,number]}
export type Option={eligible?:boolean;completion?:number|null;remaining:number;residual:number;sites?:number[];id:string;kind:'clear'|'wait'|'pump';site:number;cost:number;delay:number;pumpDelay:number;peak:number
  interval:number[];band?:number[]|null;closed:number;roads:number;risk:number;score:number;exposure:number;pumped:number;spill:number;events:number[][];retained:number;members:number}
export type Tool = Pick<Sample,"kind"|"site"|"cost"|"seconds">&{key:number}
export type FloodState={
  service?:boolean;comparison?:FloodState["scene"]|null;exercise:boolean;instruments:Tool[]
  revision:number;episode:string;synthetic:true;phase:Progress['phase']
  agent:Inference;pending:Sample|null;geometry:Grid;selected:string|null
  scene:{step:number;frames:FloodFrame[];depths:string}
  forecast:{minimumCompletion:number;options:Option[];recommended:string;horizon:number;intervals:number[];eventThreshold:number}|null
  validation:{actualRain:number[];remaining:number[];afterLoss:number[];gaugeMae:number;flagged:number[];recheck:number[][];points?:{site:number;loss:number}[];clearedSites?:number[];site:number;loss:number;actual:Option;untreated:Option;error:number;matched:boolean|null;fieldMae:number;budget:number;cleared:boolean}|null
}
export type FloodField={blocked?:boolean[];nx:number;nz:number;dx:number;dz:number;depth:Float32Array;closed:number;affected:number;wet:number;sample:(x:number,z:number)=>number}
export type FloodLayer={wait?:boolean;tested?:number[];sites?:number[];field?:FloodField;risk:number[];active:number;current?:number;outcome?:boolean;film?:number;target?:number;pumping?:boolean;episode?:string;before?:boolean;forecasting?:boolean;located?:boolean;actual?:number[];remaining?:number[]}
export const hazardColours=['#44bfff','#ffe064','#ff933e','#ff464e','#c390ff']
export const riskClass=(p:number,checking=false)=>checking?4:p>=.8?3:p>=.45?2:p>=.06?1:0

// Average the same four receiving cells as the finite-volume solver.
export function streetDepth(field:FloodField|undefined,x:number,z:number){
 if(!field)return 0
 const a=field.dx*.5,b=field.dz*.5
 return (field.sample(x-a,z-b)+field.sample(x-a,z+b)+field.sample(x+a,z-b)+field.sample(x+a,z+b))/4
}

// Expand only the two adjacent samples. Both rendering and street actors
// consume this exact same interpolated grid in metres.
function decode(d:FloodState){
  const bytes=Uint8Array.from(atob(d.scene.depths),c=>c.charCodeAt(0))
  const packed=new DataView(bytes.buffer)
  const n=d.geometry.cells.length
  if(bytes.length!==2*n*d.scene.frames.length)throw Error('Incomplete surface grid')
  return (idx:number)=>packed.getUint16(2*idx,true)/1000
}
function interpolate(d:FloodState,read:ReturnType<typeof decode>,second:number){
  const {step,frames}=d.scene
  const pos=step?Math.min(frames.length-1,Math.max(0,second/step)):0
  const a=Math.floor(pos),b=Math.ceil(pos),v=pos-a
  const mix=(x:number,y:number)=>x+(y-x)*v
  const s=frames[a],e=frames[b]
  const {nx,nz,dx,dz,cells,closed,affected,wet}=d.geometry
  const depth=new Float32Array(nx*nz)
  const n=cells.length
  for(let i=0;i<n;i++)depth[cells[i]]=mix(read(a*n+i),read(b*n+i))
  const field:FloodField={nx,nz,dx,dz,depth,closed,affected,wet,sample:(x,z)=>{
    const col=Math.floor(x/dx+nx/2),row=Math.floor(z/dz+nz/2)
    return row<0||row>=nz||col<0||col>=nx?0:depth[row*nx+col]
  }}
  if(a===b)return {frame:s,field}
  const frame:FloodFrame={...s,second,rain:s.rain,
    items:s.items.map((m,i)=>{
      const r=e.items[i]
      return {capacity:mix(m.capacity,r.capacity),depth:mix(m.depth,r.depth),flow:mix(m.flow,r.flow),
        ratio:mix(m.ratio,r.ratio),spill:mix(m.spill,r.spill),stored:mix(m.stored,r.stored)}
    })}
  for(const k of ['stored','input','output','outflow','spill','spilled','maxDepth','wetArea','roadWater'] as const)frame[k]=mix(s[k],e[k])
  return {frame,field}
}

// Neutral geometry during the first solve. Never display supply readings
// or the manual laboratory's demonstration blockage while waiting.
export const emptyDrain:StormLayer={
  focus:-1,event:{site:-1,clog:0,rain:0},frame:{second:0,rain:0,inflow:0,outflow:0,input:0,output:0,stored:0,spill:0,spilled:0,
    items:Array.from({length:12},()=>({flow:0,capacity:0,stored:0,spill:0,ratio:0,depth:0}))}
}

// Surface sheen has a wetting/drying lag. This shading term never enters the
// water ledger. Integrate from frame 0 on every seek, independent of drag order.
function wetness(d:FloodState,t:number){
  const {frames,step}=d.scene
  const target=(r:number)=>Math.min(1,r/96)
  let wet=target(frames[0].rain)
  if(step)for(let i=1;i<frames.length&&(i-1)*step<t;i++){
    const next=target(frames[i].rain)
    const dt=Math.min(step,t-step*(i-1))
    wet=next+(wet-next)*Math.exp(-dt/(next>wet?56:610))
  }
  return wet
}

type Op='ready'|'drains'|'inspect'|'preview'|'repair'|'sync'
type Ticket={episode:string;revision:number;service?:boolean}
type Setup=import('./storm').StormEvent
const ticket=(s:Ticket)=>({episode:s.episode,revision:s.revision,service:!!s.service})
const progress=(s:FloodState|null):Progress|null=>s&&({
 episode:s.episode,revision:s.revision,phase:s.phase,count:s.agent.count
})

// Only the simulator receives the draft. Later commands carry no station,
// coordinates, intensity, severity, measurement or suggested answer.
export function useFlood(active:boolean,open:boolean,motion:boolean,closeNote:()=>void){
 const [state,update]=useState<FloodState|null>(null)
 const [second,seek]=useState(0)
 const [focus,select]=useState(-1)
 const [surface,above]=useState(false)
 const [busy,pending]=useState<Op|null>(null)
 const [error,failed]=useState<'stale'|'load'|null>(null)
 const [playing,play]=useState(false)
 const [before,compare]=useState(false)
 const [forecasting,explore]=useState(false)
 const gate=useRef(false),room=useRef<Ticket|null>(null)
 const network=useCallback((result=false,at=0)=>{
   play(false);seek(at);select(-1);above(result);compare(false);explore(false)
 },[])
 const request=useCallback(async(op:Op,option?:string,settings?:Setup):Promise<FloodState|null>=>{
   if(gate.current)return null
   gate.current=true
   pending(op);failed(null)
   try{
     if(op==='ready'||op==='sync'||!room.current){
       const status=await fetch('/api/flood/ready',{cache:'no-store'})
       if(!status.ok)throw Error('load')
       const info=await status.json() as Ticket
       room.current=ticket(info)
       if((op==='ready'||op==='sync')&&!info.service){update(null);network();return null}
     }
     const old=room.current!
     const sync=op==='sync'||op==='ready'
     const response=await fetch('/api/flood',sync?{cache:'no-store'}:{
       method:'POST',headers:{'Content-Type':'application/json'},
       body:JSON.stringify({op,expected:old.revision,episode:old.episode,option,settings})
     })
     if(!response.ok)throw Error(response.status===409?'stale':'load')
     const next=await response.json() as FloodState
     if(!next.service||next.exercise||op!=='drains'&&next.episode!==old.episode||
        !sync&&next.revision!==old.revision+1)throw Error('stale')
     room.current=ticket(next)
     update(next)
     if(op==='preview'){play(false);compare(false)}
     else if(op!=='inspect'||next.phase!=='checking')network(!!next.forecast,next.validation?next.forecast?.horizon:0)
     return next
   }catch(e){
     play(false);failed((e as Error).message==='stale'?'stale':'load');return null
   }finally{pending(null);gate.current=false}
 },[network])
 const check=useInspection({motion,current:progress(state),enabled:active&&open&&!error,busy:!!busy,
    read:async()=>progress(await request('inspect')),onResume:()=>{closeNote();network()}})
 const stop=useCallback(()=>{check.stop();play(false)},[check.stop])
 useEffect(()=>{
   if(active&&!room.current&&!gate.current&&!error)void request('ready')
   if(!active||!open)play(false)
   const pause=()=>{if(document.hidden)play(false)}
   document.addEventListener('visibilitychange',pause)
   window.addEventListener('pagehide',pause)
   return()=>{document.removeEventListener('visibilitychange',pause);window.removeEventListener('pagehide',pause)}
 },[active,open,request,error])
 const auto=check.auto
 const horizon=state?.forecast?.horizon??1800
 useEffect(()=>{
   if(!active||!open||!playing||!state?.forecast)return
   const started=performance.now(),from=second>=horizon?0:second
   const timer=window.setInterval(()=>{
     const v=Math.min(horizon,from+Math.round((performance.now()-started)*.09))
     seek(v)
     if(v>=horizon)play(false)
   },100)
   return()=>window.clearInterval(timer)
 },[active,open,playing,state,horizon])
 const view=useMemo(()=>state&&before&&state.comparison?{...state,scene:state.comparison}:state,[state,before])
 const read=useMemo(()=>view?decode(view):null,[view])
 const snap=useMemo(()=>view&&read?interpolate(view,read,second):null,[view,read,second])
 const chosen=state?.forecast?.options.find(o=>o.id===state.selected)
 const inspecting=auto&&check.shot==='network'&&active&&open&&state?.pending?state.pending.site:-1
 const sites=useMemo(()=>{
   if(!state?.forecast)return undefined
   const confirmed=state.agent.status==='located'?state.agent.points??[]:[]
   const actual=state.validation?.points?.map(p=>p.site)??[]
   return [...new Set([...confirmed,...actual])].sort((a,b)=>a-b)
 },[state])
 const layer=useMemo<StormLayer|undefined>(()=>{
   if(!active||!state||!view||!snap)return
   const {frame,field}=snap
   const target=forecasting&&!before&&chosen&&chosen.kind!=='wait'?chosen.site:undefined
   const checked=state.validation
   const wait=state.agent.count===0
   const tested=state.agent.history.filter(h=>h.site>=0).map(h=>h.site)
   let risk=wait?Array(13).fill(0) as number[]:state.agent.posterior
   const actual=checked?.points?.map(p=>p.site)??[]
   if(checked)risk=risk.map((_,i)=>+(before||forecasting?actual:checked.remaining).includes(i))
   if(target!==undefined&&chosen&&second>chosen.delay)risk=risk.map((p,i)=>
     checked?+(checked.remaining.includes(i)):(chosen.sites??[target]).includes(i)?+(chosen.id==='jet'&&state.agent.losses[i]>65):p)
   const gauges=wait?Array(12).fill(0) as number[]:checked?.actualRain??state.agent.rainRates
   return {frame,focus:inspecting>=0?inspecting:focus,surface,
     event:{rain:Math.max(...gauges),clog:0,site:-1,gauges},
     analysis:{wait,tested,sites,risk,active:inspecting,field,film:wetness(view,second),current:second,episode:state.episode,target,
        before,forecasting,located:state.agent.status==='located',actual,remaining:checked?.remaining,
         pumping:forecasting&&!before&&chosen?.kind==='pump'&&second>=chosen.pumpDelay,outcome:!!checked}}
 },[active,state,snap,view,focus,surface,inspecting,before,chosen,second,sites,forecasting])
 function start(e:Setup){
   return check.launch(async()=>progress(await request('drains',undefined,e)))
 }
 function repair(){
   if(check.phase!=='located'||check.locked||!chosen||error||document.hidden)return
   closeNote();stop()
   void request('repair')
 }
 function reset(){
   if(gate.current)return
   stop();network();update(null);failed(null)
 }
 function street(i=-1){
   closeNote()
   // Entering a street or moving through time is always operator initiated.
   explore(true);above(true);select(i)
 }
 function ground(){
   closeNote();stop()
   if(surface){above(false);select(-1)}
   else street()
 }
 function scrub(v:number){
   if(!forecasting)street()
   play(false);seek(v)
 }
 function playback(){
   if(!forecasting)street()
   play(!playing)
 }
 function flip(){
   closeNote();play(false);compare(!before)
 }
 return {state,busy,error,auto,stop,playing,check,chosen,sites,inspecting,focus,select,surface,layer,
   second,horizon,frame:snap?.frame,field:snap?.field,request,repair,reset,before,start,
   street,ground,scrub,playback,flip,forecasting,network}
}
export type FloodControls=ReturnType<typeof useFlood>
