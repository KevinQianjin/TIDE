import {useEffect,useState} from 'react'
import {ChevronLeft,ChevronRight,MapPin,Maximize2,Minimize2} from 'lucide-react'
import {type Display,type DispatchView,type DistrictView,type State,type Network,type Txt,fmt,leakSize} from './model'
import type {FloodState} from './flood'
import type {Shot} from './useInspection'
import {inlets,type StormLayer} from './storm'
import {streetDepth} from './flood'
import './surveyScene.css'

const shared=Array.from({length:7},(_,i)=>[2*i,2*i+1])
// Scene data is derived strictly from the sensor response. Neither view
// takes an editor draft, a noise seed or a reference to the hidden plant.
export function readDistrict(s:State,rain:FloodState|null,shot:Shot):DistrictView{
 const ready=shot!=='sweep'
 if(rain){
   const a=rain.agent
   return {pairs:a.pairs,values:ready?a.paired.map(values=>values[2]):[],
           gauges:ready?a.gauges[2]:undefined,trunk:ready?a.passive:undefined}
 }
 return {pairs:shared,values:ready?s.records[0]?.district??[]:[]}
}

export function makeDispatch(s:State,net:Network,storm:StormLayer|undefined,
    losses:number[]|undefined,before:boolean,selected:number):DispatchView|undefined{
 if(storm){
   const a=storm.analysis
   if(!a?.sites?.length||storm.focus>=0||!storm.surface)return
   const sites=a.sites
   const priority=sites.reduce((i,j)=>(losses?.[j]??0)>(losses?.[i]??0)?j:i)
   return {sites,focus:sites.includes(selected)?selected:priority,leaks:[],verified:!!a.outcome}
 }
 if(!s.service||s.recommended||!s.summary.siteGrades)return
 const r=s.result
 const sites=r?.truth.sites??(s.summary.stop?s.summary.location.flatMap((p,i)=>p>=.5?[i]:[]):[])
 if(!sites.length)return
 // Display approximation only. Until verification the scene has estimated
 // pressure and class marginals. True simulator discharge arrives after repair.
 const estimate=s.summary.siteGrades.map((p,i)=>sites.includes(i)?
    net.severity.reduce((q,c,k)=>q+c*p[k+1],0)*Math.sqrt(Math.max(0,s.summary.pressure[i])/9.80665):0)
 const leaks=r?(before?r.truth:r.repair).leaks:estimate
 const raw=r?.truth.leaks??estimate
 const priority=sites.reduce((i,j)=>raw[j]>raw[i]?j:i)
 return {sites,focus:sites.includes(selected)?selected:priority,leaks,verified:!!r,priorLeaks:raw}
}

export function DistrictMeters({d,net,t}:{d:Display;net:Network;t:Txt}){
 const data=d.district
 if(!data)return null
 const rain=!!d.storm
 const stations=rain?inlets:net.nodes
 const acquired=data.values.length>0
 return <div className="districtOverlay" data-survey={rain?'drains':'supply'} data-acquired={acquired} data-shot={d.shot}>
  {data.pairs.map(([a,b],i)=><div className="meterPair" key={i} data-pair={i}>
    <div className="meterArm"/><div className="meterArm"/><i className="meterDot"/><i className="meterDot"/>
    <div className="meterPlate">
     <b>{stations[a].code}<i/> {stations[b].code}</b>
     {acquired?<strong data-meter-reading={data.values[i]}>{fmt(data.values[i],rain?1:2)} <small>{rain?'mm':'L/s'}</small></strong>:
      <span role="img" aria-label={t('量測中','Measuring')}><i/><i/><i/><i/><i/><i/><i/></span>}
    </div>
   </div>)}
   <div className="sweepStatus" role="status">
    {!rain?<><b>J06</b>{t('分區流量','Shared flow')} · 7 {t('組','pairs')}</>:
     data.gauges&&data.trunk?<><b>{fmt(Math.max(...data.gauges),1)} mm/h</b><span>D04　{fmt(data.trunk[0],1)} cm</span>
      <span>D09　{fmt(data.trunk[1],1)} L/s</span><span>OUT　{fmt(data.trunk[2],1)} L/s</span></>:
     <><b>12 {t('個雨量計','rain gauges')}</b>{t('3 處主渠讀數 · 6 組雙井測試','3 trunk readings · 6 paired tests')}</>}
   </div>
 </div>
}

export function IncidentWindow({d,net,t,pinpoint,frame}:{d:Display;net:Network;t:Txt;pinpoint:(k:number)=>void;frame:()=>void}){
 const [large,enlarge]=useState(false)
 const toggle=()=>{enlarge(v=>!v);requestAnimationFrame(frame)}
 useEffect(()=>{if(!d.dispatch)enlarge(false)},[!!d.dispatch])
 useEffect(()=>{
    if(!large)return
    const esc=(e:KeyboardEvent)=>{
      if(e.key==='Escape'&&!document.querySelector('dialog[open]')){
        e.preventDefault();e.stopPropagation();enlarge(false);requestAnimationFrame(frame)
      }
    }
    window.addEventListener('keydown',esc,true)
    return ()=>window.removeEventListener('keydown',esc,true)
 },[large,frame])
 const result=d.dispatch
 if(!result)return null
 const {sites,focus:k,leaks,verified}=result
 const at=sites.indexOf(k),n=sites.length
 const next=(delta:number)=>pinpoint(sites[(at+delta+n)%n])
 const storm=d.storm
 const node=storm?inlets[k]:net.nodes[k]
 const p=d.state.summary.siteGrades?.[k]?.slice(1)??[]
 const grade=verified?d.state.result?.truth.levels?.[node.code]??-1:p.indexOf(Math.max(...p))
 const depth=storm?streetDepth(storm.analysis?.field,node.x,node.z):0
 const spill=storm?.frame.items[k].spill??0
 const flow=storm?spill*1000:leaks[k]
 const clear=verified&&(storm?!storm.analysis?.before&&!storm.analysis?.risk[k]:d.repaired&&flow<.0001)
 const title=clear?(storm?t('已疏通','Cleared'):t('已修復','Fixed')):storm?
    spill>.000001?t('沙井溢流','Overflow'):depth>.005?t('路面積水','Ponding'):t('沙井','Inlet'):
    leakSize(grade,t)+t('漏水',' leak')
 return <>
  <svg className="incidentLeader" aria-hidden="true"><path/><circle r="4"/></svg>
  <section className="incidentWindow" data-enlarged={large||undefined} data-incident={node.code} data-verified-scene={verified} data-water-flow={flow}
    aria-label={node.code+' · '+t('現場放大','Live detail')}>
   <header><MapPin size={15}/><b>{node.code}</b><strong>{title}</strong>
     {n>1&&<div><button onClick={()=>next(-1)} aria-label={t('上一處近景','Previous detail')} data-prev-incident><ChevronLeft/></button>
       <small>{at+1}/{n}</small>
       <button onClick={()=>next(1)} aria-label={t('下一處近景','Next detail')} data-next-incident><ChevronRight/></button></div>}
   </header>
   <div className="incidentViewport" data-window-view={node.code}>
     <button type="button" className="expandStreet" aria-pressed={large} onClick={toggle}
       aria-label={(large?t('縮小近景','Reduce street view'):t('放大近景','Enlarge street view'))+' '+node.code}>
        {large?<Minimize2/>:<Maximize2/>}<i className="frameCorner"/>
     </button>
   </div>
   <footer>
    <b>{storm?fmt(depth*100,1)+' cm':fmt(flow,2)+' L/s'}</b>
    <span className="authority">{verified?t('模擬複查','Simulated check'):t('AI 推演','AI simulation')}</span>
    <span className="vehicleStatus" data-queue data-language={d.cn?'zh':'en'} role="status"/>
   </footer>
  </section>
 </>
}
