import {useCallback,useEffect,useLayoutEffect,useRef,useState} from 'react'

export type Progress={
  episode:string
  revision:number
  count:number
  phase:'checking'|'located'|'verified'
}
export type Phase='setup'|'checking'|'paused'|'located'|'verified'
export type Shot='city'|'sweep'|'readings'|'expand'|'network'
export const CITY_MS=1350,SWEEP_MS=3150,METERS_MS=2050,EXPAND_MS=660,VISIT_MS=1810
type Visit=()=>Promise<Progress|null>
type Props={motion:boolean;enabled:boolean;busy:boolean;current:Progress|null;read:Visit;onResume?:()=>void}

// Supply and drains both use this clock. One acknowledged HTTP transition
// advances exactly one measured visit. Neither timer can authorize a repair.
export function useInspection({motion,enabled,busy,current,read,onResume}:Props){
 const [active,setActive]=useState<Progress|null>(null)
 const [cut,shoot]=useState<{episode:string;count:number;shot:Shot}|null>(null)
 const [resting,rest]=useState(false)
 const pending=useRef(false)
 const generation=useRef(0)
 const release=useRef(0)
 const progress=useRef<{key:string;elapsed:number}>({key:'',elapsed:0})
 const actions=useRef({read,onResume})
 useLayoutEffect(()=>{actions.current={read,onResume}})
 const stop=useCallback(()=>{generation.current++;setActive(null)},[])
 const locked=resting||busy
 const revision=current?.revision,episode=current?.episode,count=current?.count??0
 const eligible=enabled&&current?.phase==='checking'
 const matched=active!==null&&active.episode===episode&&active.revision===revision&&active.count===count
 const auto=eligible&&!!active&&(matched||pending.current)
 const initial:Shot=count===0?'city':count===1?'readings':'network'
 const shot:Shot=!eligible?'network':cut?.episode===episode&&cut?.count===count?cut.shot:initial
 const phase:Phase=!current?'setup':current.phase!=='checking'?current.phase:auto?'checking':'paused'

 useLayoutEffect(()=>{
   if(!enabled||active&&!pending.current&&(!matched||!eligible))stop()
 },[enabled,matched,active,eligible,stop])
 useEffect(()=>{
   const hide=()=>{if(document.hidden)stop()}
   document.addEventListener('visibilitychange',hide)
   window.addEventListener('pagehide',stop)
   return()=>{
     document.removeEventListener('visibilitychange',hide)
     window.removeEventListener('pagehide',stop)
     generation.current++
     window.clearTimeout(release.current)
   }
 },[stop])

 const submit=useCallback(async(work:Visit,previous:Progress|null)=>{
   if(pending.current||document.hidden)return false
   const id=generation.current
   pending.current=true
   rest(true)
   window.clearTimeout(release.current)
   try{
     const next=await work()
     if(!next){stop();return false}
     if(generation.current!==id||document.hidden)return true
     const consistent=previous?next.episode===previous.episode&&next.revision===previous.revision+1&&
       next.count===previous.count+1:next.count===0
     if(consistent&&next.phase==='checking')setActive(next)
     else stop()
     return true
   }catch{
     // The transport reports the error. Never spend a second reading on retry.
     stop();return false
   }finally{
     pending.current=false
     // Avoid a double tap on Pause activating a newly appeared confirmation.
     release.current=window.setTimeout(()=>rest(false),360)
   }
 },[stop])
 const launch=useCallback((setup:Visit)=>{
   if(!enabled||current||locked||pending.current||document.hidden)return Promise.resolve(false)
   generation.current++
   return submit(setup,null)
 },[enabled,current,locked,submit])
 const toggle=useCallback(()=>{
   if(active){stop();return}
   if(!eligible||!current||locked||pending.current||document.hidden)return
   actions.current.onResume?.()
   generation.current++
   setActive(current)
 },[active,eligible,current,locked,stop])
 useEffect(()=>{
   if(!auto||!matched||busy||!active||pending.current)return
   const id=generation.current
   // Measure active time in the current view. Pause keeps the same
   // camera and the paid readings. Acknowledgement of a visit selects the
   // next view. A timer cannot reveal a sensor sample ahead of its response.
   const key=[active.episode,active.revision,count,shot].join('/')
   const previous=progress.current.key===key?progress.current.elapsed:0
   const begin=performance.now()
   let next:Shot|null=null
   let dwell=motion?VISIT_MS:580
   if(shot==='city'){next='sweep';dwell=motion?CITY_MS:350}
   if(shot==='sweep')dwell=motion?SWEEP_MS:1000
   if(shot==='readings'){next=motion?'expand':'network';dwell=motion?METERS_MS:1180}
   if(shot==='expand'){next='network';dwell=motion?EXPAND_MS:0}
   const timer=window.setTimeout(()=>{
     if(id!==generation.current||document.hidden)return
     if(next)shoot({episode:active.episode,count,shot:next})
     else void submit(actions.current.read,active)
   },Math.max(0,dwell-previous))
   return()=>{
     window.clearTimeout(timer)
     progress.current={key,elapsed:previous+Math.max(0,performance.now()-begin)}
   }
 },[auto,matched,active,busy,submit,motion,count,shot])
 return {phase,shot,auto,launch,toggle,stop,locked}
}
export type Inspection=ReturnType<typeof useInspection>
