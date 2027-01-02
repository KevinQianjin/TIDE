import {useEffect,useState} from 'react'
import {ChevronLeft,RotateCcw} from 'lucide-react'
import type {Txt} from './model'
import {inlets} from './storm'
import {StormSample} from './StormSample'
import studyUrl from '../../experiments/crew-layouts.json?url'
import otherJets from '../../experiments/crew-other-jets.json'
import './crewLayouts.css'

type CrewPlan='outlet'|'ready'
type Props={t:Txt;plan:CrewPlan;compare:(k:CrewPlan)=>void;back:()=>void}
type Study=typeof import('../../experiments/crew-layouts.json')
const outfall=inlets.at(-1)!
function signed(n:number){
 const amount=Math.abs(n)
 const precision=amount>0&&amount<.001?(amount<.0001?5:4):3
 return (n>0?'+':n<0?'−':'')+amount.toFixed(precision)
}
const position=({x,z}:{x:number;z:number})=>({left:(x+140)/2.8+'%',top:(z+96)/2.24+'%'})

// Keep the experiment's aggregate out of the city startup bundle.
export function CrewLayouts(props:Props){
 const {t,back}=props
 const [study,load]=useState<Study>()
 const [attempt,retry]=useState(0)
 const [failed,fail]=useState(false)
 useEffect(()=>{
   const controller=new AbortController()
   fetch(studyUrl,{signal:controller.signal}).then(async response=>{
     if(!response.ok)throw Error('Layout data unavailable')
     const data:Study=await response.json()
     if(!data.layouts?.length||!data.layouts[0].partial?.length)throw Error('Missing layout results')
     if(!controller.signal.aborted)load(data)
   }).catch(()=>{if(!controller.signal.aborted)fail(true)})
   return ()=>controller.abort()
 },[attempt])
 if(study)return <LayoutStudy {...props} study={study}/>
 return <section className="delayStudy">
   <button className="studyLink" data-layout-back onClick={back}><ChevronLeft size={16}/>{t('疏通次序','Crew order')}</button>
   <p role="status">{failed?t('無法載入管網結果。','Couldn’t load the layout results.'):t('正在載入管網結果…','Loading layout results…')}</p>
   {failed&&<button className="studyLink" data-retry-layouts onClick={()=>{fail(false);retry(attempt+1)}}>{t('重試','Try again')}</button>}
 </section>
}

function LayoutStudy({t,plan:crewPlan,compare,back,study}:Props&{study:Study}){
 const {cases,layouts,options,thresholdM3}=study
 const original=layouts[0]
 const widths=[...new Set(layouts.map(l=>l.outletMm))]
 const [layout,setLayout]=useState(()=>{
   const width=Number(new URLSearchParams(location.search).get('outlet'))
   return layouts.find(l=>l.outletMm===width)??original
 })
 // The capacity rule belongs to this fixed-rain experiment only. Leave the
 // last timing study selection intact when returning from this comparison.
 const [useCapacity,setCapacity]=useState(()=>new URLSearchParams(location.search).get('plan')==='capacity')
 const plan=useCapacity?'capacity':crewPlan
 const {to,outletMm}=layout
 const [recovery,restore]=useState(()=>{
   const value=new URLSearchParams(location.search).get('recovery')
   return original.partial.find(r=>String(r.recoveredPct)===value)?.recoveredPct??100
 })
 const {together,outlet,[plan]:test}=layout.partial.find(r=>r.recoveredPct===recovery)??layout
 const check=otherJets.layouts.find(r=>r.outletMm===outletMm&&r.to.every((dest,i)=>dest===to[i]))
 const other=check&&(check.partial.find(r=>r.recoveredPct===recovery)??check)[plan]
 const lowerPeak=outlet.meanPeakCm<test.meanPeakCm
 const lowerSpill=outlet.meanSpillM3<test.meanSpillM3
 const changes=[...layout.partial.map(r=>({pct:r.recoveredPct,diff:r[plan].meanSpillM3-r.together.meanSpillM3})).reverse(),
   {pct:100,diff:layout[plan].meanSpillM3-layout.together.meanSpillM3}]
 const extent=Math.max(...changes.map(c=>Math.abs(c.diff)),.001)
 const flat=layout.partial.every(r=>([plan,'together'] as const).every(key=>
   r[key].meanSpillM3===layout[key].meanSpillM3&&r[key].meanPeakCm===layout[key].meanPeakCm))
 const scale=Math.max(...layouts.flatMap(({capacity:c})=>[c.outletCapacityM3s,c.outletBoundM3s]))
 const bar=(rate:number)=>({width:100*rate/scale+'%'})
 const {earlyByInlet,outletCapacityM3s:limit,outletBoundM3s:bound}=layout.capacity
 const early=earlyByInlet.flatMap((count,i)=>count?[inlets[i].code]:[])
 const labels={outlet:t('下游優先','Outlet first'),capacity:t('按容量','Capacity'),ready:t('就緒即開','As ready')}
 const comparable=layouts.filter(r=>r.outletMm===outletMm).map(r=>r.partial.find(a=>a.recoveredPct===recovery)??r)
 const anyPeak=comparable.filter(r=>r[plan].higherPeaks>0).length
 const meanPeak=comparable.filter(r=>r[plan].meanPeakCm>r.together.meanPeakCm).length
 function choose(links:number[],width:number){
   setLayout(layouts.find(l=>l.outletMm===width&&links.every((j,i)=>j===l.to[i]))!)
 }
 return <section className="delayStudy pipeLayouts" data-layout-study>
   <div className="delayNav">
     <button className="studyLink" data-layout-back autoFocus onClick={back}>
       <ChevronLeft size={16}/>{t('疏通次序','Crew order')}
     </button>
     <button className="studyLink" data-layout-reset disabled={layout===original&&recovery===100} onClick={()=>{setLayout(original);restore(100)}}>
       <RotateCcw size={15}/>{t('原管網','Original network')}
     </button>
   </div>
   <h3>{t('改變管網會怎樣？','What if the pipes change?')}</h3>
   <p className="layoutScenario" data-layout-scenario>
     <b>{t('固定情境 · 原降雨、額外等候 0 秒、原定疏通目標。','Fixed scenario · Original rain, 0 s extra delay, recorded targets.')}</b>{' '}
     {t('點選亮色井口改變流向。D11 是唯一出水口。不模擬回水，改接後不重新診斷堵塞。',
       'Select a bright inlet to redirect flow. D11 is the only outlet. No backwater is modelled. Diagnosis stays fixed when the pipes change.')}
   </p>
   <StormSample t={t}/>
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
     {t('曾安排提早疏通的井口','Scheduled early in at least one storm')} · <b>{early.join(' · ')||t('無','None')}</b>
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
   <div className="repairCurve">
     <div id="repairLabel">{t('D11 恢復的損失容量比例','D11 · Lost capacity restored')}</div>
     <p>{t('相對同步疏通的平均溢流量變化（m³）','Change in mean spill vs Together (m³)')}</p>
     <div role="group" aria-labelledby="repairLabel">
       {changes.map(({pct,diff})=>{
         const value=signed(diff)
         return <button key={pct} data-recovery={pct} data-more={diff>0} aria-pressed={recovery===pct}
           aria-label={pct+'% · '+value+' m³'} onClick={()=>restore(pct)}>
           <b>{pct}%</b>
           <i aria-hidden="true"><span style={{height:Math.abs(diff)*50/extent+'%'}}/></i>
           <strong>{value}</strong>
         </button>
       })}
     </div>
   </div>
   <div aria-live="polite" aria-atomic="true">
     <p className="repairEffect" data-repair-effect>
       {flat?t('這 '+cases+' 場暴雨中 D11 沒有溢流。疏通成效不影響兩方案的平均值。',
         'D11 never spilled in these '+cases+' storms. Changing its repair leaves each plan’s averages unchanged.'):
        recovery===0&&useCapacity&&limit<bound?t('只有 D11 提早動工，但未能恢復容量，結果與同步疏通相同。',
          'Only D11 was scheduled early. It regained no capacity, so both plans match.'):
        t('兩方案均恢復 D11 損失容量的 '+recovery+'%。負數代表溢流減少。',
          'Both plans restore '+recovery+'% of D11’s lost capacity. Negative values mean less spill.')}
     </p>
     {useCapacity&&<div className="layoutCapacity" data-insufficient={limit<bound}>
       <div>{t('D11 設計容量','D11 rating')}<i><b style={bar(limit)}/></i>
         <strong data-capacity>{limit.toFixed(3)} m³/s</strong></div>
       <div>{t('流入量上限','Max. inflow')}<i><b style={bar(bound)}/></i>
         <strong data-bound>{bound.toFixed(3)} m³/s</strong></div>
       <p>{limit<bound?t('流入量可能超過 D11 的容量。上游各隊等到同步疏通。','Inflow could exceed D11’s capacity. Upstream crews wait for the group.'):
         t('D11 設計容量足以承受流入量上限，實際容量視乎疏通成效。','D11’s rating covers the maximum inflow. Actual capacity depends on the repair.')}</p>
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
     <p className="layoutDelta" data-layout-delta>
       <b>{labels[plan]} {t('相對同步疏通','vs Together')}</b>
       <span>{t('平均溢流量 ','Mean spill ')}{signed(test.meanSpillM3-together.meanSpillM3)} m³</span>
       <span>{t('平均峰值 ','Mean peak ')}{signed(10*(test.meanPeakCm-together.meanPeakCm))} mm</span>
     </p>
     <p className="delayNote" data-layout-finding data-rise={test.higherPeaks+test.higherInlets+test.higherTotals>0}>
       {t('與同步疏通相比，'+test.higherPeaks+' 場積水峰值較高、'+test.higherTotals+' 場總溢流量較多、'+test.higherInlets+' 場個別井口溢流量較多。',
         'Compared with reopening together, '+test.higherPeaks+' of '+cases+' storms had a higher peak, '+test.higherTotals+' had more total spill and '+test.higherInlets+' had more spill at an inlet.')}
       {test.lowerTotalWithRise>0&&t('其中 '+test.lowerTotalWithRise+' 場總量減少，但個別井口溢流增加。',
         ' Total spill fell while local spill rose in '+test.lowerTotalWithRise+(test.lowerTotalWithRise===1?' storm.':' storms.'))}
     </p>
     {useCapacity&&(lowerPeak||lowerSpill)&&<p className="layoutTradeoff" data-tradeoff>
       {t('下游優先的'+(lowerPeak&&lowerSpill?'平均峰值和平均溢流量':lowerPeak?'平均峰值':'平均溢流量')+
         '較低，但有 '+outlet.higherInlets+' 場的個別井口溢流量高於同步疏通。',
         'Outlet first has '+(lowerPeak&&lowerSpill?'lower mean peak and spill':lowerPeak?'a lower mean peak':'lower mean spill')+
         ', but '+outlet.higherInlets+' storms have more spill at an inlet than with Together.')}
     </p>}
     {other&&<section className="jetCheck" data-jet-check data-risk={other.higherPeaks+other.higherTotals+other.higherInlets>0}>
       <h4>{t('另行核對 · 其餘 '+otherJets.cases+' 場暴雨','Separate check · '+otherJets.cases+' other storms')}</h4>
       <p>{t('原有連接，'+outletMm+' mm，恢復 '+recovery+'%。其中 '+otherJets.targeted+' 場派隊疏通 D11。',
         'Original connections, '+outletMm+' mm, '+recovery+'% recovery. Crews targeted D11 in '+otherJets.targeted+' cases.')}</p>
       <p>{t('「'+labels[plan]+'」相對「同步疏通」的增加場數',
         'Storms where '+labels[plan]+' exceeded Together')}</p>
       <dl>
         <div><dt>{t('積水峰值','Peak depth')}</dt><dd>{other.higherPeaks}</dd></div>
         <div><dt>{t('總溢流量','Total spill')}</dt><dd>{other.higherTotals}</dd></div>
         <div><dt>{t('個別井口','At an inlet')}</dt><dd>{other.higherInlets}</dd></div>
       </dl>
     </section>}
   </div>
   <details className="studySource">
     <summary>{t('比較方法和限制','How to read this comparison')}</summary>
     <p data-layout-frequency>{t('在相同管徑和恢復比例下，'+comparable.length+' 種佈局中有 '+anyPeak+' 種至少一場峰值較高，有 '+meanPeak+' 種平均峰值較高。每種佈局重用相同暴雨。',
       'At this diameter and repair level, '+anyPeak+' of '+comparable.length+' layouts had at least one higher storm peak. '+meanPeak+' had a higher mean peak. Every layout reuses the same storms.')}</p>
     <p>{t('設計流量只用來判斷能否提早開放，假設 D11 是唯一出水口。實際管網、回水或未完全疏通時沒有成效保證。',
       'This eligibility rule assumes one outlet at D11. It gives no guarantee for real networks, backwater or incomplete repairs.')}</p>
     <p>{t('0% 保留 D11 原有堵塞程度，100% 完全疏通。每欄均與相同成效下的同步疏通比較。各隊按原計劃行事，其他井口的疏通成效不變。',
       'At 0% D11 keeps its original blockage. At 100% it is fully cleared. Each bar compares with Together at the same repair level. Crew schedules and all other repairs stay fixed.')}</p>
     <p>{t('按容量方案假設各支管滿流，再加上每小時 '+study.maxRainMmH+' 毫米雨量產生的本地徑流，估算流入量上限。只有下游每段管道能承受此上限，且下游疏通隊均已就緒，才可提早開放。這是設計容量的比較，沒有量度實時流量。',
       'Capacity adds the rated flows of the incoming pipes and local runoff at '+study.maxRainMmH+' mm/h. This gives an upper bound on inflow. Every downstream pipe must have enough rated capacity and any downstream crews must be ready. The rule uses design ratings, with no live flow measurements.')}</p>
     <p>{t('下游優先只容許排水口附近的目標提早開放。就緒即開讓各隊準備好後即時恢復排水。疏通目標及最後完工時間相同。',
       'Outlet first lets only crews near the outfall reopen early. As ready lets each crew reopen independently. Repair targets and final completion times stay fixed.')}</p>
     <p>{t('比較其後 30 分鐘的峰值和溢流量。個別井口增加至少 '+thresholdM3+' m³ 才計入場數。此管網單井最大增幅為 '+test.worstRiseM3.toFixed(3)+' m³。',
       'Outcomes cover 30 minutes. A storm counts once if any inlet spills at least '+thresholdM3+' m³ more. The largest local increase was '+test.worstRiseM3.toFixed(3)+' m³.')}</p>
     <p>{t('每個管網從降雨開始重播，不重新推斷堵塞位置。另行核對只用原有連接，按每場記錄的派工時間起計。原城市和派工時間圖維持不變。',
       'Each network replays from the start of the rain. The separate check uses the original connections and each recorded dispatch time. No new diagnosis runs. The city and timing chart stay unchanged.')}</p>
     <code>experiments/crew_layouts.py</code>
   </details>
 </section>
}
