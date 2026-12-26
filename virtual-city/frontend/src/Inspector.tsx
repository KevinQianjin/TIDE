import { ChevronLeft,Activity, BarChart3, ChevronDown, ChevronRight, CircleCheck, CircleHelp, CircleX, Coins, Eye, MapPin, MousePointer2, Network as NetworkIcon, Radar, ScanLine, ShieldQuestion, Sparkles, Target, TriangleAlert, Waves } from 'lucide-react'
import { GlassActionButton,GlassCard,GlassButton } from '@/components/liquid-glass'
import {hybrid} from './Materials'
import { fmt,pct,siteName, type Display,type Txt,type Network,type Prediction,type RecordRow,type Plan } from './model'

export function Channels({record,t}:{record:Prediction|RecordRow;t:Txt}){
 const read='reading' in record
 return <div className="channels">
   <div className="dataLine cols"><small>{t('測量項','Channel')}</small><small>{t('預測','Forecast')}</small><small>{read?t('讀數','Observed'):t('90% 區間','90% interval')}</small></div>
   {[t('水壓','Pressure'),t('流量','Flow'),t('壓差','ΔP')].map((name,i)=>{
     const [lo,hi]=record.interval[i], n=i===0?1:2
     const outside=read&&(record.reading[i]<lo||record.reading[i]>hi)
     return <div className="dataLine" key={i}>
       <span>{name} <small>{['kPa','L/s','kPa'][i]}</small></span>
       <strong>{fmt(record.mean[i],n)}</strong>
       {read?<strong className={outside?'negative':'good'}>{fmt(record.reading[i],n)}</strong>:<span className="bounds">{fmt(lo,n)} – {fmt(hi,n)}</span>}
     </div>
   })}
 </div>
}

type Props={d:Display;net:Network;t:Txt;plan:Plan|null;reading:RecordRow|undefined;
              preview:(v:boolean)=>void;repair:(v:boolean)=>void;rankings:()=>void;submit:()=>Promise<void>;reveal:()=>void;change:()=>void;restart:()=>void;
              home:()=>void;back:()=>void;compare:()=>void;history:()=>void;busy:boolean;touring:boolean;toggle:()=>void;minimized:boolean}
export function Inspector({d,net,t,plan,reading,preview,repair,rankings,submit,reveal,change,restart,back,compare,history,busy,touring,toggle,minimized,home}:Props){
 const {state:s,summary:stats,cn,selected:k}=d
 const scan=d.view!=='city'
 const review=d.step<s.records.length
 const isPhone=s.config.mode==='phone'
 const r=d.reveal?s.result:null
 const pending=review?null:s.pending
 const site=k===null?null:net.nodes[k]
 const rank=s.recommended
 const extra=k!==null&&net.probes[k]?.extra
 const isDefault=rank?.probe===k
 const fresh=!s.records.length
 const alarm=!pending&&reading?.alarm
 const finished=!r&&!pending&&!plan
 const config=s.config
 const demo=config.mode==='demo'
 const label=demo?t('引導示範','Guided'):isPhone?t('評審連線','Paired'):config.mode==='lab'?t('研究模式','Lab'):t('自由挑戰','Challenge')
 const title=r?t('真值比對','Case review'):review?t('觀測回放','Playback'):pending?t('預測已鎖定','Forecast locked'):alarm?t('模型發出警報','Anomaly detected'):stats.ambiguous?t('兩條支線，讀數相同','Indistinguishable'):fresh?t('找出漏水點','Locate the leak'):finished?t('探測完成','Survey complete'):t('定位進度','Leak survey')
 const confidence=stats.choice==='OK'?t('無洩漏','No leak'):stats.choice
 const outcome=stats.ambiguous?'QA / QB':confidence
 const lock=s.waiting||busy||touring||review
 const nextTitle=pending?t('執行測量','Run test'):extra?t('預測支線流量','Forecast branch'):t('預測測量值','Predict readings')
 const showChange=!isPhone&&!r&&!pending&&!review&&s.used>0&&s.used<s.config.budget
 return <div className={'floatingInspector'+(minimized?' collapsed':'')}>
   <GlassCard material={scan?'tinted':'clear'} className={scan?'caseCard bg-[#062038] text-white':'caseCard'} surface={hybrid?'frosted':'liquid'} tint={.64} blur={14} tintAmount={.79} tintColor="#e0f2ff2b">
    <div className="caseIntro">
      {!touring&&<button data-home className="miniIcon" onClick={home} aria-label={t('返回城市','Back to city')}><ChevronLeft size={19}/></button>}
      <span className={'caseMode'+(alarm?' alert':'')}><i/>{alarm?t('異常','Alert'):label}</span>
      <button className="caseCount" aria-label={t('觀測紀錄','History')} disabled={touring} onClick={history}>{t('探測','Tests')} <b>{s.used}</b> / {s.config.budget}{s.extra&&t(' + 1 支線',' + 1 extra')}</button>
      <button className="miniIcon" onClick={toggle} aria-label={minimized?t('展開','Expand'):t('收起','Collapse')}><ChevronDown size={18}/></button>
    </div>
    {minimized?<button className="miniTitle" onClick={toggle}><strong>{title}</strong><span>{fresh?net.worlds+' '+t('種情境','states'):outcome+' '+pct(stats.confidence)}</span></button>:<>
    <div className="caseScroll" key={s.episode+'-'+s.revision+'-'+d.step}>
      <h1>{title}</h1>
      {fresh&&!pending&&!r&&<>
        <p className="lead">{t('從水壓和流量推斷隱藏故障。AI 每次只看三個讀數。','Locate a hidden fault from pressure and flow. The agent sees just three readings per visit.')}</p>
        <div className="introMetrics">
         <div><NetworkIcon/><div><b>{net.worlds}</b><span>{t('候選情境','Possible states')}</span></div></div>
         <div><MapPin/><div><b>{net.standard}</b><span>{t('標準測點','Test stations')}</span></div></div>
        </div>
      </>}
      {r?<div className="resultBox">
        {r.unresolved?<div className="outcome"><ShieldQuestion/>{t('未能區分兩條支線','Branches unresolved')}</div>:<div className={'outcome '+(r.correct?'good':'negative')}>{r.correct?<CircleCheck/>:<CircleX/>}{r.correct?t('故障位置命中','Diagnosis matched'):t('位置未命中','Diagnosis missed')}</div>}
        <div className="compareGrid">
          <div><small>{t('AI 推斷','AI estimate')}</small><strong>{outcome}</strong><span>{stats.ambiguous?t('尚未區分','Unresolved'):pct(stats.confidence)}</span></div>
          <div><small>{t('模擬真值','Ground truth')}</small><strong>{r.truth.key==='OK'?t('無洩漏','No leak'):r.truth.key}</strong><span>{fmt(r.truth.leaks.reduce((a,b)=>a+b,0),2)} L/s</span></div>
        </div>
        {r.truth.site>=0&&<div className="experiment">
          <div role="group" aria-label={t('模擬修復','Repair simulation')}>
            <button data-scenario="before" disabled={touring} aria-pressed={!d.repaired} onClick={()=>repair(false)}>{t('故障狀態','Fault')}</button>
            <button data-scenario="after" disabled={touring} aria-pressed={d.repaired} onClick={()=>repair(true)}>{t('模擬修復','Simulate repair')}</button>
          </div>
          <div className="evidence"><span>{t('總供水量','Inlet flow')}</span><b>{fmt((d.repaired?r.repair:r.truth).flow[0],2)} L/s</b></div>
          {d.repaired&&<p>{t('保持用水需求不變並修復全部漏點，24 小時的模擬節水量約為 ','At constant demand, fixing all leaks would save about ')}<b>{fmt(r.saved)} m³</b>{t('。',' in 24 hours.')}</p>}
        </div>}
        {r.changes.map((c,i)=><p key={i}>{t('測量後變更','Edit after visit')} {c.after}　{c.previous.key} → {c.state.key}<br/>{t('檢出','Alarm')} {c.detected??'—'}　{t('定位','Located')} {c.located??'—'}　{t('類別恢復','Class')} {c.recovered??'—'}</p>)}
        <div className="evidence"><span>{t('未測點預測','Unseen forecasts')}</span><b>{r.unseen}</b></div>
        <div className="evidence"><span>{t('水壓 RMSE','Pressure RMSE')}</span><b>{fmt(r.rmse[0],2)} kPa</b></div>
        <div className="evidence"><span>{t('流量 RMSE','Flow RMSE')}</span><b>{fmt(r.rmse[1],2)} L/s</b></div>
        <div className="evidence"><span>{t('僅憑讀數重建','Observation replay')}</span><b>{r.replay?t('一致','Match'):t('不一致','Mismatch')}</b></div>
        <button className="linkBtn" onClick={compare}>{t('查看各測點誤差','Station errors')}<ChevronRight/></button>
      </div>:pending?<div>
         <p className="lead">{pending.unused?t('已在讀取前保存預測及 90% 區間。這個測點尚未測量。','First visit. The forecast and its 90% interval are saved before observing.'):t('此測點已有觀測。這次用於覆測。','Repeat visit for verification.')}</p>
         <Channels record={pending} t={t}/>
         <div className="experiment">
           <div role="group" aria-label={t('閥門模擬','Valve simulation')}>
             <button data-valve="normal" disabled={touring} aria-pressed={!d.valve} onClick={()=>preview(false)}>{t('正常供水','Normal flow')}</button>
             <button data-valve="restrict" disabled={touring} aria-pressed={d.valve} onClick={()=>preview(true)}>{t('預覽節流','Throttle valve')}</button>
           </div>
           <div className="evidence"><span>{t('預計水壓','Est. pressure')}</span><b>{fmt(d.valve?pending.restricted.pressure[pending.probe]:pending.mean[0],2)} kPa</b></div>
           <div className="evidence"><span>V{String(net.probes[pending.probe].valve+1).padStart(2,'0')} · {t('閥門流量','Valve flow')}</span><b>{fmt((d.valve?pending.restricted:stats).flow[net.probes[pending.probe].valve],2)} L/s</b></div>
           <p className="hint">{t('壓差是節流後的壓力變化。預覽只用已知讀數，不消耗次數。','ΔP is the change under throttling. The preview uses prior readings and costs no visits.')}</p>
         </div>
       </div>:!fresh&&<>
        {alarm&&<p className="alertBox"><TriangleAlert size={18}/>{t('讀數與先前模型不符，AI 已從新觀測重新推斷。','The readings conflict with the previous model. The estimate has restarted from this observation.')}</p>}
        {stats.ambiguous?<p className="noteBox"><ShieldQuestion/>{t('標準測點只能看見兩條支線的合流。加裝一個流量計，可直接測量其中一條。','Standard stations see combined quay flow. A portable meter can isolate a branch.')}</p>:null}
        <div className="diagnosis"><small>{t('最可能位置','Likely fault')}</small><strong>{outcome}</strong><b>{stats.ambiguous?t('各約 50%','≈50% each'):pct(stats.confidence)}</b></div>
        <div className="bar"><i style={{width:stats.confidence*100+'%'}}/></div>
        <div className="subline"><span>{t('候選情境','States ≥ 0.01%')} {stats.worlds}</span><span>{fmt(stats.entropy,2)} bit</span></div>
        {stats.stop&&!alarm&&!stats.ambiguous&&<p className="stop"><CircleCheck/>{t('已達 95% 決策門檻，可揭曉或繼續監測。','95% threshold met. Reveal or keep monitoring.')}</p>}
        {reading&&<div className="observation">
          <div className="subline"><b>{t('最近讀數','Last reading')} · {net.nodes[reading.probe].code}</b><span>{t('成本','Cost')} {fmt(s.cost,1)}</span></div>
          <Channels record={reading} t={t}/>
        </div>}
       </>}
      {!r&&!review&&!finished&&site&&<div className="planBox">
        <div className="subline"><span>{pending?t('已選測點','Committed station'):extra?t('額外儀器','Portable meter'):isDefault?t('AI 建議測點','AI recommendation'):t('手動選擇','Manual selection')}</span>{!pending&&<button className="linkBtn" onClick={rankings} disabled={lock}>{t('更換','Change')} <ChevronRight/></button>}</div>
        <div className="stationName"><span className="siteTag">{site.code}</span> {siteName(site,cn)}</div>
        <div className="reasons"><span>{fmt(site.depth,2)} m</span><span><Sparkles/>{fmt(pending?.bits??plan?.bits??0,2)} bit</span><span><Coins/>{fmt(pending?.cost??plan?.cost??0,1)} {t('點','credits')}</span></div>
      </div>}
      {finished&&!review&&<p className="lead">{!s.extra?t('標準預算用完，可揭曉或另選支線測量。','Budget spent. Reveal or add a branch meter.'):t('測量已結束，可以揭曉。','No visits remain. Reveal the result.')}</p>}
    </div>
    <div className="actionFooter">
     {review?<GlassButton className="primary bg-blue-600 text-white" size="lg" material="tinted" onClick={back}>{t('返回最新觀測','Back to live')}</GlassButton>
      :r?<GlassButton key="restart" className="primary bg-blue-600 text-white" material="tinted" size="lg" onClick={restart}>{t('再做一次實驗','New experiment')}</GlassButton>
      :touring?<div className="waiting"><Activity/>{t('自動演示中','Guided run in progress')}</div>
      :s.waiting?<div className="waiting"><Radar/>{t('等待評審回傳讀數','Waiting for the judge')}</div>
      :!finished?<GlassActionButton key={s.revision} className="primary bg-blue-600 text-white" size="lg" material="tinted" pendingLabel={t('計算中','Working')} errorLabel={t('重試','Retry')} onAction={submit}>{nextTitle}</GlassActionButton>
      :!s.extra?<GlassButton icon={<ScanLine/>} size="lg" onClick={rankings}>{t('選擇額外測量','Add a meter')}</GlassButton>:null}
     {!touring&&!review&&!r&&!pending&&!fresh&&<div className="rowActions">
      {showChange&&<button className="subBtn" disabled={busy} onClick={change}><Waves/>{t('變更故障','Edit fault')}</button>}
      {isPhone?<span className="hint">{t('請在評審端揭曉','Reveal on phone')}</span>:<button className="subBtn" disabled={busy} onClick={reveal}><Eye/>{t('揭曉','Reveal')}</button>}
     </div>}
    </div>
    </>}
   </GlassCard>
 </div>
}
