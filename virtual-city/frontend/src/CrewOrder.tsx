import type {Txt} from './model'
import study from '../../experiments/crew-order.json'
import './crewOrder.css'

type Plan='outlet'|'ready'
type Props={t:Txt;end:number;intensity:number;extra:number;plan:Plan;compare:(plan:Plan)=>void}
const {waves,cases,thresholdM3}=study
const total=waves.together.reduce((n,[,count])=>n+count,0)
const first=waves.ready[0][0],last=waves.together.at(-1)![0]
const clock=(s:number)=>Math.floor(s/60)+':'+String(s%60).padStart(2,'0')

// An inlet contributes to the count only at its actual reopening time.
function path(wave:number[][]){
 let completed=0
 return 'M0 100'+wave.map(([s,n])=>{
   completed+=n
   return 'H'+(100*(s-first)/(last-first))+'V'+(100*(1-completed/total))
 }).join('')+'H100'
}

export function CrewOrder({t,end,intensity,extra,plan,compare}:Props){
 const setting=study.settings.find(s=>s.rainEndSeconds===end&&s.intensityPercent===intensity)!
 const row=setting.delays.find(r=>r.extraSeconds===extra)!
 const group=row.together,selected=row[plan]
 const names={together:t('同步疏通','Together'),outlet:t('下游優先','Outlet first'),ready:t('就緒即開','As ready')}
 const start=clock(waves[plan][0][0]+extra)
 const finish=clock(last+extra)
 const metrics=[
   [t('平均溢流量','Mean spill'),group.meanSpillM3.toFixed(2)+' m³',selected.meanSpillM3.toFixed(2)+' m³'],
   [t('平均峰值','Mean peak'),group.meanPeakCm.toFixed(3)+' cm',selected.meanPeakCm.toFixed(3)+' cm'],
   [t('單井最大增幅（相對不疏通）','Largest local rise vs no repair'),group.worstIncreaseM3.toFixed(3)+' m³',selected.worstIncreaseM3.toFixed(3)+' m³'],
   [t('有增幅的場數（相對不疏通）','Storms with a rise vs no repair'),group.localIncreases,selected.localIncreases]
 ]
 const {higherPeaks,higherTotals,higherInlets}=selected
 return <section className="crewOrder" data-crew-study>
   <div role="group" className="studyMetrics" aria-label={t('與同步疏通比較','Compare with reopening together')}>
     {(['outlet','ready'] as const).map(k=><button key={k} data-crew-plan={k}
       aria-pressed={plan===k} onClick={()=>compare(k)}>{names[k]}</button>)}
   </div>
   <p data-crew-assumptions>{t('各隊獨立處理已分配的井口。行程、準備時間和最後完工時間固定，沒有模擬有限車隊轉場。',
     'Each crew has an assigned target. Travel, setup and the final finish stay fixed. No fleet moves between jobs.')}</p>
   <p data-crew-rule>{plan==='outlet'?
     t('排水口附近的井口可提早疏通，支管等下游管道就緒才開。其餘井口同步疏通。',
       'Only pipes near the outfall can reopen early. Feeders wait for the outlet crew.'):
     t('各隊完成行程和準備後立即恢復該井口的排水，無需等候其他隊伍。',
       'Each crew reopens its pipe after travel and setup, without waiting for other crews.')}</p>
   <figure className="crewPlot" aria-label={t('累計疏通的井口總數','Cumulative repairs across all storms')}>
     <figcaption>
       <span>{t('已疏通井口','Pipes reopened')}</span>
       <span data-crew-window>{names[plan]} · {start}–{finish}</span>
     </figcaption>
     <div className="crewChart">
       <span>{total}</span><span>0</span>
       <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
         <path d={path(waves.together)} data-wave="together" stroke="var(--baseline)" strokeDasharray="5 3"/>
         <path d={path(waves[plan])} data-wave={plan} stroke="var(--benefit)"/>
       </svg>
     </div>
     <div className="crewTicks" aria-hidden="true">
       {[first,(first+last)/2,last].map(s=><span key={s}>{clock(s+extra)}</span>)}
     </div>
   </figure>
   <table aria-label={t('模擬疏通結果','Simulated repair outcomes')}>
     <thead><tr><th scope="col">{t('模擬結果','Outcome')}</th>
       <th scope="col">{names.together}</th><th scope="col">{names[plan]}</th></tr></thead>
     <tbody>{metrics.map(([label,left,right])=><tr key={label}>
       <th scope="row">{label}</th><td>{left}</td><td>{right}</td>
     </tr>)}</tbody>
   </table>
   <p className="crewGuide">{t('增幅以不疏通為基準。單井溢流增加至少 '+thresholdM3+' m³ 的暴雨才計入場數。',
     'Local rises are measured against no repair. A storm counts if any inlet spills at least '+thresholdM3+' m³ more.')}</p>
   <p className="delayNote" role="status" data-crew-effect><b data-crew-reference>{names[plan]} {t('相對同步疏通','vs Together')} · </b>{higherPeaks+higherTotals+higherInlets===0?
     t('與同步疏通相比，這 '+cases+' 場的峰值和溢流總量均沒有增加，也沒有井口增加達 '+thresholdM3+' m³。',
       'Compared with reopening together, no storm had a higher peak or total spill. No inlet rose by '+thresholdM3+' m³ or more.'):
     t('與同步疏通相比，'+cases+' 場中有 '+higherInlets+' 場個別井口溢流增加、'+higherTotals+' 場總溢流量增加、'+higherPeaks+' 場峰值上升。',
       'Compared with reopening together, '+higherInlets+' of '+cases+' storms had more spill at an inlet, '+higherTotals+' had more total spill and '+higherPeaks+' had a higher peak.')}</p>
   <details className="studySource">
     <summary>{t('疏通假設和時間','Release rules and timing')}</summary>
     <p>{t('同步疏通沿用原定方案，等最後一隊準備好才恢復所有目標管道的排水。下游優先只讓目標中的 '+study.outlet.join('、')+' 提早開放。若 D11 也是目標，其支管必須等它就緒。',
       'Together follows the recorded plan. All targets wait for the last crew. Outlet first allows early reopening only at targeted pipes among '+study.outlet.join(', ')+'. Their feeders wait for D11 if it is targeted.')}</p>
     <p>{t('時間由限額檢查決定等待時計起（分:秒）。圖表累計 '+cases+' 場中的 '+total+' 次疏通。橙色虛線代表同步疏通，綠線代表所選次序。派工時間圖和井口圖沿用同步疏通。',
       'Times start at the decision to wait (min:sec). The chart counts '+total+' repairs across '+cases+' storms. The dashed line shows the recorded schedule. The solid line shows the alternative. The timing chart and inlet map use the recorded schedule.')}</p>
     <p>{t('單井最大增幅是所有案例中單一井口相對不疏通的最大溢流增量。模擬假設可以分開恢復排水，實際管網未必適用。',
       'Largest local rise is the biggest spill increase at any one inlet in any storm versus no repair. Staged reopening is a simulation assumption. Real networks may require joint isolation.')}</p>
     <code>experiments/crew_order.py</code>
   </details>
 </section>
}
