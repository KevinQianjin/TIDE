import {useState} from 'react'
import {ChevronLeft,Minus,Plus} from 'lucide-react'
import type {Txt} from './model'
import result from '../../experiments/dispatch-delay.json'
import './dispatchDelay.css'

const {delays,noRepair,cases,firstFinishSeconds,lastFinishSeconds,rainEndSeconds}=result
const last=delays.at(-1)!.extraSeconds
const step=delays[1].extraSeconds
const reduction=(row:typeof delays[number])=>noRepair.meanPeakCm-row.meanPeakCm
const top=Math.ceil(Math.max(...delays.map(reduction))*5)/5
const x=(s:number)=>100*s/last
const y=(v:number)=>100*(1-v/top)
const line=delays.map(r=>x(r.extraSeconds)+','+y(reduction(r))).join(' ')
const clock=(s:number)=>Math.floor(s/60)+':'+String(s%60).padStart(2,'0')

export function DispatchDelay({t,back}:{t:Txt;back:()=>void}){
 const [extra,choose]=useState(60)
 const row=delays[extra/step]
 const drop=reduction(row)
 const seconds=t(extra+' 秒',extra+' s')
 const finish=clock(firstFinishSeconds+extra)+'–'+clock(lastFinishSeconds+extra)
 const headline=drop.toFixed(3)+' cm'
 const metrics=[
   [t('平均峰值','Mean peak'),noRepair.meanPeakCm.toFixed(3)+' cm',row.meanPeakCm.toFixed(3)+' cm'],
   [t('平均溢流量','Mean spill'),noRepair.meanSpillM3.toFixed(2)+' m³',row.meanSpillM3.toFixed(2)+' m³'],
   [t('殘留堵塞總數','Total clogs left'),noRepair.clogsLeft,row.clogsLeft]
 ]
 return <section className="delayStudy" data-delay-study>
   <div className="delayNav">
     <button className="studyLink" data-delay-back autoFocus onClick={back}>
       <ChevronLeft size={16}/>{t('逐場比較','Storms')}
     </button>
     <span>{t('模擬實驗 · '+cases+' 場暴雨','Experiment · '+cases+' simulated storms')}</span>
   </div>
   <h3>{t('如果延遲派工會怎樣？','What if crews leave later?')}</h3>
   <p>{t('重播限額檢查選擇等待的全部案例。完成餘下檢查後，調整派工前的額外等候時間。',
     'Replay every case where the limited policy waited. Finish the inspections, then vary the delay before dispatch.')}</p>
   <div className="delayReadout">
     <span>{t('比不疏通少的平均峰值','Mean peak reduction vs no repair')}</span>
     <strong data-reduction>{headline}</strong>
   </div>
   <div className="delayGraph">
     <div className="delayScale" aria-hidden="true">
       {[top,top/2,0].map(v=><span key={v}>{v}</span>)}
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
       <input type="range" min={0} max={last} step={step} value={extra} data-delay
         aria-label={t('額外等候時間，秒','Extra dispatch delay in seconds')}
         aria-valuetext={seconds+', '+headline} onChange={e=>choose(e.target.valueAsNumber)}/>
       <div className="delayTicks" aria-hidden="true">
         {delays.filter(r=>r.extraSeconds%30===0).map(r=><span key={r.extraSeconds}>{r.extraSeconds}s</span>)}
       </div>
     </div>
   </div>
   <div className="delayAdjust">
     <button aria-label={t('減少等候時間','Decrease delay')} data-delay-less disabled={!extra} onClick={()=>choose(extra-step)}>
       <Minus size={17}/>
     </button>
     <span>{t('額外等候','Extra delay')} <b data-extra>{seconds}</b></span>
     <button aria-label={t('增加等候時間','Increase delay')} data-delay-more disabled={extra===last} onClick={()=>choose(extra+step)}>
       <Plus size={17}/>
     </button>
   </div>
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
   <p className="delayNote" role="status" data-effect>{row.lowerPeaks===0?
     t('所有堵塞都已疏通，但這批模擬在雨停時或之後才完成，沒有一場的積水峰值下降。',
       'All clogs cleared, but crews finished at or after the rain ended. None of these storms had a lower peak.'):
     t(cases+' 場中有 '+row.lowerPeaks+' 場的峰值較不疏通低。所有堵塞都已疏通。',
       row.lowerPeaks+' of '+cases+' storms had a lower peak than with no repair. All clogs cleared.')}</p>
   <details className="studySource">
     <summary>{t('時間和比較基準','How the timing works')}</summary>
     <p>{t('時間由限額檢查停止時計起（分:秒）。完整查證再用 '+result.extraVisits+' 次檢查，才按原定地點派員高壓沖洗。即使額外等候為零，仍包括檢查、行程和準備時間。',
       'Times start when the limited policy stops (min:sec). Full verification adds '+result.extraVisits+' inspections across the cases before dispatch to the recorded targets. Zero extra delay still includes inspection, travel and setup.')}</p>
     <p>{t('每 '+step+' 秒一個模擬點。比較相同降雨下 '+result.horizonSeconds/60+' 分鐘內的最高積水深度及溢流總量，再取平均。殘留堵塞為所有案例的總數。實驗獨立於已發佈的分數。',
       'Each '+step+'-second step is a separate replay. We average each storm’s maximum depth and total spill over the next '+result.horizonSeconds/60+' minutes. Clogs left is a sum across storms. These experimental results are separate from the published scores.')}</p>
     <code>experiments/dispatch_delay.py</code>
   </details>
 </section>
}
