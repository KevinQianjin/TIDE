import {useState,useEffect} from 'react'
import {ChevronRight,ArrowUpRight,CircleHelp,Download,ChevronLeft,X,Smartphone,Maximize,Minimize,FileJson,BarChart3,PackageOpen,Play,Pause} from 'lucide-react'
import {GlassButton} from '@/components/liquid-glass'
import { RangeSlider } from '@/components/liquid-glass/controls/RangeSlider'
import { Switch } from '@/components/liquid-glass/controls/Switch'
import {toCSV} from './api'
import {Channels} from './Inspector'
import {type Display,type Txt,type Network,type State,fmt,pct,siteName} from './model'
import {Method,type Page,type Pop,type Options} from './Tools'

function exportFile(s:State,net:Network,format:'csv'|'json'){
 const data=format==='csv'?toCSV(s,net):JSON.stringify({schema:'black-box-trace/v1',network:net,state:s},null,2)
 const href=URL.createObjectURL(new Blob([data],{type:format==='csv'?'text/csv':'application/json'}))
 const a=document.createElement('a');a.href=href;a.download='BBX-'+s.episode+'.'+format
 a.click();window.setTimeout(()=>URL.revokeObjectURL(href),2500)
}

type Group={n:number;correct:number;accuracy:number;randomAccuracy:number;abstained:number;probes:number;cost:number;randomCost:number;saved:number;events:{f1:number};peakMaeCm:number;calibrationCoverage:number}
type Report={profiles:number;paired:number;candidates:number;groups:{single:Group;weak:Group;healthy:Group};mass:{joint_relative:number};validation:{n:number;improved:number;peakMaeCm:number}}
function FloodStudy({t}:{t:Txt}){
 const [report,set]=useState<Report|null>(null)
 const [error,fail]=useState(false)
 useEffect(()=>{
   const c=new AbortController()
   fetch('/api/flood/report',{signal:c.signal}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(set).catch(()=>{if(!c.signal.aborted)fail(true)})
   return()=>c.abort()
 },[])
 if(!report)return <p className="hint">{error?t('未能讀取實驗報告','Report unavailable'):t('載入中…','Loading…')}</p>
 const a=report.groups.single,b=report.groups.healthy,w=report.groups.weak,v=report.validation
 const row=(s:string,n:string)=><div className="evidence"><span>{s}</span><b>{n}</b></div>
 return <div data-flood-study>
   <h3>{t('排水診斷 · 獨立測試','Drainage · Holdout tests')}</h3>
   <p className="hint">{report.profiles}{t(' 種已知雨勢，',' known rain profiles · ')}{fmt(report.paired,0)}{t(' 組配對試驗。',' paired trials.')}</p>
   {row(t('單點堵塞','Single blockage'),fmt(a.n,0))}
   {row(t('定位正確率','Location accuracy'),pct(a.accuracy,2))}
   {row(t('未作判斷','Abstentions'),fmt(a.abstained,0))}
   {row(t('平均檢查次數','Mean visits'),fmt(a.probes,2))}
   {row(t('成本節省','Cost saved'),pct(a.saved,2))}
   <p className="hint">{t('相同檢查預算下，隨機選點平均耗費 ','Random visits cost ')}{fmt(a.randomCost,2)}{t(' 點，自主檢查平均 ',' credits versus ')}{fmt(a.cost,2)}{t(' 點。未判斷的樣本也列入分母。',' for active sensing. Abstentions count as misses.')}</p>
   <h3>{t('未來 30 分鐘','Next 30 minutes')}</h3>
   {row(t('溢流事件 F1','Spill event F1'),fmt(a.events.f1,4))}
   {row(t('峰值平均絕對誤差','Peak depth MAE'),fmt(a.peakMaeCm,2)+' cm')}
   {row(t('校準區間涵蓋率','Interval coverage'),pct(a.calibrationCoverage,2))}
   {row(t('最大水量誤差','Max water error'),(report.mass.joint_relative*100).toExponential(2)+'%')}
   {row(t('干預後峰值下降','Lower after dispatch'),v.improved+' / '+v.n)}
   {row(t('干預後峰值誤差','Post-action MAE'),fmt(v.peakMaeCm,2)+' cm')}
   <h3>{t('壓力測試','Stress tests')}</h3>
   {row(t('無堵塞判斷正確','Correctly clear'),b.correct+' / '+b.n)}
   {row(t('弱訊號定位正確','Weak signal hits'),w.correct+' / '+w.n)}
   {row(t('弱訊號未作判斷','Weak signal abstentions'),fmt(w.abstained,0))}
   <p className="hint">{t('人工地形，合成感測數據。已知未來雨勢，最多一處堵塞。尚未用實地水浸資料驗證。','Synthetic terrain and sensors. Known future rain and at most one blockage. No field validation.')}</p>
 </div>
}

type Props={net:Network;d:Display;t:Txt;page:Page;fps:number;live:boolean;options:Options;update:(o:Partial<Options>)=>void;back:()=>void;open:(p:Pop)=>void;jump:(n:number)=>void;full:boolean;fullscreen:()=>void}
export function Drawer({net,d,t,page,fps,live,options,update,back,open,jump,full,fullscreen}:Props){
 const s=d.state
 const title=page==='timeline'?t('觀測紀錄','History'):page==='science'?t('研究與對照','Research'):t('操作與顯示','Controls')
 const [auto,play]=useState(false)
 const [interval,speed]=useState(1)
 const r=s.records[d.step-1]
 useEffect(()=>{
   if(!auto)return
   if(d.step>=s.records.length){play(false);return}
   const timer=setTimeout(()=>jump(d.step+1),1800/interval)
   return()=>clearTimeout(timer)
 },[auto,d.step,interval,jump])
 function row(icon:React.ReactNode,label:string,action:()=>void,desc?:string){
  return <button className="drawerLink" onClick={action}>{icon}<div>{label}{desc&&<small>{desc}</small>}</div><ChevronRight/></button>
 }
 return <section className="drawer" aria-label={title}>
  <header><h2>{title}</h2><button className="miniIcon" onClick={back} aria-label={t('返回','Back')}><X size={20}/></button></header>
  {page==='timeline'&&(s.records.length?<>
    <div className="visitHeading">
     <span className="siteTag">{net.nodes[r.probe].code}</span><b>{siteName(net.nodes[r.probe],d.cn)}</b>
     <small>{r.step} / {s.records.length}</small>
    </div>
    {r.alarm&&<p className="alertBox">{t('模型已重估','Model restarted')}</p>}
    {s.records.length>1&&<RangeSlider theme="light" label={t('測量序號','Visit')} step={1} min={1} max={s.records.length} value={d.step} startIcon="none" endIcon="none" onChange={(n)=>{play(false);jump(n)}}/>}
    <div className="playRow">
     <button className="miniIcon" onClick={()=>jump(d.step-1)} aria-label={t('上一次','Previous')} disabled={d.step<=1}><ChevronLeft/></button>
     <button className="miniIcon" onClick={()=>{if(d.step===s.records.length)jump(1);play(!auto)}} aria-label={t('回放','Play')} disabled={s.records.length<2}>{auto?<Pause/>:<Play/>}</button>
     <button className="miniIcon" onClick={()=>jump(d.step+1)} aria-label={t('下一次','Next')} disabled={d.step===s.records.length}><ChevronRight/></button>
     <select aria-label={t('回放速度','Speed')} value={interval} onChange={e=>speed(+e.target.value)}>{[.5,1,2,4].map(n=><option value={n} key={n}>{n}×</option>)}</select>
    </div>
    <Channels t={t} record={r}/>
    <div className="evidence"><span>{t('最大概率','Top estimate')}</span><b>{r.summary.choice}　{pct(r.summary.confidence)}</b></div>
    <div className="evidence"><span>{t('不確定度','Uncertainty')}</span><b>{fmt(r.before,2)} → {fmt(r.summary.entropy,2)} bit</b></div>
    <div className="evidence"><span>{t('變化概率','Change likelihood')}</span><b>{pct(r.summary.hazard)}</b></div>
    <h3>{t('推理過程','Inference over time')}</h3>
    <div className="bars">{s.records.map((rec,i)=><button key={i} aria-label={t('測量 ','Visit ')+(i+1)} className={i+1===d.step?'picked':''} onClick={()=>jump(i+1)}><i style={{height:(rec.summary.confidence*68)+'px'}}/>{i+1}</button>)}</div>
    <p className="hint">{t('柱高為每次測量後，最可能位置的概率。','Each bar shows confidence in the leading diagnosis after that visit.')}</p>
    <div className="rowActions">
     <GlassButton icon={<Download/>} onClick={()=>exportFile(s,net,'csv')}>CSV</GlassButton>
     <GlassButton icon={<FileJson/>} onClick={()=>exportFile(s,net,'json')}>JSON</GlassButton>
    </div>
   </>:<p className="emptyPanel">{t('完成首次測量後，可以逐步回看並匯出紀錄。','Complete a test to replay and export readings.')}</p>)}
  {page==='science'&&d.layer==='drain'&&<FloodStudy t={t}/>}
  {page==='science'&&d.layer!=='drain'&&<>
    <div className="evidence"><span>{t('本局策略','Policy')}</span><b><Method mode={s.config.strategy} t={t}/></b></div>
    <div className="evidence"><span>{t('候選情境','States')}</span><b>{net.worlds}</b></div>
    <div className="evidence"><span>{t('標準測點等價類','Observable classes')}</span><b>{net.classes}</b></div>
    <div className="evidence"><span>{t('噪聲倍率','Noise scale')}</span><b>{s.config.noise}×</b></div>
    <div className="evidence"><span>{t('測量成本','Visit costs')}</span><b>{fmt(s.cost)} {t('點','credits')}</b></div>
    <h3>{t('目前最可能的解釋','Leading diagnoses')}</h3>
    {d.summary.top.map(a=><div className="keyRow" key={a.key}><span>{a.key==='OK'?t('無洩漏','No leak'):a.key}</span><div className="bar"><i style={{width:(a.prob*100)+'%'}}/></div><b>{pct(a.prob)}</b></div>)}
    {row(<BarChart3/>,t('查看評測數據','Compare policies'),()=>open('study'))}
    <a href={d.cn?'/board?lang=zh-Hant':'/board?lang=en'} target="_blank" rel="noopener" className="drawerLink"><PackageOpen/><div>{t('原版物理棋盤','Physics board')}<small>{t('1,320 個世界，27 種標準發射','1,320 worlds, 27 standard probes')}</small></div><ArrowUpRight/></a>
    <p className="hint">{t('水力模型以穩態壓力和流量作合成實驗，並無現場測量。','The synthetic hydraulic model uses steady pressure and flow. No field measurements.')}</p>
   </>}
  {page==='controls'&&<>
    {row(<CircleHelp/>,t('操作說明','How to survey'),()=>open('help'))}
    {d.layer!=='drain'&&row(<Smartphone/>,t('配對評審裝置','Pair a judge device'),()=>open('pair'))}
    {row(full?<Minimize/>:<Maximize/>,full?t('退出全螢幕','Exit fullscreen'):t('全螢幕','Fullscreen'),fullscreen)}
    <h3>{t('場景顯示','Scene')}</h3>
    <div className="labSliders">
     <Switch theme="light" label={t('動態效果','Motion')} checked={options.motion} onChange={motion=>update({motion})}/>
     <Switch theme="light" label={t('測點標籤','Station labels')} checked={options.labels} onChange={labels=>update({labels})}/>
     <Switch theme="light" label={t('流向粒子','Flow markers')} checked={options.flow} onChange={flow=>update({flow})}/>
    </div>
    <div className="evidence"><span>{t('畫面更新','Render rate')}</span><b>{options.motion&&fps?fps+' fps':'—'}</b></div>
    <div className="evidence"><span>{t('同步連線','Live link')}</span><b>{live?t('已連線','Connected'):t('重新連線中','Reconnecting')}</b></div>
   </>}
 </section>
}
