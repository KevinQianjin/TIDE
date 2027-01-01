import {CloudRain,Pause,Play,ScanLine,Layers2,X,Map,ChevronLeft,ChevronRight} from 'lucide-react'
import {useEffect,useRef} from 'react'
import {SectionScan} from './scene/section'
import {streetDepth,type FloodControls,type Option} from './flood'
import {blocked,placeRain,rainCells,setIntensity,mmss,inlets,type StormEvent} from './storm'
import type {StormControls} from './DrainPanel'
import {fmt,pct,type Txt} from './model'
import {InspectionBar,selection,statusLine,summarize} from './InspectionBar'

const code=(i:number)=>inlets[i]?.code??'—'
const cm=(v:number)=>fmt(v*100)+' cm'
const list=(ids:number[])=>ids.map(code).join(' · ')||'—'
const purpose=(value:string,t:Txt)=>value==='district'?t('區域初查','District sweep'):
  value==='control'?t('對照檢查','Cross-check'):value==='repeat'?t('重複量測','Retest'):t('單井量測','Inlet test')
const methodName=(id:string,t:Txt)=>id==='jet'?t('高壓沖洗','Jet flushing'):id==='mechanical'?t('機械清淤','Mechanical clearing'):
    id==='pump'?t('清淤加抽水','Clear + pump'):t('暫不疏通','Hold clearance')
const subtitle=(option:Option,t:Txt)=>option.kind==='wait'?t('保留現況','Leave in place'):option.id==='jet'?
    t('較快，最多恢復 65 個百分點的通水能力','Faster. Restores up to 65 percentage points of capacity'):
    option.id==='mechanical'?t('清理定位到的堵塞','Clear the identified obstructions'):
    t('同步清淤，在 ','Clear all targets and pump at ')+code(option.site)+t(' 抽水','')

type Props={t:Txt;motion:boolean;flat:boolean;f:FloodControls;sim:StormControls;home:()=>void;start:()=>void;reset:()=>void;
  details:()=>void;scan:()=>void;closeNote:()=>void}

function RainControls({sim,t,disabled,closeNote}:{sim:StormControls;t:Txt;disabled:boolean;closeNote:()=>void}){
 const e=sim.event,region=e.centre??12,point=sim.editing
 const cells=rainCells(e),points=blocked(e)
 function update(x:StormEvent){closeNote();sim.configure(x)}
 const add=(n:number)=>{
   if(n===12){update(placeRain(e,12,'move'));return}
   update(placeRain(e,n,cells.some(c=>c.site===n)?'pick':'toggle'))
   sim.select(n)
 }
 const mixed=point===null&&points.length>1&&new Set(points.map(x=>x.clog)).size>1
 return <div className="rainInputs" data-location={point===null?'all':code(point)} data-instant-rain={sim.layer?.frame.rain}>
    <div className="rainBoundary blockageSetting">
     <span>
       {!points.length?<strong>{t('堵塞率','Clog level')}</strong>:
        <select data-clog-target aria-label={t('調整堵塞率的位置','Adjust clog level for')} value={point??12} disabled={disabled}
           onChange={v=>{closeNote();const k=+v.currentTarget.value;sim.chooseLoss(k===12?null:k)}}>
          <option value={12}>{t('全部堵塞','All clogs')}</option>
          {points.map(p=><option key={p.site} value={p.site}>{code(p.site)} {t('堵塞','clog')}</option>)}
        </select>}
       <b>{mixed?t('混合','Mixed'):sim.level+'%'}</b>
     </span>
     <input data-clog aria-label={(point===null?'':code(point)+' ')+t('堵塞率','Clog level')}
       min={point===null?1:0} max={100} step={1} type="range" value={sim.level} disabled={disabled}
       aria-valuetext={mixed?t('各井不同','Mixed levels'):sim.level+'%'} onChange={v=>{closeNote();sim.changeLoss(+v.currentTarget.value)}}/>
    </div>
    <div className="rainBoundary" data-cells={cells.length}>
     <span><CloudRain size={15}/><select data-rain-centre aria-label={t('降雨位置','Rain location')} value={region} disabled={disabled} onChange={v=>add(+v.currentTarget.value)}>
       <option value={12}>{t('全區降雨','All areas')}</option>
       {inlets.slice(0,12).map((n,k)=><option key={k} value={k}>{n.code} {k!==region&&cells.some(c=>c.site===k)?'●':t('雨心','rain')}</option>)}
     </select>
     {region!==12&&<button data-remove-cell disabled={disabled} aria-label={cells.length===1?t('回到全區降雨','Restore uniform rain'):t('移除雨心','Remove rain cell')} onClick={()=>update(placeRain(e,region,'toggle'))}><X/></button>}
     <b>{e.rain} mm/h</b></span>
     <input data-rain aria-label={t('降雨強度','Rain intensity')} type="range" min={0} max={180} step={1} value={e.rain}
        aria-valuetext={e.rain+' mm/h'} disabled={disabled} onChange={v=>update(setIntensity(e,+v.currentTarget.value))}/>
    </div>
 </div>
}

/** The instrument insert only receives the reconstructed layer. It never
 * uses the operator's scene. Reuse its GPU context between consecutive visits. */
function Echo({f,t,motion}:Pick<Props,'f'|'t'|'motion'>){
 const canvas=useRef<HTMLCanvasElement>(null)
 const scanner=useRef<SectionScan|null>(null)
 const i=f.inspecting,layer=f.layer
 const loss=f.state?.agent.losses[i]
 useEffect(()=>{
   if(!canvas.current)return
   try{scanner.current=new SectionScan(canvas.current)}
   catch{canvas.current.hidden=true}
   return ()=>{scanner.current?.dispose();scanner.current=null}
 },[])
 useEffect(()=>{
   if(layer&&i>=0)scanner.current?.set(layer,motion,loss)
 },[layer,i,motion,loss])
 return <div className="echoView" data-echo={code(i)} role="img" aria-label={t('模型推斷的管內狀態','Estimated pipe state')}>
   <canvas ref={canvas} aria-hidden="true"/>
 </div>
}

function StreetFocus({f,t,closeNote}:Pick<Props,'f'|'t'|'closeNote'>){
 const i=f.focus
 if(!f.surface||i<0||i>=12)return null
 const places=f.sites??[],at=places.indexOf(i),n=places.length
 const change=(k:number)=>{closeNote();f.select(k)}
 const x=inlets[i]
 const depth=streetDepth(f.field,x.x,x.z)
 return <div className="streetFocus" data-street-focus={code(i)}>
   <button data-overview-back onClick={()=>change(-1)}><Map/>{t('全區','All sites')}</button>
   <span aria-live="polite"><b>{code(i)}</b> · {t('路面積水 ','Water ')}{cm(depth)}</span>
   {n>1&&<div><button data-prev-site onClick={()=>change(places[(at+n-1)%n])} aria-label={t('上一處','Previous site')}><ChevronLeft/></button>
    {at>=0&&<small>{at+1}/{n}</small>}
    <button data-next-site onClick={()=>change(places[(at+1)%n])} aria-label={t('下一處','Next site')}><ChevronRight/></button></div>}
 </div>
}

function ForecastTrack({f,t,ground}:{f:FloodControls;t:Txt;ground:React.ReactNode}){
 const state=f.state!
 return <div className="track floodTime">
    <button className="islandKey" data-forecast-play aria-label={f.playing?t('暫停預測','Pause timeline'):t('播放預測','Play timeline')} onClick={f.playback}>{f.playing?<Pause/>:<Play/>}</button>
    <span><small>{state.validation?t('模擬複查','Simulated'):t('合成預測','Simulated')}</small><b data-offset={f.second}>{f.second?'+'+mmss(f.second):t('現在','Now')}</b>{f.frame&&cm(f.frame.maxDepth)}</span>
    <div><input type="range" min={0} max={f.horizon} step={1} data-forecast-time value={f.second} aria-label={t('未來三十分鐘','Next 30 minutes')}
       aria-valuetext={'+'+mmss(f.second)} onChange={v=>f.scrub(+v.currentTarget.value)}/>
      <span className="forecastStops">{[0,5,10,15,20,25,30].map(n=><i style={{left:n/30*100+'%'}} key={n}>{n===0?t('現在','Now'):n===30?'+30 min':n}</i>)}</span>
    </div>
    {state.validation?ground:!!state.comparison&&<button className="inlineAction" data-compare aria-pressed={f.before} onClick={f.flip}>
      {f.before?t('看處理後','After'):t('看不處理','No action')}</button>}
  </div>
}

export function FloodPanel({t,f,sim,motion,start,reset,home,details,scan,closeNote,flat}:Props){
 const d=f.state,a=d?.agent,v=d?.validation
 const points=blocked(sim.event)
 const warning=points.some(p=>p.clog<35)
 const setup=selection(t,points.map(p=>code(p.site)),true)
 const busy=!!f.busy,chosen=f.chosen,count=a?.count??0
 const best=chosen&&chosen.id===d?.forecast?.recommended
 const uncertain=a&&['uncertain','conflict'].includes(a.status)
 const known=a?.status==='located'
 const label=a?.points?summarize(a.points.map(code),t,'clog'):''
 const district=d?.pending?.kind==='district'||f.check.shot!=='network'
 const current=district?t('區域初查','District sweep'):f.inspecting>=0?code(f.inspecting):t('區域初查','District')
 const before=!!v&&f.before
 const head=f.error?t('請同步狀態','Refresh required'):
    !d?setup.head:
    before?t('疏通前','Before clearing'):
    v?v.remaining.length?t('仍有 ','')+v.remaining.length+t(' 處堵塞',' still blocked'):
        v.flagged.length?t('複查讀數異常','Check readings'):t('複查正常','Clear on recheck'):
    chosen?uncertain?t('位置未確定','Inconclusive'):known?label:t('未見堵塞','No clog'):
    f.auto?district?current:current+t(' · AI 檢查中',' · Checking'):t('檢查已暫停','Check paused')
 const sub=f.error?f.error==='stale'?t('狀態已更新','State changed'):t('檢查本機連線','Check local service'):
    !d?warning?t('輕微堵塞可能漏判','Weak signals can be missed'):setup.sub:
    v?before?summarize((v.points??[]).map(p=>code(p.site)),t,'clog'):
      v.remaining.length?summarize(v.remaining.map(code),t,'clog'):
        t('最高積水 ','Peak ')+cm(v.untreated.peak)+' → '+cm(v.actual.peak):
    chosen?statusLine(t,count,a!.confidence):
    district?count?t('雙井水位降幅 · 10 秒','Paired drop · 10 sec'):t('雨量 · 水位 · 流量','Rain · Level · Flow'):
    statusLine(t,count)+(d.pending?' · '+purpose(d.pending.purpose,t):'')
 const proposal=chosen&&!v&&!f.error?(best?t('AI 建議 · ','AI · '):t('已選 · ','Selected · '))+
    methodName(chosen.id,t)+(chosen.eligible===false?t(' · 可能殘留',' · Partial risk'):''):undefined
 const surface=d?f.surface:sim.surface
 const toggle=()=>{closeNote();if(!d)sim.above(!sim.surface);else f.ground()}
 const ground=flat?null:<button className="islandKey switchGround" data-switch-ground title={t('切換地面與地下 (R)','Street or below (R)')} onClick={toggle}>
     <Layers2/>{surface?t('地下','Below'):t('地面','Street')}</button>
 const tools=flat?null:f.auto?district?<div className="sectorCheck" data-sector-check role="img" aria-label={t('讀取六組共用儀表','Reading six paired meters')}>
     {a?.pairs.map((pair,i)=><span style={{animationDelay:i*.1+'s'}} key={pair[0]}/>)}</div>:
    f.inspecting>=0?<Echo {...{f,t,motion}}/>:null:district?null:
    <>{!d&&<button className="islandKey switchGround inspectInside" data-open-scan onClick={scan} title={t('管內掃描 (C)','Inside pipe (C)')}><ScanLine/>{t('管內','Inside')}</button>}{ground}</>
 return <InspectionBar {...{t,home,details,start,count,busy,head,sub,proposal,tools}} system="drains"
   check={f.check} canStart={!!points.length} repair={f.repair} restart={reset} verifyOnly={chosen?.kind==='wait'||!known}
   comparison={v?{before:f.before,toggle:f.flip}:undefined}
   onError={f.error?()=>void f.request(d?'sync':'ready'):undefined}
   warn={!!(f.error||!d&&warning||v?.remaining.length||uncertain||!v&&chosen?.eligible===false)}>
    {!d&&<RainControls {...{t,sim,disabled:busy,closeNote}}/>}
    {d?.forecast&&<StreetFocus {...{f,t,closeNote}}/>}
    {d?.forecast&&<ForecastTrack {...{f,t,ground}}/>}
 </InspectionBar>
}

export function FloodReadings({t,f,close,strategies}:{t:Txt;f:FloodControls;close:()=>void;strategies:()=>void}){
 const d=f.state!,a=d.agent,v=d.validation
 const choose=(o:Option)=>{close();if(o.id!==d.selected)void f.request('preview',o.id)}
 return <div className="jobDetails" data-drain-report>
   <div className="finding">
    <strong>{a.status==='located'?list(a.points??[]):a.status==='clear'?t('未發現堵塞','No clog detected'):
      a.status==='uncertain'||a.status==='conflict'?t('位置未確定','Inconclusive'):t('定位中','Locating')}</strong>
    <p>{t('整組信心 ','Set confidence ')}{pct(a.confidence)} · {a.count} {t('次檢查','visits')} · {fmt(a.spent)} {t('點','credits')} · {a.elapsed} s</p>
    {a.count>0&&<p>{t('區域初查 ','District ')}{fmt(a.fixedCost)} · {t('單井測試 ','Inlet tests ')}{fmt(a.spent-a.fixedCost)}</p>}
    <p data-sealed>{t('啟動時 AI 收到 0 筆讀數。設定和答案只留在模擬器。','The AI started with zero readings. Only the simulator holds the setup and answer.')}</p>
   </div>
   {v&&<div className="finding" data-verified>
    <h3>{t('處理後複查','Post-service check')}</h3>
    <p>{t('已疏通','Cleared')}　{list(v.clearedSites??[])}</p>
    <p>{t('仍有堵塞','Still blocked')}　{list(v.remaining)}</p>
     <p>{t('真實設定','Original setup')}　{v.points?.map(p=>code(p.site)+' '+fmt(p.loss,0)+'%').join(' · ')||'—'}</p>
     <p>{t('整組定位','Location match')}　{v.matched===null?t('未確定','Inconclusive'):v.matched?t('一致','Exact'):t('有偏差','Mismatch')}</p>
    <p>{t('處理前後最高積水','Peak with and without service')}　{cm(v.untreated.peak)} → {cm(v.actual.peak)}</p>
    <p>{t('峰值預測誤差','Peak error')}　{cm(v.error)}</p>
    <p>{t('複查水位回落異常','Slow drawdown on recheck')}　{list(v.flagged)}</p>
    <p>{t('雨量估計平均絕對誤差','Mean absolute rain error')}　{fmt(v.gaugeMae,2)} mm/h</p>
    <button className="studyLink" data-verified-strategies onClick={strategies}>
     {t('比較雨水渠檢查策略','Compare drain strategies')}<ChevronRight size={16}/>
    </button>
   </div>}
   {d.forecast&&<div className="drainMethods">
    <h3>{v?t('疏通紀錄','Service record'):t('選擇疏通方式','Select a method')}</h3>
    {d.forecast.options.length>1&&<p>{t('AI 只建議估計有至少 ','The AI requires at least ')}{pct(d.forecast.minimumCompletion,0)}
       {t(' 機會清除所有目標堵塞的方式，再比較積水、道路影響、時間及成本。',' estimated chance of clearing all targets, then weighs flooding, road impact, time and cost.')}</p>}
    {d.forecast.options.length===1&&<p>{t('未取得確切堵塞證據，保留現況再檢查。','The evidence is inconclusive or clear. Verify without dispatching crews.')}</p>}
    {d.forecast.options.map(o=><button key={o.id} data-option={o.id} aria-pressed={d.selected===o.id} disabled={!!v||!!f.busy} onClick={()=>choose(o)}>
      <strong>{methodName(o.id,t)}{d.forecast?.recommended===o.id&&<b>{t('AI 建議','AI pick')}</b>}</strong>
      <p>{subtitle(o,t)}</p>
      {o.completion!=null&&<small data-reliable={o.eligible}>{t('估計目標全部疏通 ','Estimated full clearance ')}
          {o.completion===1?'100%':o.completion<.001?'<0.1%':pct(o.completion)}{o.eligible===false?t(' · 可能殘留堵塞',' · May leave clogs'):''}</small>}
      <small>{t('最高積水 ','Peak ')}{cm(o.peak)} · {fmt(o.roads,1)} {t('條路','roads')} · {o.delay} s · {o.cost} {t('點','cr')}</small>
     </button>)}
    <p className="muted">{t('疏通效果為模擬假設。只計已定位的井口。排水恢復後，路面仍可能有積水。','Simulated effects apply to the identified targets. Surface water can remain after clearance.')}</p>
   </div>}
   {a.count>0&&<>
    <h3>{t('AI 檢查紀錄','AI inspection log')}</h3>
    <p className="muted">{t('兩井先共用一個儀表。AI 再單獨測試井口和對照井，比較第 3、6、10 秒的水位下降量。','Each meter covers two inlets. The AI then tests individual inlets and cross-checks the water level drop at 3, 6 and 10 seconds.')}</p>
    <ol className="probeTrail">
     {a.history.map((h,i)=><li key={i} data-visit={h.purpose}>
       <b>{i+1}</b>
       <div><strong>{h.site>=0?code(h.site)+' · ':''}{purpose(h.purpose,t)}</strong>
         {h.site<0?<small>{t('雨量計、主幹讀數、6 組雙井儀表','Gauges, trunk readings, 6 paired meters')}</small>:
          <small>{h.reading.map(n=>fmt(n,1)).join(' / ')} mm</small>}
       </div>
       {h.site>=0&&<span>{pct((i>0?a.history[i-1].posterior:a.initial)[h.site])} → {pct(h.posterior[h.site])}</span>}
     </li>)}
    </ol>
    <details className="logger">
     <summary>{t('區域初查 · 57 個感測讀數','District sweep · 57 readings')}</summary>
       <p>{t('12 個雨量計各讀 3 次。D04 水位、D09 和出水口的流量用於安排檢查次序。6 組儀表各量測 3 次雙井合計降幅，仍須分別檢查才能定位。','Twelve rain gauges report three times. D04 level, D09 flow and outlet flow help order visits. Six shared meters each report three paired water-level drops. Local tests separate the two sides.')}</p>
     <table><thead><tr><th>{t('雙井','Pair')}</th>{a.seconds.map(n=><th key={n}>{n} s</th>)}</tr></thead><tbody>
       {a.paired.map((row,i)=><tr key={i}><td>{a.pairs[i].map(code).join(' + ')}</td>{row.map((v,j)=><td key={j}>{fmt(v,1)}</td>)}</tr>)}
     </tbody></table>
     <p>{t('兩井合計水位下降量，單位為毫米。','Combined drop in millimetres.')}</p>
     <p>D04　{fmt(a.passive[0],1)} cm · D09　{fmt(a.passive[1],1)} L/s · OUT　{fmt(a.passive[2],1)} L/s</p>
     <table><thead><tr><th>mm/h</th>{[60,120,180].map(n=><th key={n}>{n} s</th>)}</tr></thead><tbody>
       {a.rainRates.map((_,i)=><tr key={i}><td>{code(i)}</td>{a.gauges.map((row,j)=><td key={j}>{fmt(row[i],1)}</td>)}</tr>)}
     </tbody></table>
    </details>
    <h3>{t('逐井估計','Inlet estimates')}</h3>
    <table><thead><tr><th>{t('井口','Site')}</th><th>mm/h</th><th>{t('估計堵塞','Est. loss')}</th><th>{v?t('複查','Recheck'):t('堵塞機率','Risk')}</th></tr></thead><tbody>
     {a.rainRates.map((rain,i)=>{
        const seen=a.history.some(r=>r.site===i)
        return <tr key={i}><td>{code(i)}{seen?' *':''}</td><td>{fmt(rain)}</td><td>{fmt(a.losses[i])+'%'}</td><td>{v?fmt(v.afterLoss[i])+'%':pct(a.posterior[i])}</td></tr>
     })}
    </tbody></table>
    <p className="muted">{t('* 已單獨量測。其餘為模型估計。','* Individually tested. Other values are model estimates.')}</p>
    {v&&<details className="logger">
      <summary>{t('處理後的獨立複查','Independent recheck after service')}</summary>
      <table><thead><tr><th>mm</th>{a.seconds.map(n=><th key={n}>{n} s</th>)}</tr></thead><tbody>
       {v.recheck.map((row,i)=><tr key={i}><td>{code(i)}</td>{row.map((v,j)=><td key={j}>{fmt(v,1)}</td>)}</tr>)}
      </tbody></table>
    </details>}
   </>}
   <p className="muted">{t('微小堵塞可能漏判。這是合成模擬，不可用作實際防洪預報。','Mild clogs may be missed. This synthetic simulation cannot provide a real flood forecast.')}</p>
 </div>
}
