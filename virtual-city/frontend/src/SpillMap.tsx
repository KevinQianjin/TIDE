import {useState} from 'react'
import {ArrowDown,ArrowUp} from 'lucide-react'
import type {Txt} from './model'
import {conduits,inlets} from './storm'
import map from '../../experiments/spill-map.json'
import './spillMap.css'

// Use the lab's inlet order and pipe destinations. OUT drains to the harbour.
const sites=inlets.slice(0,-1)
const outfall=inlets.at(-1)!
const view={left:-140,top:-96,width:280,height:224}
const position=({x,z}:{x:number;z:number})=>({
 left:(x-view.left)*100/view.width+'%',top:(z-view.top)*100/view.height+'%'
})
const volume=(n:number)=>n.toFixed(3)+' m³'

// Keep the selection while moving between the timing chart and this map.
export function useSpillMap(end:number,intensity:number,extra:number){
 const setting=map.settings.find(s=>s.rainEndSeconds===end&&s.intensityPercent===intensity)!
 const row=setting.delays.find(d=>d.extraSeconds===extra)!
 const [mode,show]=useState<'more'|'less'>('more')
 const [site,select]=useState(()=>row.more.indexOf(Math.max(...row.more)))
 return {setting,row,mode,show,site,select}
}

export function SpillFinding({t,moved}:{t:Txt;moved:number}){
 return <p data-spill-shift role="status">{moved===0?
   t('這 '+map.cases+' 場模擬中，沒有一場在高壓沖洗後同時出現總溢流量下降和個別井口溢流增加。',
     'No storm in the '+map.cases+' simulations had both less spill overall and more spill at an inlet after jet flushing.'):
   t(map.cases+' 場模擬中有 '+moved+' 場在高壓沖洗後總溢流量下降，但至少一個井口的溢流量增加。',
     moved+' of '+map.cases+' simulated storms had less spill overall after jet flushing but more at one or more inlets.')}</p>
}

export function SpillMap({t,state}:{t:Txt;state:ReturnType<typeof useSpillMap>}){
 const {setting,row,mode,show,site,select}=state
 const counts=row[mode]
 const more=row.more[site],less=row.less[site],tied=map.cases-more-less
 const before=setting.noRepair[site],after=row.meanSpillM3[site]
 const directions={more:t('溢流增加','More spill'),less:t('溢流減少','Less spill')}
 return <section className="spillMap" data-spill-map data-mode={mode}>
   <div className="spillMode">
     <span>{t('各井口場數','Storms per inlet')}</span>
     <div className="studyMetrics" role="group" aria-label={t('溢流變化','Spill change')}>
       {(['more','less'] as const).map(m=><button key={m} data-spill-mode={m} aria-pressed={mode===m} onClick={()=>show(m)}>
         {m==='more'?<ArrowUp size={14} aria-hidden/>:<ArrowDown size={14} aria-hidden/>}{directions[m]}
       </button>)}
     </div>
   </div>
   <div className="spillPlot" role="group" aria-label={t('選擇井口','Select an inlet')}>
     <svg viewBox={`${view.left} ${view.top} ${view.width} ${view.height}`} preserveAspectRatio="none" aria-hidden="true">
       <defs>
         <pattern id="spillBlocks" x="-105" width="70" height="64" patternUnits="userSpaceOnUse">
           <path d="M6 6h58v52H6Z" fill="#174156" stroke="#295267" strokeWidth=".6"/>
           <path d="M10 10h28v15H10z M42 10h18v23H42z M10 29h13v25H10z M27 37h33v17H27z" fill="#1c475b"/>
         </pattern>
       </defs>
       <path fill="url(#spillBlocks)" d="M-140 -96H140V91H75V99H-22V91H-60V101H-140Z"/>
       <path fill="#14729055" stroke="#3d8da5" strokeWidth=".8" d="M-140 101H-60V91H-22V99H75V91H140V130H-140Z"/>
       {conduits.map(({a,b})=>{
         const from=inlets[a],to=inlets[b]
         const angle=Math.atan2(to.z-from.z,to.x-from.x)*180/Math.PI
         const offset=b===outfall.id ? .62 : .5
         const x=from.x+(to.x-from.x)*offset,z=from.z+(to.z-from.z)*offset
         return <g key={a} data-spill-pipe={from.code+'-'+to.code}>
           <line x1={from.x} y1={from.z} x2={to.x} y2={to.z} stroke="#54889a" strokeWidth="2"/>
           <path transform={`translate(${x} ${z}) rotate(${angle})`} d="M-2.5 -3.8L2 0L-2.5 3.8" stroke="#a8d4e1" strokeWidth="1.6" fill="none"/>
         </g>
       })}
     </svg>
     <span className="spillOut" style={position(outfall)}>{outfall.code}</span>
     {sites.map((node,i)=>{
       const n=counts[i]
       return <button key={node.code} type="button" data-spill-site={node.code}
         aria-pressed={site===i} data-affected={n>0||undefined}
         style={position(node)} onClick={()=>select(i)}
         aria-label={node.code+' · '+directions[mode]+' · '+n+' / '+map.cases}>
         <span>{node.code}</span><b>{n}</b>
       </button>
     })}
   </div>
   <div className="spillDetail" aria-live="polite" aria-atomic="true">
     <p data-spill-basis>{t('30 分鐘管道溢流量 · 與不疏通比較','30-minute pipe spill vs no repair')}</p>
     <div className="spillCounts">
       <strong data-site-name>{sites[site].code}</strong>
       <span data-count-more>{t('增加 ','More ')}{more}</span>
       <span data-count-less>{t('減少 ','Less ')}{less}</span>
       <span data-count-tied>{t('相若 ','Similar ')}{tied}</span>
     </div>
     <div className="spillVolumes">
       <span>{t('平均溢流量','Mean spill')}</span>
       <span>{t('不疏通','No repair')}<b data-site-control>{volume(before)}</b></span>
       <span>{t('高壓沖洗','Jet flushing')}<b data-site-jet>{volume(after)}</b></span>
     </div>
     <p className="spillLimit" data-spill-limit>{t('單場最大增幅 ','Largest single-storm rise ')}
       <b data-site-max>{volume(row.maxRiseM3[site])}</b>
       {t(' · 本實驗以 '+map.thresholdM3+' m³（'+map.thresholdM3*1000+' L）為增減計數門檻。',
         ' · Study cutoff for counts '+map.thresholdM3+' m³ ('+map.thresholdM3*1000+' L).')}</p>
   </div>
   <details className="studySource">
     <summary>{t('如何閱讀井口圖','How to read the map')}</summary>
     <p>{t('按井口查看詳情。箭頭指向下游，OUT 是排水口。數字是高壓沖洗後相對不疏通的溢流量增加或減少至少 '+map.thresholdM3+' m³ 的場數。較小的差異列為相若。',
       'Select an inlet to inspect it. Arrows point downstream to OUT. Counts compare jet flushing with no repair. A change of at least '+map.thresholdM3+' m³ counts as more or less spill. Smaller differences count as similar.')}</p>
     <p>{t('一場暴雨可影響多個井口。全市統計每場只算一次。平均值包括全部模擬，量度等候決定後 30 分鐘的管道溢流量。',
       'A storm can affect several inlets. The citywide count includes it once. Means include every storm and cover pipe spill in the 30 minutes after the decision to wait.')}</p>
     <code>experiments/spill_map.py</code>
   </details>
 </section>
}
