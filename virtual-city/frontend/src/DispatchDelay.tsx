import {useLayoutEffect,useRef,useState} from 'react'
import {ChartLine,ChevronDown,ChevronLeft,ChevronRight,Map as MapIcon,Minus,Plus,RotateCcw,Users} from 'lucide-react'
import {CrewLayouts} from './CrewLayouts'
import {SpillFinding,SpillMap,useSpillMap} from './SpillMap'
import {CrewOrder} from './CrewOrder'
import type {Txt} from './model'
import {StormSample} from './StormSample'
import result from '../../experiments/dispatch-delay.json'
import rain from '../../experiments/dispatch-rain.json'
import './dispatchDelay.css'

const {cases,firstFinishSeconds,lastFinishSeconds}=result
const original={...result,intensityPercent:100}
const settings=[original,...rain.variants]
const durations=[...new Set(settings.map(v=>v.rainEndSeconds))].sort((a,b)=>a-b)
const intensities=[...new Set(settings.map(v=>v.intensityPercent))].sort((a,b)=>b-a)
const last=result.delays.at(-1)!.extraSeconds
const step=result.delays[1].extraSeconds
type Metric='meanPeakCm'|'meanSpillM3'
// Each metric keeps one vertical scale across all rain settings, including flat curves.
function ceiling(metric:Metric,unit:number){
 const drops=settings.flatMap(v=>v.delays.map(d=>v.noRepair[metric]-d[metric]))
 return Math.ceil(Math.max(unit,...drops)/unit)*unit
}
const scales={meanPeakCm:ceiling('meanPeakCm',.2),meanSpillM3:ceiling('meanSpillM3',2)}
const x=(s:number)=>100*s/last
const clock=(s:number)=>Math.floor(s/60)+':'+String(s%60).padStart(2,'0')

export function DispatchDelay({t,start,back}:{t:Txt;start:'delay'|'spill'|'crews'|'layouts';back:()=>void}){
 const [view,open]=useState(start)
 const layoutLink=useRef<HTMLButtonElement>(null)
 const lastView=useRef(view)
 useLayoutEffect(()=>{
   if(lastView.current==='layouts')layoutLink.current?.focus()
   lastView.current=view
 },[view])
 const mapped=view==='spill',crews=view==='crews',chart=view==='delay'
 const [extra,choose]=useState(start==='delay'?60:0)
 const [plan,compare]=useState<'outlet'|'ready'>('outlet')
 const [metric,setMetric]=useState<Metric>('meanPeakCm')
 const [rainEndSeconds,setEnd]=useState(original.rainEndSeconds)
 const [intensity,setIntensity]=useState(original.intensityPercent)
 const spill=useSpillMap(rainEndSeconds,intensity,extra)
 if(view==='layouts')return <CrewLayouts t={t} plan={plan} compare={compare} back={()=>open('crews')}/>
 const selected=settings.find(v=>v.rainEndSeconds===rainEndSeconds&&v.intensityPercent===intensity)!
 const {delays,noRepair}=selected
 const top=scales[metric]
 const y=(v:number)=>100*(1-v/top)
 const line=delays.map(r=>x(r.extraSeconds)+','+y(noRepair[metric]-r[metric])).join(' ')
 const row=delays[extra/step]
 const higher='higherPeaks' in row?row.higherPeaks??0:0
 const drop=noRepair[metric]-row[metric]
 const seconds=t(extra+' 秒',extra+' s')
 const finish=clock(firstFinishSeconds+extra)+'–'+clock(lastFinishSeconds+extra)
 const edge=rainEndSeconds-firstFinishSeconds
 const crossover=delays.some(r=>r.extraSeconds===edge)
 const meanMm=((noRepair.meanPeakCm-row.meanPeakCm)*10).toFixed(3)
 const headline=metric==='meanPeakCm'?drop.toFixed(3)+' cm':drop.toFixed(2)+' m³'
 const metrics=[
   [t('平均峰值','Mean peak'),noRepair.meanPeakCm.toFixed(3)+' cm',row.meanPeakCm.toFixed(3)+' cm'],
   [t('平均溢流量','Mean spill'),noRepair.meanSpillM3.toFixed(2)+' m³',row.meanSpillM3.toFixed(2)+' m³'],
   [t('殘留堵塞總數','Total clogs left'),noRepair.clogsLeft,row.clogsLeft]
 ]
 const slider=<input type="range" min={0} max={last} step={step} value={extra} data-delay
   aria-label={t('額外等候時間，秒','Extra dispatch delay in seconds')}
   aria-valuetext={chart?seconds+', '+headline:seconds} onChange={e=>choose(e.target.valueAsNumber)}/>
 return <section className="delayStudy" data-delay-study data-mapped={mapped||undefined} data-crew={crews||undefined}>
   <div className="delayNav">
     <button className="studyLink" data-delay-back autoFocus onClick={back}>
       <ChevronLeft size={16}/>{t('逐場比較','Storms')}
     </button>
     <button className="studyLink" data-toggle-order onClick={()=>open(crews?'delay':'crews')}>
       {crews?<ChartLine size={16}/>:<Users size={16}/>}
       {crews?t('派工時間圖','Timing chart'):t('疏通次序','Crew order')}
     </button>
     <button className="studyLink" data-toggle-spill onClick={()=>open(mapped?'delay':'spill')}>
       {mapped?<ChartLine size={16}/>:<MapIcon size={16}/>}
       {mapped?t('派工時間圖','Timing chart'):t('井口溢流圖','Inlet map')}
     </button>
   </div>
   <h3>{crews?t('哪些井口先疏通？','Which pipes reopen first?'):
     mapped?t('哪些井口的溢流量改變了？','Where does spill change?'):
     t('如果延遲派工會怎樣？','What if crews leave later?')}</h3>
   {crews?<p>{t('重播 '+cases+' 場模擬。疏通目標及最後完工時間相同，只改變各井口恢復排水的時間。',
     'Replay '+cases+' simulated storms. Only the order of reopening changes. Targets and final completion times stay fixed.')}</p>:
     mapped?<SpillFinding t={t} moved={spill.row.lessTotalWithIncrease}/>:
     <p>{t('從限額檢查決定等待的時刻起，改變 '+cases+' 場模擬的餘下降雨。各場的疏通計劃維持不變。',
       'Change the rain after the limited policy decides to wait. All '+cases+' simulated storms keep their original repair plans.')}</p>}
   {crews&&<button className="studyLink" data-open-layouts ref={layoutLink} onClick={()=>open('layouts')}>
     {t('試改管網佈局','Try a different pipe layout')}<ChevronRight size={16}/>
   </button>}
   <StormSample t={t}/>
   <div className="delayRain">
     <label>{t('餘下降雨時間','Rain left (min:sec)')}
       <span className="studySelect">
         <select data-rain-duration value={rainEndSeconds} onChange={e=>setEnd(Number(e.target.value))}>
           {durations.map(s=><option key={s} value={s}>{clock(s)}</option>)}
         </select><ChevronDown size={15} aria-hidden="true"/>
       </span>
     </label>
     <label>{t('原雨強百分比','Rain intensity')}
       <span className="studySelect">
         <select data-rain-intensity value={intensity} onChange={e=>setIntensity(Number(e.target.value))}>
           {intensities.map(p=><option key={p} value={p}>{p}%</option>)}
         </select><ChevronDown size={15} aria-hidden="true"/>
       </span>
     </label>
     <button data-rain-reset disabled={selected===original}
       onClick={()=>{setEnd(original.rainEndSeconds);setIntensity(original.intensityPercent)}}>
       <RotateCcw size={15} aria-hidden="true"/>{t('原降雨','Original rain')}
     </button>
   </div>
   {chart&&<>
   <p className="delayAssumption" data-timing>
     {t('固定派工方案，每 '+step+' 秒預先模擬一次。最早在 '+firstFinishSeconds+' 秒完成。'+
       (crossover?'多等 '+edge+' 秒，剛好在 '+rainEndSeconds+' 秒雨停時完成。':'雨停時間為 '+rainEndSeconds+' 秒。')+
       '這是模擬條件，並非實際派工時限。',
       'Fixed plan, precomputed in '+step+' s steps. Earliest clearance is '+firstFinishSeconds+' s. '+
       (crossover?'At +'+edge+' s it coincides with rain ending at '+rainEndSeconds+' s. ':'Rain ends at '+rainEndSeconds+' s. ')+
       'This simulation sets no real dispatch deadline.')}
   </p>
   <div className="delayReadout">
     <div className="studyMetrics" role="group" aria-label={t('比較指標','Chart metric')}>
       <button data-peak-curve aria-pressed={metric==='meanPeakCm'} onClick={()=>setMetric('meanPeakCm')}>
         {t('積水峰值','Peak depth')}
       </button>
       <button data-spill-curve aria-pressed={metric==='meanSpillM3'} onClick={()=>setMetric('meanSpillM3')}>
         {t('溢流量','Spill volume')}
       </button>
     </div>
     <span>{t('比不疏通平均減少','Mean reduction vs no repair')}
       <strong data-reduction>{headline}</strong>
     </span>
   </div>
   <div className="delayGraph">
     <div className="delayScale" aria-hidden="true">
       {[top,top/2,0].map(v=><span key={v}>{Number(v.toFixed(2))}</span>)}
     </div>
     <div className="delayArea">
       <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
         <defs><linearGradient id="delayFill" x1="0" x2="0" y1="0" y2="1">
           <stop stopColor="#6af3db" stopOpacity=".32"/><stop offset="1" stopColor="#6af3db" stopOpacity="0"/>
         </linearGradient></defs>
         <polygon fill="url(#delayFill)" points={'0,100 '+line+' 100,100'}/>
         <polyline fill="none" points={line} stroke="#6af3db" strokeWidth="2.5" vectorEffect="non-scaling-stroke"/>
       </svg>
       <div className="delayCursor" style={{left:x(extra)+'%'}} aria-hidden="true">
         <i style={{top:y(drop)+'%'}}/>
       </div>
       {slider}
       <div className="delayTicks" aria-hidden="true">
         {delays.filter(r=>r.extraSeconds%30===0).map(r=><span key={r.extraSeconds}>{r.extraSeconds}s</span>)}
       </div>
     </div>
   </div>
   </>}
   <div className="delayAdjust">
     <button aria-label={t('減少等候時間','Decrease delay')} data-delay-less disabled={!extra} onClick={()=>choose(extra-step)}>
       <Minus size={17}/>
     </button>
     <span>{t('額外等候','Extra delay')} <b data-extra>{seconds}</b>{!chart&&slider}</span>
     <button aria-label={t('增加等候時間','Increase delay')} data-delay-more disabled={extra===last} onClick={()=>choose(extra+step)}>
       <Plus size={17}/>
     </button>
   </div>
   {crews?<CrewOrder t={t} end={rainEndSeconds} intensity={intensity} extra={extra} plan={plan} compare={compare}/>:
     mapped?<SpillMap t={t} state={spill}/>:<>
   <div className="delayTimes">
     <span>{t('完成疏通','Clearance')} <b data-finish>{finish}</b></span>
     <span>{t('雨停','Rain ends')} <b>{clock(rainEndSeconds)}</b></span>
   </div>
   <table aria-label={t('相同暴雨下的兩種結果','Outcomes for the same storms')}>
     <thead><tr><th scope="col">{t('模擬結果','Outcome')}</th><th scope="col">{t('不疏通','No repair')}</th>
       <th scope="col">{t('疏通','Jet flushing')}</th></tr></thead>
     <tbody>{metrics.map(([label,left,right])=><tr key={label}>
       <th scope="row">{label}</th><td>{left}</td><td>{right}</td>
     </tr>)}</tbody>
   </table>
   <p className="delayNote" role="status" data-effect>{higher>0?
     t(cases+' 場中有 '+row.lowerPeaks+' 場的峰值較不疏通低，'+higher+' 場較高，'+(cases-higher-row.lowerPeaks)+' 場相同。',
       row.lowerPeaks+' of '+cases+' storms had a lower peak than with no repair. '+higher+' had a higher peak and '+(cases-higher-row.lowerPeaks)+' were unchanged.'):
     row.lowerPeaks>0?
     t(cases+' 場中有 '+row.lowerPeaks+' 場的峰值較不疏通低。所有堵塞都已疏通。',
       row.lowerPeaks+' of '+cases+' storms had a lower peak than with no repair. All clogs cleared.'):
     firstFinishSeconds+extra>=rainEndSeconds?
     t('所有堵塞都已疏通，但這批模擬在雨停時或之後才完成，沒有一場的積水峰值下降。',
       'All clogs cleared, but crews finished at or after the rain ended. None of these storms had a lower peak.'):
     t('沒有一場的積水峰值下降，但平均溢流量減少了 '+(noRepair.meanSpillM3-row.meanSpillM3).toFixed(2)+' m³。',
       'None of these storms had a lower peak. Mean spill fell by '+(noRepair.meanSpillM3-row.meanSpillM3).toFixed(2)+' m³.')}</p>
   <p className="delayMagnitude" data-magnitude>
     {t('平均峰值減少 '+meanMm+' mm。'+cases+' 場中有 '+row.lowerByOneMm+' 場下降至少 1 mm。1 mm 僅供比較。',
       'Mean peak reduction '+meanMm+' mm. '+row.lowerByOneMm+' of '+cases+' fell by at least 1 mm. This cutoff is illustrative.')}
   </p>
   <details className="studySource">
     <summary>{t('時間和比較基準','How the timing works')}</summary>
     <p>{t('原降雨會再持續 '+clock(original.rainEndSeconds)+'（分:秒）。雨強按各場原本的雨強計算。兩組從相同水位開始，使用相同的餘下降雨，並沿用原定檢查和疏通地點。',
       'The original rain continues for '+clock(original.rainEndSeconds)+' (min:sec). Intensity is a percentage of each storm’s original rate. Both runs start with the same water and receive the same rain. Inspections and repair targets stay fixed.')}</p>
     <p>{t('時間由限額檢查停止時計起（分:秒）。完整查證再用 '+result.extraVisits+' 次檢查，才按原定地點派員高壓沖洗。即使額外等候為零，仍包括檢查、行程和準備時間。',
       'Times start when the limited policy stops (min:sec). Full verification adds '+result.extraVisits+' inspections across the cases before dispatch to the recorded targets. Zero extra delay still includes inspection, travel and setup.')}</p>
     <p>{t('每 '+step+' 秒一個模擬點。比較相同降雨下 '+result.horizonSeconds/60+' 分鐘內的最高積水深度及溢流總量，再取平均。殘留堵塞為所有案例的總數。實驗獨立於已發佈的分數。',
       'Each '+step+'-second step is a separate replay. We average each storm’s maximum depth and total spill over the next '+result.horizonSeconds/60+' minutes. Clogs left is a sum across storms. These experimental results are separate from the published scores.')}</p>
     <code>experiments/dispatch_delay.py</code>
   </details>
   </>}
 </section>
}
