import {useLayoutEffect,useMemo,useRef,useState} from 'react'
import {ChevronDown,ArrowRight,ChevronLeft,CloudRain,LocateFixed,Timer,Wrench} from 'lucide-react'
import type {Txt} from './model'
import {light} from '../../reports/economy-holdout.json'
import {wilson95} from './studyRanges'
import {StormOutcomes} from './StormOutcomes'
import {DispatchDelay} from './DispatchDelay'
import './drainStrategies.css'

// Only the three launchable policies, all scored on the same synthetic cases.
// "previous" is the report name for --drain-policy original.
const policies=['pulsed','limited','previous'] as const
const metrics=['visits','exact','abstain'] as const
const repairMetrics=['complete','visits','peak'] as const
declare const __DRAIN_REPAIRS__:ReturnType<typeof import('../repairStudy').repairStudy>
const service=__DRAIN_REPAIRS__
type Group=keyof typeof light.pulsed.count
const groups=Object.keys(light.pulsed.count) as Group[]
const maxVisits=Math.max(...policies.map(id=>light[id].max))
const number=(n:number)=>n.toLocaleString('en-US')
const percent=(ratio:number)=>number(100*ratio)+'%'

type Study='locations'|'repairs'|'storms'|'delay'|'spill'|'crews'|'layouts'
export function DrainStrategies({t,start,verifiedCount,back}:{t:Txt;start:Study;verifiedCount?:number;back?:()=>void}){
 const [count,setCount]=useState<Group|'all'>(()=>groups.find(key=>key===`${verifiedCount}-${verifiedCount}`)??'all')
 const [study,openStudy]=useState(start)
 const delayLink=useRef<HTMLButtonElement>(null)
 const lastStudy=useRef(study)
 useLayoutEffect(()=>{
   if(['delay','spill','crews','layouts'].includes(lastStudy.current))delayLink.current?.focus()
   lastStudy.current=study
 },[study])
 const [waitsOnly,showWaits]=useState(true)
 const [rank,selectStorm]=useState(0)
 const repairs=study!=='locations'
 const storms=useMemo(()=>{
   if(count==='all')return service.storms
   const [lo,hi]=count.split('-').map(Number)
   return service.storms.filter(row=>row.clogs>=lo&&row.clogs<=hi)
 },[count])
 const held=useMemo(()=>storms.filter(row=>row.limited.option==='wait'),[storms])
 const waits=held.length
 const waiting=waitsOnly&&waits>0
 const shown=waiting?held:storms
 function filter(next:Group|'all'){
   setCount(next)
   selectStorm(0)
 }
 function toggleWaits(checked:boolean){
   // Ranks change between the wait subset and the full set. Both lists
   // reference the same objects, so the UI needs no published trial IDs.
   selectStorm(Math.max(0,(checked?held:storms).indexOf(shown[rank])))
   showWaits(checked)
 }
 const [ranges,showRanges]=useState(true)
 const [locationMetric,measure]=useState<typeof metrics[number]>('visits')
 const [repairMetric,measureRepair]=useState<typeof repairMetrics[number]>('complete')
 const names={pulsed:t('完整查證','Full verification'),limited:t('限額檢查','Limited budget'),previous:t('原版','Original')}
 const labels={visits:t('平均次數','Avg. visits'),exact:t('完整定位率','Exact sets'),abstain:t('未確定率','Unresolved'),
   complete:t('完全疏通率','All clear'),peak:t('平均峰值','Peak depth')}
 const metric=repairs?repairMetric:locationMetric
 const locations=(id:typeof policies[number])=>count==='all'?light[id]:light[id].count[count]
 const n=repairs?service.pulsed[count].n:locations('pulsed').n
 const untreated=service.pulsed[count].untreated
 // Keep a common scale when ranges are hidden or shown.
 const depthMax=Math.ceil(Math.max(untreated,...policies.map(id=>service[id][count].peak95[1])))
 const scale=metric==='visits'?maxVisits:metric==='peak'?depthMax:1
 const axis=metric==='visits'?[0,maxVisits/3,2*maxVisits/3,maxVisits]:
   metric==='peak'?[0,depthMax/2,depthMax].map(n=>n+' cm'):['0%','25%','50%','75%','100%']
 if(study==='delay'||study==='spill'||study==='crews'||study==='layouts')return <section className="drainStudy" data-strategy-study>
   <DispatchDelay t={t} start={study} back={()=>openStudy('storms')}/>
 </section>
 return <section className="drainStudy" data-strategy-study>
   {back&&<button className="studyLink" data-study-back onClick={back}>
    <ChevronLeft size={16}/>{t('返回複查結果','Back to verification')}
   </button>}
   <div className="studyModes" role="group" aria-label={t('模擬研究','Simulation study')}>
    <button data-study="locations" aria-pressed={study==='locations'} onClick={()=>openStudy('locations')}>
     <LocateFixed size={16}/>{t('堵塞定位','Location checks')}
    </button>
    <button data-study="repairs" aria-pressed={study==='repairs'} onClick={()=>openStudy('repairs')}>
     <Wrench size={16}/>{t('疏通結果','Repair outcomes')}
    </button>
    <button data-study="storms" aria-pressed={study==='storms'} onClick={()=>openStudy('storms')}>
     <CloudRain size={16}/>{t('逐場比較','Storms')}
    </button>
   </div>
   <div className="studyFilter">
    <span data-cases aria-live="polite"><b>{number(n)}</b> {repairs?t('例疏通模擬','service cases'):t('例配對模擬盲測','paired simulations')}</span>
    {study==='storms'?<label className="studyToggle">
     <input type="checkbox" data-waits-only disabled={!waits} checked={waiting} onChange={e=>toggleWaits(e.target.checked)}/>
     {t('只看等待','Waits only')} ({waits})
    </label>:<label className="studyToggle">
     <input type="checkbox" data-ranges checked={ranges} onChange={e=>showRanges(e.target.checked)}/>
     {t('95% 區間','95% ranges')}
    </label>}
    <label>{t('堵塞井數','Clogged inlets')}
     <span className="studySelect">
      <select value={count} data-cohort onChange={e=>filter(e.target.value as Group|'all')}>
       <option value="all">{t('全部','All')}</option>
       {groups.map(key=>{
         const [lo,hi]=key.split('-')
         return <option key={key} value={key}>{lo===hi?lo:lo+'–'+hi}</option>
       })}
      </select><ChevronDown size={15} aria-hidden="true"/>
     </span>
    </label>
   </div>
   {study==='storms'?<>
   <StormOutcomes t={t} names={names} storms={shown} index={rank} select={selectStorm}/>
   <button ref={delayLink} className="studyLink delayLink" data-open-delay onClick={()=>openStudy('delay')}>
     <Timer size={17}/>{t('試算延遲派工的影響','Explore repair timing')}<ArrowRight size={16}/>
   </button>
   </>:<>
   <div className="studyMetrics" role="group" aria-label={t('比較指標','Comparison metric')}>
    {repairs?repairMetrics.map(id=><button key={id} data-metric={id} onClick={()=>measureRepair(id)} aria-pressed={metric===id}>{labels[id]}</button>):
      metrics.map(id=><button key={id} data-metric={id} onClick={()=>measure(id)} aria-pressed={metric===id}>{labels[id]}</button>)}
   </div>
   <div className="studyPlot" aria-live="polite" aria-atomic="true">
    <div className="studyAxis" aria-hidden="true">
      {axis.map(label=><span key={label}>{label}</span>)}
    </div>
    {policies.map(id=>{
      const result=locations(id),job=service[id][count]
      const value=repairs?(repairMetric==='complete'?job.complete/job.n:job[repairMetric]):result[locationMetric]/result.n
      const [low,high]=repairs?
        (repairMetric==='complete'?wilson95(job.complete,job.n):repairMetric==='peak'?job.peak95:job.visits95):
        (locationMetric==='exact'?result.wilson95:locationMetric==='visits'?result.mean95:wilson95(result.abstain,result.n))
      const score=metric==='visits'?value.toFixed(2):metric==='peak'?value.toFixed(2)+' cm':percent(value)
      const bounds=metric==='visits'?number(low)+'–'+number(high):
        metric==='peak'?low.toFixed(2)+'–'+high.toFixed(2)+' cm':percent(low)+'–'+percent(high)
      return <div key={id} className="studyRow" data-policy={id}>
       <div className="studyName"><strong>{names[id]}</strong>
        {id==='pulsed'&&<small>{t('預設','Default')}</small>}
        <b data-score>{score}</b>
       </div>
       <div className="studyTrack" aria-hidden="true">
        <div style={{width:100*value/scale+'%'}}/>
        {ranges&&high>low&&<i className="studyWhisker" style={{left:100*low/scale+'%',width:100*(high-low)/scale+'%'}}/>}
       </div>
       <div className="studyFoot">
       {repairs?<div className="studyCounts">
        <span>{number(job.complete)} {t('完全疏通','clear')}</span>
        <span>{number(job.n-job.complete)} {t('仍有堵塞','still clogged')}</span>
        <span>{number(job.agreement)} {t('複查正確','correct rechecks')}</span>
       </div>:<div className="studyCounts">
        <span>{number(result.exact)} {t('定位正確','exact')}</span>
        <span>{number(result.wrong)} {t('判錯','wrong')}</span>
        <span>{number(result.abstain)} {t('未確定','unresolved')}</span>
       </div>}
       {ranges&&<span data-range>{high===low?t('未見變異','No observed spread'):bounds}</span>}
       </div>
      </div>
    })}
   </div>
   <div className="studyNote">
    {ranges&&n<10&&<p className="studySmall" data-small-sample>
      {metric==='complete'?
        t('只有 '+n+' 例。每一例相當於 '+number(100/n)+' 個百分點。',
          'Only '+n+' cases. One case changes the clearance rate by '+number(100/n)+' percentage points.'):
        t('只有 '+n+' 例，平均值可能受單一案例影響。','Only '+n+' cases. A single case can shift the average.')}
    </p>}
    {repairs?<RepairNote t={t} count={count} metric={repairMetric}/>:
      <LocationNote t={t} full={locations('pulsed')} limited={locations('limited')}/>}
    <button data-study-jump onClick={()=>filter(count==='4-12'?'all':'4-12')}>
     {count==='4-12'?t('查看全部案例','See all cases'):t('查看 4–12 處堵塞','Explore 4–12 clogs')}<ArrowRight size={16}/>
    </button>
   </div>
   <details className="studySource" key={repairs?'repairs':'locations'}>
    <summary>{t('資料來源及計分方式','Source and scoring')}</summary>
    <p>{t('橫線是各策略在模擬案例中的 95% 區間。策略使用相同案例，不能單憑區間重疊判斷差異是否顯著。',
      'Each line shows a 95% range for one strategy. The cases are paired, so overlap alone cannot tell you if the strategies differ significantly.')}</p>
    <p>{t('比率使用 Wilson 區間。','Rates use Wilson intervals. ')}
      {repairs?t('平均值取 10,000 次分層重抽樣結果的中間 95%。樣本很少或數值相同時，可能低估變異。',
        'For averages we show the middle 95% of 10,000 resampled means, preserving the mix of clog groups. Small or identical samples can understate variation.'):
        t('平均檢查次數使用已發佈的常態近似區間。','Average visits use the published normal approximation.')}
    </p>
    {repairs?<><p>{t('這是另一組輕微堵塞模擬。三種策略使用相同的堵塞和降雨設定。即使只等待，也會計入平均值並複查。',
      'These separate simulations paired the same mild clogs and rain across all three policies. Waiting counts in the averages and still triggers a recheck.')}</p>
     <p>{t('完全疏通指所有井口均無堵塞。複查會判斷是否仍有堵塞。峰值為各案例按所選方案模擬的全區最高積水深度，再取平均。',
      'All clear means no clogs remained. The recheck tests whether any remained. Peak depth averages the district maximum in each case under the selected plan.')}</p>
     <p>{t('等待案例的比較只使用限額檢查選擇等待的案例，對照同一場暴雨下完整查證的結果。平均峰值差包括兩者水深相同的案例。',
      'For the cases where the limited policy waited, we compare the same storms under full verification. The average peak difference includes ties.')}</p>
     <code>reports/service.csv · light<br/>reports/economy-service.csv</code>
    </>:<>
    <p>{t('已發佈的模擬盲測，同一組案例以相同的天氣、堵塞和感測雜訊種子重播。篩選只會更改圖表，不影響本次檢查。',
      'Published simulation results. Each strategy faced the same weather, clogs and sensor noise seeds. Filters only change this chart.')}</p>
    <p>{t('必須找出全部堵塞井口且不多報，才算定位正確。未確定也計入分母和平均檢查次數。這裡只評估位置，不評估堵塞程度、預測或疏通結果。',
      'An exact set includes every clogged inlet and no others. Unresolved cases count in all averages and rates. These scores cover locations only. Severity, forecasts and repairs are separate.')}</p>
    <p>{t('完整和限額策略使用錯時補水。原版使用原有區域量測。','Full and limited checks use pulsed district feeds. The original uses the earlier district measurement.')}</p>
    <code>reports/economy-holdout.json · light</code>
    </>}
   </details>
   </>}
 </section>
}

type Outcome={n:number;visits:number;abstain:number}
function LocationNote({t,full,limited}:{t:Txt;full:Outcome;limited:Outcome}){
 const saved=(full.visits-limited.visits)/full.n
 const unresolved=number(limited.abstain)
 return <p>{saved===0?
   t('這組案例中，限額檢查與完整查證的平均次數和完整定位率相同。',
     'Full verification and the limited budget had the same average visits and exact location rate for this group.'):
   t('與完整查證相比，限額檢查平均每例少用 '+saved.toFixed(2)+' 次，但有 '+unresolved+' 例未能確定位置。',
     'The limited budget saved '+saved.toFixed(2)+' visits per case over full verification but left '+unresolved+' cases unresolved.')}</p>
}

function RepairNote({t,count,metric}:{t:Txt;count:Group|'all';metric:typeof repairMetrics[number]}){
 const full=service.pulsed[count],limited=service.limited[count]
 const paired=limited.whenWaiting,waits=number(limited.waits)
 if(metric==='peak'){
   const depth=full.untreated.toFixed(2)
   const change=paired&&((paired.meanChange>0?'+':'')+paired.meanChange.toFixed(2)+' cm')
   return <p>{t('若不處理，平均最高積水為 '+depth+' cm。',
     'Without intervention, peaks averaged '+depth+' cm. ')}
     {paired?<span data-wait-comparison>{t(
       '限額檢查選擇等待的 '+waits+' 例中，有 '+number(paired.higher)+' 例的峰值高於完整查證。這 '+waits+' 例的平均差為 '+change+'。',
       'Where the limited policy waited, '+number(paired.higher)+' of '+waits+' peaks were higher than with full verification. The difference averaged '+change+' across all '+waits+'.'
     )}</span>:t('圖中數值越低，積水越淺。','Lower bars mean shallower flooding.')}</p>
 }
 if(policies.every(id=>service[id][count].complete===full.n))return <p>{t('這組案例中，三種策略都疏通了所有堵塞井口。','All three strategies cleared every clogged inlet in this group.')}</p>
 if(metric==='visits'&&paired){
   const mean=(full.visits-limited.visits).toFixed(2)
   const saved=number(paired.saved),other=number(paired.otherSaved)
   return <p data-wait-comparison>{t(
     '與完整查證相比，限額檢查平均每例少檢查 '+mean+' 次。選擇等待的 '+waits+' 例共節省 '+saved+' 次，其餘案例共節省 '+other+' 次。',
     'The limited policy averaged '+mean+' fewer visits than full verification. It saved '+saved+' visits in the '+waits+' cases where it waited and '+other+' in the remaining cases.'
   )}</p>
 }
 return <p>{t('限額檢查有 '+waits+' 例只等待。複查正確指出這些案例仍有堵塞。',
   'The limited policy chose to wait in '+waits+' cases. The recheck correctly flagged remaining clogs in each one.')}</p>
}
