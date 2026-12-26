import {useEffect,useRef,useState,type ReactNode} from 'react'
import {ArrowUpRight, X, Check, CirclePlay, ChevronRight, Download, Expand, Glasses, Languages, ListFilter, Play, Radio, RefreshCw, Settings2, ShieldCheck, SquareArrowOutUpRight, Smartphone, Target, TriangleAlert} from 'lucide-react'
import { GlassButton } from '@/components/liquid-glass'
import { GlassDialog,GlassDialogContent,GlassDialogTitle,GlassDialogDescription,GlassDialogFooter,GlassDialogClose } from '@/components/liquid-glass/glass-dialog'
import { RangeSlider } from '@/components/liquid-glass/controls/RangeSlider'
import { Switch } from '@/components/liquid-glass/controls/Switch'
import { get,toCSV } from './api'
import { type Config,type Network,type State,type Txt,type Strategy,type Command,type Plan,defaults,fmt,pct,siteName } from './model'
import {linkLanguage,initialChinese} from './Locale'
import {ClockControls,type CityClock} from './Clock'
import {hybrid} from './Materials'
import { Channels } from './Inspector'

type Basic={t:Txt;net:Network;s:State;cn:boolean}
export type Pop='stations'|'new'|'change'|'reveal'|'compare'|'help'|'pair'|'study'|'launch'|'time'|null
export type Page='survey'|'timeline'|'science'|'controls'
export type Options={motion:boolean;flow:boolean;labels:boolean}
export function Modal({title,close,children,compact=false}:{compact?:boolean;title:string;close:()=>void;children:ReactNode}){
 const ref=useRef<HTMLDialogElement>(null)
 useEffect(()=>{
   const d=ref.current!
   d.showModal()
   return ()=>{d.close()}
 },[])
 return <dialog aria-label={title} className={compact?'sheet timeWindow':'sheet'} ref={ref} onCancel={close} onClick={e=>{if(e.target===ref.current)close()}}>
   <div className="sheetBody"><header><h2>{title}</h2><button className="miniIcon" aria-label={initialChinese()?'關閉':'Close'} onClick={close}><X/></button></header>{children}</div>
 </dialog>
}
export function Method({mode,t}:{mode:string;t:Txt}){
 return <>{strategy(t)[mode]??mode}</>
}
function strategy(t:Txt):Record<string,string>{
 return {adaptive:t('資訊與成本','Gain per cost'),value:t('預期決策價值','Decision value'),eig:t('最大資訊增益','Information gain'),horizon:t('前瞻兩步','Two-step search'),random:t('隨機測點','Random'),fixed:t('依序巡查','Fixed route'),portable:t('加裝支線儀器','Branch meter'),no_monitor:t('停用變化檢測','No monitor')}
}
export function ScenarioFields({config,assign,t,cn,net,random=true,mapped=false}:{config:Config;assign:(patch:Partial<Config>)=>void;t:Txt;cn:boolean;net:Network;random?:boolean;mapped?:boolean}){
 function label(site:string){
   if(site==='OK')return t('無洩漏','No leak')
   return site.split('+').map(part=>{const match=net.nodes.find(n=>n.code===part);return part+(match?' '+siteName(match,cn):'')}).join(' + ')
 }
 const single=config.site&&config.site!=='OK'&&!config.site.includes('+')
 return <>
  <label className="field">{t('隱藏故障','Hidden fault')}
    <select value={config.site??''} onChange={e=>assign({site:e.target.value||null})}>
      {random&&<option value="">{t('隨機密封，操作員也看不到答案','Blind draw, hidden from operator')}</option>}
      {net.sites.map(site=><option key={site} value={site}>{label(site)}</option>)}
    </select>
  </label>
  {config.site&&!mapped&&<div className="pairFields">
   {single&&<label className="field">{t('洩漏強度','Leak strength')}
    <select value={config.severity??1} onChange={e=>assign({severity:+e.target.value})}>
      {[t('輕微','Small'),t('中等','Medium'),t('嚴重','Large')].map((item,i)=><option value={i} key={i}>{item}</option>)}
    </select>
   </label>}
   <label className="field">{t('用水負荷','Demand')}
    <select value={config.load??1} onChange={e=>assign({load:+e.target.value})}>{net.loads.map(x=><option key={x} value={x}>{Math.round(x*100)}%</option>)}</select>
   </label>
  </div>}
 </>
}

function Configure({t,cn,net,s,change,submit,busy}:{change:boolean;submit:(c:Config)=>void;busy:boolean}&Basic){
 const [config,set]=useState<Config>({...defaults,mode:'challenge'})
 const assign=(patch:Partial<Config>)=>set(c=>({...c,...patch}))
 const demo=config.mode==='demo'
 const lab=config.mode==='lab'
 return <>
  {change?<p>{t('下一次讀數將來自新情境。AI 不會收到變更訊息。示範模式留空會套用固定的下一個故障。','The next reading comes from a new case. The agent receives no change flag. A blind edit in guided mode uses the scripted change.')}</p>:<>
    <div className="choiceSet">{(['demo','challenge','lab'] as const).map((key,i)=><button key={key} onClick={()=>assign({mode:key})} aria-pressed={config.mode===key}>{[t('引導示範','Guided'),t('自由挑戰','Challenge'),t('實驗室','Lab')][i]}</button>)}</div>
    <p>{demo?t('固定的碼頭案例，依次展示預測、模糊支線與額外測量。','A repeatable case with two ambiguous branches and an extra test.'):lab?t('選擇探測策略、讀數噪聲及預算，對照同一個隱藏案例。','Compare probe policies on the same case, budget and noise level.'):t('選好位置後密封，或者由系統秘密抽取一個情境。','Choose a fault before sealing or let the system draw a hidden scenario.')}</p>
  </>}
  {!demo&&<ScenarioFields {...{config,assign,t,cn,net}} mapped={change&&s.config.mode==='map'}/>}
  {change&&s.config.mode==='map'&&<p className="muted">{t('多點模式固定使用中等洩漏及 100% 用水負荷。','Mapped cases use medium leaks at 100% demand.')}</p>}
  {lab&&<>
    <div className="pairFields">
      <label className="field">{t('選點策略','Policy')}<select value={config.strategy} onChange={e=>assign({strategy:e.target.value as Strategy})}>{['adaptive','eig','value','horizon','random','fixed'].map(x=><option key={x} value={x}>{strategy(t)[x]}</option>)}</select></label>
      <label className="field">{t('讀數種子','Noise seed')}<input type="number" min={0} max={2147483646} value={config.seed} onChange={e=>assign({seed:Math.max(0,Math.min(2147483646,Math.round(+e.target.value)))})}/></label>
    </div>
    <div className="labSliders">
     <RangeSlider min={1} max={24} step={1} startIcon="none" endIcon="none" value={config.budget} label={t('標準測量次數','Standard visits')} theme="light" onChange={budget=>assign({budget})}/>
     <RangeSlider min={.25} max={4} step={.25} startIcon="none" endIcon="none" label={t('噪聲倍率','Noise scale')} value={config.noise} theme="light" onChange={noise=>assign({noise})}/>
     <Switch theme="light" label={t('檢測變化並重估','Detect changes and reset')} checked={config.monitor} onChange={monitor=>assign({monitor})}/>
    </div>
  </>}
  {!change&&s.records.length>0&&<p className="muted">{t('開新實驗會清空這次紀錄。可先到「紀錄」匯出。','A new run clears this timeline. Export it first under History.')}</p>}
  <GlassButton disabled={busy} className="wide bg-blue-600 text-white" size="lg" material="tinted" onClick={()=>submit(demo?{...defaults}:config)}>{change?t('套用秘密變更','Apply hidden edit'):t('建立並密封','Start sealed run')}</GlassButton>
 </>
}

function Stations({s,t,net,cn,pick}:{pick:(k:number)=>void}&Basic){
 const list=net.probes.map((p,i)=>s.ranking.find(r=>r.probe===i)??s.advice.find(r=>r.probe===i)??{probe:i,bits:null,cost:p.cost,value:null})
 return <>
  <p>{s.used>=s.config.budget?t('標準測量已用完，可另選一條支線。','Standard visits used up. Choose one branch if needed.'):t('選擇下一站。選站不會扣除次數。','Choose your next station. Selecting it costs no visits.')}</p>
  <div className="tableHead ranks"><span>{t('測點','Station')}</span><span>{t('資訊增益','Gain')} / bit</span><span>{t('成本','Cost')}</span></div>
  {list.map((r,i)=>{
    if(!s.allowed.includes(i))return null
    const n=net.nodes[i]
    const rec=s.recommended?.probe===i
    return <div key={i}>
     {i===net.standard&&<p className="callout">{t('額外支線儀器，每局限一次，另計成本。','Portable meter. One extra visit per run at its own cost.')}</p>}
     <button className={'rankItem ranks'+(rec?' picked':'')} onClick={()=>pick(i)}>
      <span>{n.code} {siteName(n,cn)} {rec&&<b>AI</b>}</span><strong>{r.bits===null?'—':fmt(r.bits,3)}</strong><span>{fmt(r.cost)}</span>
     </button>
    </div>
  })}
  <p className="muted">{t('策略','Policy')} · <Method mode={s.config.strategy} t={t}/>　{t('成本以模擬點數計算。','Costs are simulated credits.')}</p>
 </>
}

function Pair({t,cn}:{t:Txt;cn:boolean}){
 const [data,set]=useState<{urls:string[];local:string;lan:boolean}>()
 const [code,update]=useState('')
 const [index,pick]=useState(0)
 const [error,fail]=useState(false)
 useEffect(()=>{get<{urls:string[];local:string;lan:boolean}>('pair').then(set).catch(()=>fail(true))},[])
 useEffect(()=>{if(data?.urls[index])import('qrcode').then(q=>q.toDataURL(linkLanguage(data.urls[index],cn),{width:230,margin:2})).then(update).catch(()=>fail(true))},[data,index,cn])
 return <>
  <p>{t('評審在另一個畫面保管故障設定，只回傳讀數。揭曉時才交出最後的情境。','The judge keeps the case on a separate screen. Only readings are sent until the final reveal.')}</p>
  {data?.urls.length?<div className="pairCode">
   {code&&<img src={code} alt={t('評審連線碼','Pairing code')}/>}
   {data.urls.length>1&&<select onChange={e=>pick(+e.target.value)} value={index}>{data.urls.map((u,i)=><option key={i} value={i}>{u.split('#')[0]}</option>)}</select>}
   <p>{t('僅用可信任的本地網路，配對碼請保密。','Use a trusted LAN and keep the pairing code private.')}</p>
  </div>:<p className="callout">{t('預設只在本機運行。若要以手機連線，請先關閉服務，再以 PHONE.bat 啟動並連至同一個可信任網路。','Local only. For phone pairing, stop the server and start PHONE.bat on a trusted shared LAN.')}</p>}
  {error&&<p>{t('無法取得配對碼','Pairing unavailable')}</p>}
  {data&&<a href={linkLanguage(data.local,cn)} target="_blank" rel="noopener" className="uiBtn"><Smartphone size={18}/>{t('本機開啟評審畫面','Open judge view on this computer')}<ArrowUpRight size={16}/></a>}
 </>
}

function Study({t}:{t:Txt}){
 type Benchmark={total:number;seeds:number;groups:{mode:string;scenario:string;noise:number;shift:boolean;n:number;acc8:number;visits:number;stopLoss:number;detected:number;recovered:number;alarm:number;coverP:number;coverQ:number;coverD:number}[]}
 const [report,load]=useState<Benchmark>()
 const [tab,scenario]=useState(0)
 const dynamic=tab===1
 const [failed,fail]=useState(false)
 useEffect(()=>{get<Benchmark>('report').then(r=>r?load(r):fail(true)).catch(()=>fail(true))},[])
 const adaptive=report?.groups.filter(r=>r.scenario==='static'&&r.mode==='adaptive').sort((a,b)=>Number(a.shift)-Number(b.shift)||a.noise-b.noise)??[]
 const data=report?.groups.filter(r=>r.scenario===(dynamic?'change':'static')&&r.noise===1&&!r.shift)??[]
 return <>
  <div className="choiceSet">
   <button aria-pressed={tab===0} onClick={()=>scenario(0)}>{t('固定故障','Stationary')}</button>
   <button aria-pressed={dynamic} onClick={()=>scenario(1)}>{t('中途變更','Change')}</button>
   <button aria-pressed={tab===2} onClick={()=>scenario(2)}>{t('區間校準','Coverage')}</button>
  </div>
  {!report?<p>{failed?t('尚無本機報告。','No report available.'):t('讀取中…','Loading…')}</p>:tab===2?<>
    <p>{t('預測的 90% 區間能涵蓋多少新讀數？每局先用「資訊與成本」測量八次，再用未到訪過的測點檢驗。','How often does a new reading land inside its 90% interval? After eight visits using Gain per cost, test a station held out from that run.')}</p>
    <div className="reportTable intervalReport">
      <div className="tableHead bench"><span>{t('噪聲','Noise')}</span><span>{t('水壓','Pressure')}</span><span>{t('流量','Flow')}</span><span>{t('壓差','ΔP')}</span></div>
      {adaptive.map(r=><div className="bench cell" key={r.shift?'shift':r.noise}>
        <div><b>{r.shift?t('參數偏移','Shift'):'× '+r.noise}</b><small>n={r.n}</small></div>
        {[r.coverP,r.coverQ,r.coverD].map((v,i)=><div key={i}><strong>{pct(v)}</strong><div className="bar"><i style={{width:100*v+'%'}}/></div></div>)}
      </div>)}
    </div>
    <p className="muted">{t('每局取編號最小的未訪標準測點，加入獨立噪聲。每項比例分開計算。參數偏移組的真實摩擦因數為 0.026，需求增加 2.5%，模型並不知情。','First unused standard station by index, with independent noise. Channels are scored separately. Shift uses actual friction 0.026 and 2.5% more demand, hidden from the model.')}</p>
    <p className="muted">{t('模擬案例總計','Total synthetic runs')} {report.total.toLocaleString('en')} · {t('僅為合成實驗','Simulation only')}</p>
  </>:<>
   <p>{t('海隅灣合成基準，每局 8 次測量。命中要求故障位置完全相符，雙故障須同時命中。','Synthetic harbour benchmark, eight visits. Correct diagnosis requires the exact set of fault locations.')}</p>
   <div className="reportTable">
    <div className="tableHead bench"><span>{t('策略','Policy')}</span><span>{t('命中','Exact')}</span><span>{dynamic?t('檢出','Alarm'):t('均次','Visits')}</span><span>{dynamic?t('恢復','Recovery'):t('損失','Loss')}</span></div>
    {data.map(r=><div className="bench cell" key={r.mode}>
     <div><b><Method mode={r.mode} t={t}/></b><small>n={r.n}</small><div className="bar"><i style={{width:(100*r.acc8)+'%'}}/></div></div>
     <strong>{pct(r.acc8)}</strong><span>{dynamic?pct(r.detected):fmt(r.visits,2)}</span><span>{dynamic?pct(r.recovered):fmt(r.stopLoss,2)}</span>
    </div>)}
   </div>
   <p className="muted">{dynamic?t('變更發生在第 2 至 5 次訪問之後。恢復率計入所有變更，要求先檢出，且真實等價類的後驗達到 90%。','The hidden change follows visit 2–5. Recovery needs an alarm and ≥90% mass on the new true class. Denominator includes all changes.'):t('均次是達到真實等價類 90% 的首次探測，未達計 9。損失為 95% 信心時停止的測量成本加誤判罰分。加裝儀器組的 8 次預算含該次支線測量。','Visits to 90% mass on the true class, unresolved scored 9. Loss combines test costs with an error penalty at a 95% confidence stop. The meter arm counts its extra visit inside eight.')}</p>
   <p className="muted">{t('這些結果只適用於此合成模型，並非市政現場驗證。','Results are for the synthetic network only. No municipal field validation.')}</p>
  </>}
 </>
}

export function Overlays({s,t,net,cn,close,pop,send,pick,startTour,busy,clock,weather}:{weather:boolean;clock:CityClock;close:()=>void;pop:Pop;send:(cmd:Command)=>Promise<State>;pick:(i:number)=>void;startTour:()=>void;busy:boolean}&Basic){
 const names={
  time:t('城市時間','City time'),new:t('新實驗','New experiment'),change:t('秘密變更故障','Hidden change'),reveal:t('揭曉故障位置','Reveal the case'),help:t('如何調查','How to survey'),
  compare:t('逐站比對','Station comparison'),stations:t('選擇測點','Select station'),study:t('策略對照','Benchmark'),pair:t('配對評審裝置','Pair judge device'),launch:t('自動演示','Guided tour')}
 if(!pop)return null
 if(pop==='launch'&&!hybrid)return <Modal title={names.launch} close={close}>
   <p>{t('約 90 秒，從新實驗開始，示範預測、加裝儀器、秘密變更、揭曉與模擬修復。這會取代目前的實驗。','A 90-second run through forecasts, an extra meter, a hidden edit, the reveal and a simulated repair. This replaces the current case.')}</p>
   <GlassButton className="wide bg-blue-600 text-white" material="tinted" size="lg" icon={<Play/>} onClick={startTour}>{t('播放','Play')}</GlassButton>
 </Modal>
 if(pop==='launch')return <GlassDialog open onOpenChange={v=>{if(!v)close()}}>
   <GlassDialogContent>
     <GlassDialogTitle>{names.launch}</GlassDialogTitle>
     <GlassDialogDescription>{t('開啟新的示範局，帶你體驗預測、加裝儀器、秘密變更和揭曉。會取代目前的實驗。','A 90-second run through forecasts, an extra meter, a hidden edit, the reveal and a simulated repair. This replaces the current case.')}</GlassDialogDescription>
     <GlassDialogFooter><GlassDialogClose>{t('取消','Cancel')}</GlassDialogClose><GlassDialogClose variant="solid" onClick={startTour}>{t('播放','Play')}</GlassDialogClose></GlassDialogFooter>
   </GlassDialogContent>
 </GlassDialog>
 const basic={s,net,t,cn}
 return <Modal compact={pop==='time'} title={names[pop]} close={close}>
   {pop==='time'&&<ClockControls {...{t,clock,weather}}/>}
   {pop==='stations'&&<Stations {...basic} pick={i=>{pick(i);close()}}/>}
   {(pop==='new'||pop==='change')&&<Configure {...basic} busy={busy} change={pop==='change'} submit={settings=>{send({op:pop,settings}).then(close).catch(()=>{})}}/>}
   {pop==='reveal'&&<>
     <p>{t('揭曉會結束這次實驗，顯示密封的故障位置及其與 AI 推斷的差距。','Revealing ends the run and compares the hidden fault with the estimate.')}</p>
     <GlassButton className="wide bg-blue-600 text-white" material="tinted" size="lg" disabled={busy} data-confirm-reveal onClick={()=>{send({op:'reveal',forRevision:s.revision}).then(close).catch(()=>{})}}>{t('結束並揭曉','End and reveal')}</GlassButton>
    </>}
   {pop==='help'&&<ol className="helpList">{[
    t('在城市選「供水檢查」或「雨水渠診斷」，系統會自動巡查。按「暫停」或 Esc 可接手。1、2、3 分別切換城市、供水及雨水渠，不花檢查點數。','From the city, choose Leak check or Flood check to start. Pause or press Esc to take over. Keys 1, 2 and 3 open City, Supply and Drains without spending credits.'),
    t('點選水管或井口即可標記疑點。標記只留在本頁，檢查才會扣點。拖曳可旋轉，雙指或滾輪可縮放，按 0 回到全景。','Tap a pipe or inlet to flag an issue. Flags stay in this tab. Only visits spend credits. Drag to orbit, pinch or scroll to zoom, and press 0 to reset the camera.'),
    t('供水可在圖上選測點、鎖定預測及預覽節流。按空白鍵量測一次。QA 和 QB 需要另付點數加裝流量計。按 L 看局部透視。','On the supply map, pick a station to lock a forecast or preview a valve adjustment. Space takes one reading. Distinguishing QA from QB needs an extra meter. L opens the lens.'),
    t('按「設漏」，依次點選多個漏水位置，再點一次取消該點。按「開始檢查」後，AI 從觀測推斷位置。按「原實驗」恢復之前進度。','Select Set leaks and tap multiple sites. Tap again to deselect. Start check runs inference from observations. Original restores the previous experiment.'),
    t('雨水渠可直接拖動降雨與堵塞滑桿。點井口設雨心，再點別處新增雨心。點回某個雨心可調整雨勢。重疊範圍採當地較強的雨勢。','Drag the rain and clog sliders on the drain map. Tap an inlet to place a rain centre and another to add one. Select each centre to adjust it. The stronger local intensity applies where cells overlap.'),
    t('逐井設定不同堵塞程度，調至 0% 即疏通。點「管內掃描」查看水流。「以此診斷」會暫存原盲測，完成後按「盲測」返回。','Set each blockage separately. 0% clears it. Inside shows pipe flow. Diagnose saves the original blind trial while testing your draft. Tap Blind to return.'),
    t('拖動時間軸查看未來 30 分鐘。按 R 切換地面與地下。點診斷摘要比較方案，預覽後才可執行。結果來自合成模擬，不能用於實際防洪。','Scrub the 30-minute forecast. R switches between street and drains. Tap the summary to compare plans. Preview before execution. This synthetic model cannot guide real flood decisions.'),
    t('點時鐘設定時間或跟隨本機。按 P 漫遊，可跟車、跟船或跟人。街道視角用 WASD 移動，拖曳環視，H 收起介面。','Tap the clock to set a time or follow this device. Press P to follow a bus, ferry or walker. In Street, use WASD to move, drag to look around and H to hide controls.'),
    t('點供水摘要可回看紀錄或揭曉。在原實驗中，可於兩次檢查之間秘密變更故障。右上角「⋯」提供演示和設定。','Tap the supply summary for history or reveal. In the original run, the hidden fault can change between checks. Open ⋯ for the tour and settings.')
   ].map((line,i)=><li key={i}>{line}</li>)}</ol>}
   {pop==='pair'&&<Pair t={t} cn={cn}/>}
   {pop==='study'&&<Study t={t}/>}
   {pop==='compare'&&s.result&&<>
     <p>{t('揭曉後按最後一次推理比較。壓力單位為 kPa，洩漏量單位為 L/s。','Final pressure estimates and simulated truth in kPa. Leak rate in L/s.')}</p>
     <div className="tableHead bench"><span>{t('位置','Site')}</span><span>{t('推斷','Estimate')}</span><span>{t('真值','True')}</span><span>{t('洩漏','Leak')}</span></div>
     {s.result.truth.pressure.map((p,i)=><div className="cell bench" key={i}><span>{net.nodes[i].code} {siteName(net.nodes[i],cn)}</span><span>{fmt(s.summary.pressure[i])}</span><span>{fmt(p)}</span><b>{fmt(s.result!.truth.leaks[i],2)}</b></div>)}
   </>}
 </Modal>
}
