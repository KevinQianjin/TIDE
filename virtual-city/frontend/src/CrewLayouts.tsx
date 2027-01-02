import {useState} from 'react'
import {ChevronLeft,RotateCcw} from 'lucide-react'
import type {Txt} from './model'
import {inlets} from './storm'
import study from '../../experiments/crew-layouts.json'
import './crewLayouts.css'

type CrewPlan='outlet'|'ready'
type Props={t:Txt;plan:CrewPlan;compare:(k:CrewPlan)=>void;back:()=>void}
const {cases,layouts,options,thresholdM3}=study
const original=layouts[0]
const widths=[...new Set(layouts.map(l=>l.outletMm))]
const scale=Math.max(...layouts.flatMap(({capacity:c})=>[c.outletCapacityM3s,c.outletBoundM3s]))
const bar=(rate:number)=>({width:100*rate/scale+'%'})
const outfall=inlets.at(-1)!
const position=({x,z}:{x:number;z:number})=>({left:(x+140)/2.8+'%',top:(z+96)/2.24+'%'})

export function CrewLayouts({t,plan:crewPlan,compare,back}:Props){
 const [layout,setLayout]=useState(()=>{
   const width=Number(new URLSearchParams(location.search).get('outlet'))
   return layouts.find(l=>l.outletMm===width)??original
 })
 // The capacity rule belongs to this fixed-rain experiment only. Leave the
 // last timing study selection intact when returning from this comparison.
 const [useCapacity,setCapacity]=useState(()=>new URLSearchParams(location.search).get('plan')==='capacity')
 const plan=useCapacity?'capacity':crewPlan
 const {to,outletMm,together}=layout
 const test=layout[plan]
 const lowerPeak=layout.outlet.meanPeakCm<test.meanPeakCm
 const lowerSpill=layout.outlet.meanSpillM3<test.meanSpillM3
 const {earlyByInlet,outletCapacityM3s:limit,outletBoundM3s:bound}=layout.capacity
 const early=earlyByInlet.flatMap((count,i)=>count?[inlets[i].code]:[])
 const labels={outlet:t('下游優先','Outlet first'),capacity:t('按容量','Capacity'),ready:t('就緒即開','As ready')}
 function choose(links:number[],width:number){
   setLayout(layouts.find(l=>l.outletMm===width&&links.every((j,i)=>j===l.to[i]))!)
 }
 return <section className="delayStudy pipeLayouts" data-layout-study>
   <div className="delayNav">
     <button className="studyLink" data-layout-back autoFocus onClick={back}>
       <ChevronLeft size={16}/>{t('疏通次序','Crew order')}
     </button>
     <button className="studyLink" data-layout-reset disabled={layout===original} onClick={()=>setLayout(original)}>
       <RotateCcw size={15}/>{t('原管網','Original network')}
     </button>
   </div>
   <h3>{t('改變管網會怎樣？','What if the pipes change?')}</h3>
   <p>{t('點選亮色井口改變流向。沿用 '+cases+' 場模擬的原降雨，不加派工延遲。',
     'Select a bright inlet to redirect flow. All '+cases+' simulated storms use the original rain and no extra delay.')}</p>
   <div className="spillMode">
     <span>{t('D11 出水管徑','D11 outlet')}</span>
     <div role="group" className="studyMetrics" aria-label={t('出水管直徑','Outlet diameter')}>
       {widths.map(w=><button key={w} data-outlet-mm={w} aria-pressed={outletMm===w}
         onClick={()=>choose(to,w)}>{w} mm</button>)}
     </div>
   </div>
   <div className="pipeGrid" role="group" aria-label={t('選擇管道流向','Choose flow directions')}>
     <svg viewBox="-140 -96 280 224" preserveAspectRatio="none" aria-hidden="true">
       <defs>
         <pattern id="layoutBlocks" x="-105" width="70" height="64" patternUnits="userSpaceOnUse">
           <rect x="6" y="6" width="58" height="52" rx="4" fill="#15394e"/>
           <path d="M11 11h18v18H11z M34 11h24v42H34z M11 34h18v19H11z" fill="#194359"/>
         </pattern>
       </defs>
       <path fill="url(#layoutBlocks)" d="M-140 -96H140V94H-140Z"/>
       <path fill="#164d66" stroke="#458ba7" d="M-140 94H-30V100H15V94H140V128H-140Z"/>
       {to.map((j,i)=>{
         const a=inlets[i],b=inlets[j]
         const angle=Math.atan2(b.z-a.z,b.x-a.x)*180/Math.PI
         const terminal=j===outfall.id
         const color=terminal?'#ffcf84':j!==original.to[i]?'#60f1d6':'#a8d2ea'
         return <g key={i} data-layout-pipe={a.code+'-'+b.code}>
           <line x1={a.x} y1={a.z} x2={b.x} y2={b.z} stroke={color} strokeOpacity=".75"
             strokeWidth={terminal?7*outletMm/original.outletMm:2.5}/>
           <path transform={`translate(${(a.x+b.x)/2} ${(a.z+b.z)/2}) rotate(${angle})`}
             d="M-3 -5L4 0L-3 5Z" fill={color}/>
         </g>
       })}
     </svg>
     {options.map((choices,i)=>{
       const a=inlets[i],changed=to[i]!==original.to[i]
       const rises=test.byInlet[i]
       const badge=rises>0?<b data-rise-at={a.code}>{rises}</b>:null
       const opened=useCapacity&&earlyByInlet[i]>0?earlyByInlet[i]:undefined
       if(choices.length===1)return <span key={i} data-early={opened} style={position(a)}>{a.code}{badge}</span>
       const next=choices.find(j=>j!==to[i])!
       return <button type="button" key={i} style={position(a)} data-redirect={a.code} data-early={opened} aria-pressed={changed}
         aria-label={a.code+' → '+inlets[to[i]].code+t('，改往 ',' · Redirect to ')+inlets[next].code+
           t('，溢流增加場數 ',' · Storms with more spill ')+rises}
         onClick={()=>choose(to.map((j,k)=>k===i?next:j),outletMm)}>{a.code}{badge}</button>
     })}
     <span className="pipeOut" style={position(outfall)}>{outfall.code}</span>
   </div>
   {useCapacity&&<p className="layoutKey" data-early-list>
     {t('曾提早疏通的井口','Opened early in at least one storm')} · <b>{early.join(' · ')||t('無','None')}</b>
   </p>}
   {(!useCapacity||test.higherInlets>0)&&<p className="layoutKey">{t('橙色數字代表該井口比同步疏通溢流更多的場數。',
     'Orange numbers count storms with more spill at that inlet than with Together.')}</p>}
   <div className="studyMetrics layoutPlans" role="group" aria-label={t('與同步疏通比較','Compare with reopening together')}>
     {(['outlet','capacity','ready'] as const).map(key=><button key={key} data-layout-plan={key}
       aria-pressed={plan===key} onClick={()=>{
         setCapacity(key==='capacity')
         if(key!=='capacity')compare(key)
       }}>{labels[key]}</button>)}
   </div>
   <div aria-live="polite" aria-atomic="true">
     {useCapacity&&<div className="layoutCapacity" data-insufficient={limit<bound}>
       <div>{t('D11 排水能力','D11 capacity')}<i><b style={bar(limit)}/></i>
         <strong data-capacity>{limit.toFixed(3)} m³/s</strong></div>
       <div>{t('流入量上限','Max. inflow')}<i><b style={bar(bound)}/></i>
         <strong data-bound>{bound.toFixed(3)} m³/s</strong></div>
       <p>{limit<bound?t('流入量可能超過 D11 的容量。上游各隊等到同步疏通。','Inflow could exceed D11’s capacity. Upstream crews wait for the group.'):
         t('D11 可承受最大流入量。上游各隊仍須核對沿途每段管道。','D11 can handle the maximum inflow. Crews still check every pipe downstream.')}</p>
     </div>}
     <table>
       <thead><tr><th scope="col">{t('同一管網','Same network')}</th>
         <th scope="col">{t('同步疏通','Together')}</th><th scope="col">{labels[plan]}</th></tr></thead>
       <tbody>
         <tr><th scope="row">{t('平均溢流量','Mean spill')}</th>
           <td>{together.meanSpillM3.toFixed(2)} m³</td><td>{test.meanSpillM3.toFixed(2)} m³</td></tr>
         <tr><th scope="row">{t('平均峰值','Mean peak')}</th>
           <td>{together.meanPeakCm.toFixed(3)} cm</td><td>{test.meanPeakCm.toFixed(3)} cm</td></tr>
       </tbody>
     </table>
     <p className="delayNote" data-layout-finding data-rise={test.higherPeaks+test.higherInlets+test.higherTotals>0}>
       {t('與同步疏通相比，'+test.higherPeaks+' 場積水峰值較高、'+test.higherTotals+' 場總溢流量較多、'+test.higherInlets+' 場個別井口溢流量較多。',
         'Compared with reopening together, '+test.higherPeaks+' of '+cases+' storms had a higher peak, '+test.higherTotals+' had more total spill and '+test.higherInlets+' had more spill at an inlet.')}
       {test.lowerTotalWithRise>0&&t('其中 '+test.lowerTotalWithRise+' 場總量減少，但個別井口溢流增加。',
         ' Total spill fell while local spill rose in '+test.lowerTotalWithRise+(test.lowerTotalWithRise===1?' storm.':' storms.'))}
     </p>
     {useCapacity&&(lowerPeak||lowerSpill)&&<p className="layoutTradeoff" data-tradeoff>
       {t('下游優先的'+(lowerPeak&&lowerSpill?'平均峰值和平均溢流量':lowerPeak?'平均峰值':'平均溢流量')+
         '較低，但有 '+layout.outlet.higherInlets+' 場的個別井口溢流量高於同步疏通。',
         'Outlet first has '+(lowerPeak&&lowerSpill?'lower mean peak and spill':lowerPeak?'a lower mean peak':'lower mean spill')+
         ', but '+layout.outlet.higherInlets+' storms have more spill at an inlet than with Together.')}
     </p>}
   </div>
   <details className="studySource">
     <summary>{t('比較方法和限制','How to read this comparison')}</summary>
     <p>{t('按容量方案假設各支管滿流，再加上每小時 '+study.maxRainMmH+' 毫米雨量產生的本地徑流，估算流入量上限。只有下游每段管道能承受此上限，且下游疏通隊均已就緒，才可提早開放。這是設計容量的比較，沒有量度實時流量。',
       'Capacity adds the rated flows of the incoming pipes and local runoff at '+study.maxRainMmH+' mm/h. This gives an upper bound on inflow. Every downstream pipe must have enough rated capacity and any downstream crews must be ready. The rule uses design ratings, with no live flow measurements.')}</p>
     <p>{t('下游優先只容許排水口附近的目標提早開放。就緒即開讓各隊準備好後即時恢復排水。疏通目標及最後完工時間相同。',
       'Outlet first lets only crews near the outfall reopen early. As ready lets each crew reopen independently. Repair targets and final completion times stay fixed.')}</p>
     <p>{t('比較其後 30 分鐘的峰值和溢流量。個別井口增加至少 '+thresholdM3+' m³ 才計入場數。此管網單井最大增幅為 '+test.worstRiseM3.toFixed(3)+' m³。',
       'Outcomes cover 30 minutes. A storm counts once if any inlet spills at least '+thresholdM3+' m³ more. The largest local increase was '+test.worstRiseM3.toFixed(3)+' m³.')}</p>
     <p>{t('每個管網從降雨開始重播，不重新推斷堵塞位置。原城市和派工時間圖維持不變。',
       'Each network replays from the start of the rain. No new diagnosis runs. Changes here leave the city and timing chart untouched.')}</p>
     <code>experiments/crew_layouts.py</code>
   </details>
 </section>
}
