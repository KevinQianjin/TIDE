import {useState} from 'react'
import {ChevronLeft,RotateCcw} from 'lucide-react'
import type {Txt} from './model'
import {inlets} from './storm'
import study from '../../experiments/crew-layouts.json'
import './crewLayouts.css'

type Plan='outlet'|'ready'
type Props={t:Txt;plan:Plan;compare:(k:Plan)=>void;back:()=>void}
const {cases,layouts,options,thresholdM3}=study
const original=layouts[0]
const widths=[...new Set(layouts.map(l=>l.outletMm))]
const outfall=inlets.at(-1)!
const position=({x,z}:{x:number;z:number})=>({left:(x+140)/2.8+'%',top:(z+96)/2.24+'%'})

export function CrewLayouts({t,plan,compare,back}:Props){
 const [layout,setLayout]=useState(original)
 const {to,outletMm,together}=layout
 const test=layout[plan]
 const label=plan==='outlet'?t('下游優先','Outlet first'):t('就緒即開','As ready')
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
       if(choices.length===1)return <span key={i} style={position(a)}>{a.code}{badge}</span>
       const next=choices.find(j=>j!==to[i])!
       return <button type="button" key={i} style={position(a)} data-redirect={a.code} aria-pressed={changed}
         aria-label={a.code+' → '+inlets[to[i]].code+t('，改往 ',' · Redirect to ')+inlets[next].code+
           t('，溢流增加場數 ',' · Storms with more spill ')+rises}
         onClick={()=>choose(to.map((j,k)=>k===i?next:j),outletMm)}>{a.code}{badge}</button>
     })}
     <span className="pipeOut" style={position(outfall)}>{outfall.code}</span>
   </div>
   <p className="layoutKey">{t('橙色數字代表該井口比同步疏通溢流更多的場數。',
     'Orange numbers count storms with more spill at that inlet than with Together.')}</p>
   <div className="studyMetrics" role="group" aria-label={t('與同步疏通比較','Compare with reopening together')}>
     <button data-layout-plan="outlet" aria-pressed={plan==='outlet'} onClick={()=>compare('outlet')}>{t('下游優先','Outlet first')}</button>
     <button data-layout-plan="ready" aria-pressed={plan==='ready'} onClick={()=>compare('ready')}>{t('就緒即開','As ready')}</button>
   </div>
   <div aria-live="polite" aria-atomic="true">
     <table>
       <thead><tr><th scope="col">{t('同一管網','Same network')}</th>
         <th scope="col">{t('同步疏通','Together')}</th><th scope="col">{label}</th></tr></thead>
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
   </div>
   <details className="studySource">
     <summary>{t('比較方法和限制','How to read this comparison')}</summary>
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
