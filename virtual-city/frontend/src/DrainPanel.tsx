import {useState,useEffect,useMemo} from 'react'
import {DURATION,blocked,initialRain,lossAt,placeRain,routeRain,setLoss} from './storm'

export function useStorm(active:boolean){
 const [event,configure]=useState(initialRain)
 const [focus,aim]=useState(initialRain.site)
 const select=(k:number)=>{aim(k);configure(e=>placeRain(e,k,'pick'))}
 const [defaultLoss,setDefaultLoss]=useState(75)
 const [target,edit]=useState<number|null>(null)
 const points=blocked(event)
 const editing=target!==null&&points.some(p=>p.site===target)?target:null
 const level=editing===null?defaultLoss:lossAt(event,editing)
 // One tap adds a fault. A second tap removes it, even when a different
 // fault has focus. Selecting a slider target never toggles the fault.
 const chooseLoss=(site:number|null)=>{
   edit(site)
   if(site!==null)aim(site)
 }
 const toggleSite=(i:number)=>{
   const remove=!!lossAt(event,i)
   const next=setLoss(event,i,remove?0:defaultLoss)
   configure(next);aim(i)
   edit(remove?blocked(next).at(-1)?.site??null:i)
 }
 const changeLoss=(value:number)=>{
   if(editing!==null){
     const next=setLoss(event,editing,value)
     configure(next)
     if(!value)edit(blocked(next).at(-1)?.site??null)
   }else{
     const level=Math.max(1,value)
     setDefaultLoss(level)
     if(points.length)configure({...event,clog:points.some(p=>p.site===event.site)?level:0,
       points:points.map(p=>({...p,clog:level}))})
   }
 }
 const reset=()=>{
   configure(initialRain);aim(initialRain.site);edit(null);setDefaultLoss(75)
   above(false);time(180);play(false)
 }
 const [second,time]=useState(180)
 const [running,play]=useState(false)
 const [surface,above]=useState(false)
 const frames=useMemo(()=>active?routeRain(event):null,[event,active])
 const original=useMemo(()=>active?routeRain({site:10,clog:0,rain:event.rain,centre:event.centre,cells:event.cells}):null,[active,event.rain,event.centre,event.cells])
 useEffect(()=>{
    if(!active){play(false);above(false);return}
    if(!running)return
    const start=performance.now(),at=second
    const id=setInterval(()=>{
       const n=Math.floor(at+(performance.now()-start)*.02)
       time(Math.min(n,DURATION))
       if(n>=DURATION)play(false)
    },100)
    return ()=>clearInterval(id)
 },[active,running])
 const layer=useMemo(()=>frames?{frame:frames[second],event,focus,surface}:undefined,[frames,second,event,focus,surface])
 const seek=(n:number)=>{play(false);time(Math.min(DURATION,Math.max(0,Math.round(n))))}
 const toggle=()=>{if(second>=DURATION)time(0);play(!running)}
 return {editing,level,chooseLoss,changeLoss,toggleSite,defaultLoss,reset,surface,above,event,configure,focus,select,second,seek,running,toggle,frames,layer,reference:original?.[second]}
}
export type StormControls=ReturnType<typeof useStorm>
