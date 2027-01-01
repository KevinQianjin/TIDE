import {useState} from 'react'
import {ChevronDown,ArrowRight,ChevronLeft} from 'lucide-react'
import type {Txt} from './model'
import {light} from '../../reports/economy-holdout.json'
import './drainStrategies.css'

// Only the three launchable policies, all scored on the same synthetic cases.
// "previous" is the report name for --drain-policy original.
const policies=['pulsed','limited','previous'] as const
const metrics=['visits','exact','abstain'] as const
type Group=keyof typeof light.pulsed.count
const groups=Object.keys(light.pulsed.count) as Group[]
const maxVisits=Math.max(...policies.map(id=>light[id].max))
const number=(n:number)=>n.toLocaleString('en-US')
const percent=(ratio:number)=>number(100*ratio)+'%'

export function DrainStrategies({t,verifiedCount,back}:{t:Txt;verifiedCount?:number;back?:()=>void}){
 const [count,filter]=useState<Group|'all'>(()=>groups.find(key=>key===`${verifiedCount}-${verifiedCount}`)??'all')
 const [metric,measure]=useState<typeof metrics[number]>('visits')
 const names={pulsed:t('完整查證','Full verification'),limited:t('限額檢查','Limited budget'),previous:t('原版','Original')}
 const labels={visits:t('平均次數','Avg. visits'),exact:t('完整定位率','Exact sets'),abstain:t('未確定率','Unresolved')}
 const rows=policies.map(id=>({id,result:count==='all'?light[id]:light[id].count[count]}))
 const [full,limited]=rows.map(row=>row.result)
 const cases=number(full.n)
 const saved=(full.visits-limited.visits)/full.n
 const unresolved=number(limited.abstain)
 const visits=metric==='visits'
 return <section className="drainStudy" data-strategy-study>
   {back&&<button className="studyLink" data-study-back onClick={back}>
    <ChevronLeft size={16}/>{t('返回複查結果','Back to verification')}
   </button>}
   <div className="studyFilter">
    <span data-cases><b>{cases}</b> {t('例配對模擬盲測','paired simulations')}</span>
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
   <div className="studyMetrics" role="group" aria-label={t('比較指標','Comparison metric')}>
    {metrics.map(id=><button key={id} data-metric={id} onClick={()=>measure(id)} aria-pressed={metric===id}>{labels[id]}</button>)}
   </div>
   <div className="studyPlot" aria-live="polite" aria-atomic="true">
    <div className="studyAxis" aria-hidden="true">
      {(visits?[0,maxVisits/3,2*maxVisits/3,maxVisits]:[0,25,50,75,100]).map(n=><span key={n}>{n}{visits?'':'%'}</span>)}
    </div>
    {rows.map(({id,result})=>{
      const value=result[metric]/result.n
      return <div key={id} className="studyRow" data-policy={id}>
       <div className="studyName"><strong>{names[id]}</strong>
        {id==='pulsed'&&<small>{t('預設','Default')}</small>}
        <b data-score>{visits?value.toFixed(2):percent(value)}</b>
       </div>
       <div className="studyTrack" aria-hidden="true">
        <div style={{width:100*value/(visits?maxVisits:1)+'%'}}/>
       </div>
       <div className="studyCounts">
        <span>{number(result.exact)} {t('定位正確','exact')}</span>
        <span>{number(result.wrong)} {t('判錯','wrong')}</span>
        <span>{number(result.abstain)} {t('未確定','unresolved')}</span>
       </div>
      </div>
    })}
   </div>
   <div className="studyNote">
    <p>{saved===0?
      t('這組案例中，限額檢查與完整查證的平均次數和完整定位率相同。',
        'Full verification and the limited budget had the same average visits and exact location rate for this group.'):
      t('與完整查證相比，限額檢查平均每例少用 '+saved.toFixed(2)+' 次，但有 '+unresolved+' 例未能確定位置。',
        'The limited budget saved '+saved.toFixed(2)+' visits per case over full verification but left '+unresolved+' cases unresolved.')}</p>
    <button data-study-jump onClick={()=>filter(count==='4-12'?'all':'4-12')}>
     {count==='4-12'?t('查看全部案例','See all cases'):t('查看 4–12 處堵塞','Explore 4–12 clogs')}<ArrowRight size={16}/>
    </button>
   </div>
   <details className="studySource">
    <summary>{t('資料來源及計分方式','Source and scoring')}</summary>
    <p>{t('已發佈的模擬盲測，同一組案例以相同的天氣、堵塞和感測雜訊種子重播。篩選只會更改圖表，不影響本次檢查。',
      'Published simulation results. Each strategy faced the same weather, clogs and sensor noise seeds. Filters only change this chart.')}</p>
    <p>{t('必須找出全部堵塞井口且不多報，才算定位正確。未確定也計入分母和平均檢查次數。這裡只評估位置，不評估堵塞程度、預測或疏通結果。',
      'An exact set includes every clogged inlet and no others. Unresolved cases count in all averages and rates. These scores cover locations only. Severity, forecasts and repairs are separate.')}</p>
    <p>{t('完整和限額策略使用錯時補水。原版使用原有區域量測。','Full and limited checks use pulsed district feeds. The original uses the earlier district measurement.')}</p>
    <code>reports/economy-holdout.json · light</code>
   </details>
 </section>
}
