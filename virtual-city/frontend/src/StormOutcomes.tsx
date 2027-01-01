import type {CSSProperties} from 'react'
import {ChevronLeft,ChevronRight} from 'lucide-react'
import type {Txt} from './model'
import './stormOutcomes.css'

type Storm=ReturnType<typeof import('../repairStudy').repairStudy>['storms'][number]
const policies=['pulsed','limited','previous'] as const
type Props={t:Txt;names:Record<typeof policies[number],string>;storms:Storm[];index:number;select:(i:number)=>void}

export function StormOutcomes({t,names,storms,index,select}:Props){
 const storm=storms[index],n=storms.length
 const {pulsed,limited}=storm
 const methods={jet:t('高壓沖洗','Jet flushing'),mechanical:t('機械清淤','Mechanical clearing'),
   pump:t('清淤加抽水','Clear + pump'),wait:t('暫不疏通','Wait')}
 const top=Math.max(2,2*Math.ceil(storms[0].limited.peak/2))
 const position=t('第 '+(index+1)+' 場，共 '+n+' 場','Storm '+(index+1)+' of '+n)
 const depth=limited.peak.toFixed(3)+' cm'
 const saved=pulsed.visits-limited.visits
 const difference=limited.peak-pulsed.peak
 return <section className="stormStudy" aria-label={t('逐場比較','Individual storm outcomes')}>
   <div className="stormTitle">
     <span>{t('限額檢查的積水峰值','Limited budget peak depth')}</span>
     <strong data-storm-depth>{depth}</strong>
   </div>
   <div className="stormGraph">
     <div className="stormTicks" aria-hidden="true"><span>{top}</span><span>{top/2}</span><span>0</span></div>
     <div className="stormPlot">
       <div className="stormColumns" aria-hidden="true">
         {storms.map(({limited:row},i)=><span key={i} data-waited={row.option==='wait'} data-current={i===index}>
           <i style={{height:100*row.peak/top+'%'}}/>
         </span>)}
       </div>
       <input type="range" data-storm-rank min={1} max={n} value={index+1} step={1}
         style={{'--column':100/n+'%'} as CSSProperties}
         aria-label={t('按限額檢查峰值由高至低選擇模擬','Select a storm by descending limited budget peak')}
         aria-valuetext={position+', '+depth} onChange={e=>select(e.target.valueAsNumber-1)}/>
     </div>
   </div>
   <div className="stormLegend">
     <span>{t('等待','Waited')}</span><span>{t('疏通','Repaired')}</span>
     <small>{t('輕觸或拖曳選擇','Tap or drag to select')}</small>
   </div>
   <div className="stormStep">
     <button type="button" data-storm-prev aria-label={t('上一場','Previous storm')} disabled={!index} onClick={()=>select(index-1)}>
       <ChevronLeft size={19}/>
     </button>
     <div aria-live="polite" aria-atomic="true">
       <b data-storm-position>{position}</b>
       <span data-storm-clogs>{t(storm.clogs+' 個堵塞井口',storm.clogs+(storm.clogs===1?' clogged inlet':' clogged inlets'))}</span>
     </div>
     <button type="button" data-storm-next aria-label={t('下一場','Next storm')} disabled={index===n-1} onClick={()=>select(index+1)}>
       <ChevronRight size={19}/>
     </button>
   </div>
   <table aria-label={t('同一場暴雨下的模擬結果','Simulated outcomes for the same storm')}>
     <thead><tr><th scope="col">{t('策略','Strategy')}</th><th scope="col">{t('次數','Visits')}</th>
       <th scope="col">{t('殘留堵塞','Clogs left')}</th><th scope="col">{t('峰值','Peak (cm)')}</th></tr></thead>
     <tbody>{policies.map(id=>{
       const row=storm[id]
       return <tr key={id} data-storm-policy={id}>
         <th scope="row">{names[id]}<small>{methods[row.option]}</small></th>
         <td>{row.visits}</td><td>{row.remaining}</td><td>{row.peak.toFixed(3)}</td>
       </tr>
     })}</tbody>
   </table>
   <p className="stormFinding" data-storm-finding>
     {limited.option==='wait'?<>
       {t('限額檢查比完整查證少檢查 '+saved+' 次。','The limited policy used '+saved+' fewer visits than full verification. ')}
       {difference===0?t('兩者的峰值相同，但等待後仍有 '+limited.remaining+' 個井口堵塞。',
         'The peaks tied, but waiting left '+limited.remaining+' inlets clogged.'):
         t('等待後仍有 '+limited.remaining+' 個井口堵塞，峰值'+(difference>0?'高':'低')+'了 '+Math.abs(difference).toFixed(3)+' cm。',
          'Waiting left '+limited.remaining+' inlets clogged. The peak was '+Math.abs(difference).toFixed(3)+' cm '+(difference>0?'higher.':'lower.'))}
     </>:saved===0&&difference===0&&limited.option===pulsed.option?
       t('這場模擬中，限額檢查和完整查證採用相同方法，檢查次數與積水峰值均相同。',
         'The limited policy matched full verification on visits, repair method and peak depth.'):
       t('表格列出三種策略在相同暴雨下的結果。','The table compares all three policies under the same storm.')}
   </p>
   <details className="studySource">
     <summary>{t('如何閱讀逐場比較','How to read the comparison')}</summary>
     <p>{t('每條柱代表一場已發佈的模擬，按限額檢查的最高積水深度排列。編號只代表目前排序。表格比較相同暴雨及堵塞。差值先計算，再四捨五入。',
       'Each bar is one published simulation, ranked by peak depth under the limited policy. Numbers are ranks in this selection. The table matches the same rain and clogs. Differences use unrounded depths.')}</p>
     <p>{t('「只看等待」篩選限額檢查暫不疏通的案例。殘留堵塞指模擬後仍堵塞的井口數。這些案例沒有模擬其後的維修。',
       'Waits only selects storms where the limited policy held off on clearance. Clogs left counts blocked inlets at verification. The study does not simulate a later repair.')}</p>
     <code>reports/service.csv · light<br/>reports/economy-service.csv</code>
   </details>
 </section>
}
