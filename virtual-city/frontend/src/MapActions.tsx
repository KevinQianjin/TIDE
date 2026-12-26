import {useEffect,useState} from 'react'
import {CloudRain,Flag,LocateFixed,X,Droplets,ScanLine} from 'lucide-react'
import {conduits,inlets,rainCells,localRate} from './storm'
import {fmt,type Display,type Network,type Txt} from './model'

type Target={edge:boolean;id:number}
const key=({edge,id}:Target)=>(edge?'e':'n')+id

// Map annotations are local notes. Neither the diagnostic agent nor the
// judge receives a mark. Revisions within one investigation keep its notes.
export function useMarkers(scope:string){
 const [target,show]=useState<Target|null>(null)
 const [groups,store]=useState<Record<string,Target[]>>({})
 const marked=groups[scope]??[]
 const close=()=>show(null)
 useEffect(close,[scope])
 const toggle=(p:Target)=>store(previous=>{
   const active=previous[scope]??[]
   const items=active.some(q=>key(q)===key(p))?active.filter(q=>key(q)!==key(p)):[...active,p]
   const next={...previous,[scope]:items}
   // Bound memory when a kiosk is used for hours.
   if(Object.keys(next).length>20)delete next[Object.keys(next)[0]]
   return next
 })
 const clearMarks=()=>{close();store(prev=>({...prev,[scope]:[]}))}
 return {target,show,close,marked,toggle,clearMarks}
}

export type MapControl=ReturnType<typeof useMarkers>&{
 draft:number[]|null;levels?:Record<number,number>;editingLeak?:number|null;editing:boolean;enabled:boolean;choose:(p:Target)=>void
 rainfall:(i:number)=>void;blocked:(i:number)=>boolean;clog:(i:number)=>void
 scan:(i:number)=>void;leak:(i:number)=>void;rainAt:(x:number,z:number)=>void;focus:(i:number)=>void
}

export function Marks({actions:m,d,net,t,go}:{actions:MapControl;d:Display;net:Network;t:Txt;go:(n:string)=>void}){
 if(!m.enabled||d.following)return null
 const storm=d.storm
 const edges=storm?conduits:net.edges
 const nodes=storm?inlets:net.nodes
 const name=(q:Target)=>{
   const e=edges[q.id]
   return q.edge?nodes[e.a].code+' – '+nodes[e.b].code:nodes[q.id].code
 }
 const p=m.target
 const data=(a:Target)=>({'data-annotation':key(a),'data-node':a.edge?edges[a.id].a:a.id,'data-end':a.edge?edges[a.id].b:undefined})
 const selected=p&&m.marked.some(q=>key(q)===key(p))
 return <>
  {m.marked.map(q=>q.edge&&!edges[q.id]||!q.edge&&!nodes[q.id]?null:
   <div key={key(q)} {...data(q)} className="flagAnchor" data-priority="6">
     {q.edge&&<i className="markedPipe"/>}
     <button className="flagPin" data-flag={key(q)} aria-label={t('我的標記 ','My flag ')+name(q)} title={name(q)} onClick={()=>m.choose(q)}><Flag fill="currentColor" size={14}/></button>
   </div>)}
  {p&&(!p.edge||edges[p.id])&&<div key={'target-'+key(p)} {...data(p)} data-priority="7" className="noteAnchor">
    {p.edge&&<i className="pickedPipe"/>}
    <MapNote target={p} name={name(p)} marked={!!selected} {...{d,net,t,go}} actions={m}/>
  </div>}
 </>
}
function MapNote({actions:m,d,net,t,go,target:p,name,marked}:{actions:MapControl;d:Display;net:Network;t:Txt;go:(n:string)=>void;target:Target;name:string;marked:boolean}){
 const {state:s,storm}=d
 const edge=p.edge?(storm?conduits:net.edges)[p.id]:null
 const id=edge?edge.a:p.id
 const ends=edge&&!storm?[edge.a,edge.b].filter(i=>i<net.probes.length):[id]
 const [index,point]=useState(0)
 const k=ends[index]??id
 const code=(storm?inlets:net.nodes)[k].code
 const editable=!storm&&m.draft&&k<net.probes.length
 const configured=!!m.draft?.includes(k)
  const liveFlow=storm?(id===12?storm.frame.outflow:storm.frame.items[id].flow)*1000:0
 const numerical=d.reveal&&s.result?(d.repaired?s.result.repair:s.result.truth):d.summary
 const descriptor=storm?fmt(liveFlow,1)+' L/s'+(id===12?'':' · '+fmt(storm.frame.items[id].depth*100,1)+' cm'):
   edge?'Ø '+edge.diameter+' mm · '+fmt(Math.abs(numerical.flow[p.id]),2)+' L/s':k>=net.probes.length?t('入水口','Inlet'):fmt(numerical.pressure[k],1)+' kPa'
 const cells=storm?rainCells(storm.event):[]
 const here=cells.some(c=>c.site===id)
 const amount=storm&&id<12&&(cells.length||storm.event.gauges)?localRate(storm.event,inlets[id].x,inlets[id].z):null
 const rainAction=here?cells.length>1?t('移除雨心','Remove rain'):t('全區降雨','All areas'):cells.length?t('新增雨心','Add rain'):t('設為雨心','Rain centre')
 const flag=marked?t('取消標記','Unflag'):t('標記疑點','Flag issue')
 const close=m.close
 return <div role="group" data-map-note aria-label={name} className="mapNote" onKeyDown={e=>{if(e.key==='Escape'){e.preventDefault();close()}}}>
   <div className="mapHead">
    <button onClick={()=>go(String(k))} aria-label={t('定位 ','Focus ')+code}><span>{name}</span><LocateFixed size={14}/></button>
    <button data-note-close onClick={close} aria-label={t('關閉','Close')}><X size={17}/></button>
   </div>
   <p>{m.draft&&edge?'Ø '+edge.diameter+' mm':descriptor}{amount!==null&&<span className="localRate" data-local-rain={amount} title={t('此處雨量取重疊雨區中較強的雨勢','Local rainfall uses the strongest overlapping cell')}> · {fmt(amount,0)} mm/h</span>}</p>
    <div className="noteActions">
     <button data-mark aria-pressed={marked} onClick={()=>m.toggle(p)}><Flag size={14} fill={marked?'currentColor':'none'}/>{flag}</button>
     {editable&&<button data-set-leak aria-pressed={configured} onClick={()=>m.leak(k)}><Droplets size={15}/>{configured?t('移除漏點','Remove leak'):t('設為漏點','Set leak')}</button>}
     {storm&&id<12&&m.editing&&<button data-scan-here onClick={()=>{close();m.scan(id)}}><ScanLine size={15}/>{t('管內掃描','Inside')}</button>}
   </div>
   {storm&&id<12&&m.editing&&<div className="noteActions mapRain">
     <button data-centre-here aria-pressed={here} onClick={()=>m.rainfall(id)}><CloudRain size={14}/>{rainAction}</button>
     <button data-clog-here onClick={()=>m.clog(id)}>{m.blocked(id)?t('清除此處','Remove clog'):t('堵塞 75%','Block 75%')}</button>
   </div>}
   {!storm&&ends.length===2&&editable&&<div className="pipeEnds">
     {ends.map((v,i)=><button key={v} data-endpoint={net.nodes[v].code} aria-pressed={i===index} onClick={()=>point(i)}>{net.nodes[v].code}</button>)}
   </div>}
  </div>
}
