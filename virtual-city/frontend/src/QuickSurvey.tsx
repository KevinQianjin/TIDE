import {useEffect,useRef,type ReactNode} from 'react'
import {Layers2,ScanLine,ScanSearch,X} from 'lucide-react'
import {InspectionBar,selection,statusLine,summarize} from './InspectionBar'
import {HarbourGlass} from './HarbourGlass'
import {type Display,type Txt,type Network,pct,fmt,leakSize} from './model'
import type {Inspection} from './useInspection'

export function Sheet({title,t,close,children,small=false}:{title:string;t:Txt;close:()=>void;children:ReactNode;small?:boolean}){
 const ref=useRef<HTMLDialogElement>(null)
 useEffect(()=>{
   const dialog=ref.current!
   dialog.showModal()
   return()=>dialog.close()
 },[])
 return <dialog ref={ref} className={'sheet jobSheet'+(small?' timeWindow':'')} aria-label={title}
  onCancel={e=>{e.preventDefault();close()}} onClick={e=>{if(e.target===ref.current)close()}}>
   <HarbourGlass className="sheetFace"><div className="sheetBody">
     <header><h2>{title}</h2><button className="miniIcon" data-close onClick={close} aria-label={t('關閉','Close')}><X/></button></header>
     {children}
   </div></HarbourGlass>
 </dialog>
}

export type InitialSupply={
 sites:number[];severity:number;load:number;levels:Record<number,number>;editing:number|null
}

// The default belongs to the next site. Editing a single site never changes
// any other site, including the next one added from a pipe endpoint.
export function toggleLeak(d:InitialSupply,site:number):InitialSupply{
 const levels={...d.levels}
 if(d.sites.includes(site)){
   delete levels[site]
   const sites=d.sites.filter(k=>k!==site)
   return {...d,sites,levels,editing:d.editing===site?sites.at(-1)??null:d.editing}
 }
 levels[site]=d.severity
 return {...d,sites:[...d.sites,site],levels,editing:site}
}
function SupplySetup({draft:d,net,t,pending,customize}:Pick<Props,'net'|'t'|'pending'|'customize'>&{draft:InitialSupply}){
 const {editing:i,levels,sites}=d
 const mixed=i===null&&new Set(Object.values(levels)).size>1
 const grade=i!==null?levels[i]:mixed?'mixed':sites.length?levels[sites[0]]:d.severity
 const change=(k:number)=>customize(i===null?
   {...d,severity:k,levels:Object.fromEntries(sites.map(site=>[site,k]))}:
   {...d,levels:{...levels,[i]:k}})
 const who=i===null?t('全部','All'):net.nodes[i].code
 return <div className="setupDefaults" data-location={i===null?'all':who}>
    <div className="leakPicker">
     {sites.length===0?<strong>{t('漏水程度','Leak size')}</strong>:
      <select data-severity-target aria-label={t('調整漏水程度的位置','Adjust leak size for')} value={i??net.probes.length}
        disabled={pending} onChange={e=>{const k=+e.currentTarget.value;customize({...d,editing:k===net.probes.length?null:k})}}>
       <option value={net.probes.length}>{t('全部','All')}</option>
       {sites.map(k=><option key={k} value={k}>{net.nodes[k].code}</option>)}
      </select>}
     <select data-severity aria-label={(sites.length?who+' ':'')+t('漏水程度','Leak size')} value={grade}
        disabled={pending} onChange={e=>change(+e.currentTarget.value)}>
       {mixed&&<option value="mixed" disabled>{t('混合','Mixed')}</option>}
       {[0,1,2].map(k=><option key={k} value={k}>{leakSize(k,t)}</option>)}
     </select>
    </div>
    <label>{t('用水量','Demand')}
     <select data-load value={d.load} disabled={pending} onChange={e=>customize({...d,load:+e.currentTarget.value})}>
     {net.loads.map(v=><option key={v} value={v}>{Math.round(v*100)}%</option>)}</select>
    </label>
 </div>
}
type Props={
 flat:boolean
 draft:InitialSupply|null;customize:(draft:InitialSupply)=>void;start:()=>void;pending:boolean
 d:Display;net:Network;t:Txt;check:Inspection;home:()=>void;lens:()=>void
 details:()=>void;repair:()=>void;restart:()=>void;before:()=>void
}

export function QuickSurvey({d,net,t,check,draft,customize,start,pending,details,repair,home,lens,restart,before,flat}:Props){
 const {state:s,summary}=d
 const {auto}=check
 const ready=!draft&&!s.recommended
 const selected=draft?.sites.map(i=>net.nodes[i].code)??[]
 const count=draft?0:s.records.length,last=s.records.at(-1)
 const guessed=summary.choice==='OK'?t('未見漏水','No leak'):summarize(summary.choice.split('+'),t)
 const result=s.result,checked=result?.verification
 const done=!!checked&&!draft
 const district=check.shot!=='network'
 const active=s.recommended&&net.nodes[s.recommended.probe].code
 const uncertain=ready&&!summary.stop
 const setup=selection(t,selected)
 const head=draft?setup.head:
   checked?(!d.repaired?t('修復前','Before repair'):checked.remaining.length?t('仍有 ','')+checked.remaining.length+t(' 處漏水',' still leaking'):
     !checked.restored?t('複查讀數異常','Check readings'):t('複查正常','Repair verified')):
   ready?uncertain?t('位置未確定','Inconclusive'):guessed:
   district&&auto?t('區域初查','District sweep'):auto?(active||'')+t(' · AI 檢查中',' · Checking'):t('檢查已暫停','Check paused')
 const sub=draft?setup.sub:
    checked?(!d.repaired?summarize((result?.truth.key??'').split('+'),t):checked.remaining.length?
      summarize(checked.remaining.map(i=>net.nodes[i].code),t):t('節水 ','Saved ')+fmt(result!.saved)+t(' m³/日',' m³/d')):
    ready?statusLine(t,count,summary.confidence):
    district?count?t('雙點合計流量 · L/s','Shared flow · L/s'):t('7 組流量計 · J06','7 meters · J06'):
    summary.ambiguous?t('加測碼頭支線','Checking quay branch'):last?t('已檢查 ','')+count+t(' 次 · ',' visits · ')+fmt(last.reading[0])+' kPa':
      t('讀取水壓與流量','Pressure and flow')
 const tools=flat?null:ready?<button data-switch-ground onClick={lens} className="islandKey switchGround" title={t('切換地面與地下 (R)','Street or below (R)')}>
      <Layers2/>{d.layer==='surface'?t('地下','Below'):t('地面','Street')}</button>:
    !auto&&!district&&<button data-layer={d.layer==='lens'?'scan':'lens'} onClick={lens} className="islandKey lensKey"
   aria-label={d.layer==='lens'?t('全網','Network'):t('透視鏡','Lens')} title={t('透視鏡 (L)','Lens (L)')}>
   {d.layer==='lens'?<ScanLine/>:<ScanSearch/>}</button>
 return <InspectionBar {...{t,check,home,details,start,repair,restart,count,head,sub,tools}} system="supply" busy={pending}
   canStart={!!selected.length} warn={uncertain||!!(done&&checked?.remaining.length)}
   verifyOnly={uncertain||summary.choice==='OK'} comparison={{before:!d.repaired,toggle:before}}>
   {draft&&<SupplySetup {...{draft,net,t,pending,customize}}/>}
 </InspectionBar>
}

export function SupplyReadings({d,net,t}:{d:Display;net:Network;t:Txt}){
 const {state:s}=d, a=s.summary,r=s.result?.verification
 const actual=s.result?.truth.levels
 const visible=net.nodes.filter(n=>(a.location[n.id]??0)>.1||actual?.[n.code]!=null)
 const mode=(p:number[])=>p.indexOf(Math.max(...p))
 return <div className="jobDetails">
   <div className="finding">
    <strong>{a.stop?(a.choice==='OK'?t('未見漏水','No leak'):a.choice.replaceAll('+',' · ')):t('位置未確定','Inconclusive')}</strong>
    <p>{t('整組信心 ','Set confidence ')}{pct(a.confidence)} · {s.records.length} {t('次檢查','visits')} · {fmt(s.cost)} {t('點','credits')}</p>
   </div>
   {a.siteGrades&&a.loads&&s.records.length>0&&<div className="finding" data-estimates>
     <h3>{t('AI 推斷','AI estimates')}</h3>
     <p>{t('用水量','Demand')}　{Math.round(100*net.loads[mode(a.loads)])}% · {pct(Math.max(...a.loads))} {t('信心','confidence')}</p>
     {s.result&&<p>{t('複查後揭示用水量','Demand revealed after verification')}　{Math.round(100*s.result.truth.load)}%</p>}
     {visible.length>0&&<table data-site-estimates><thead><tr>
       <th>{t('測點','Site')}</th><th>{t('估計程度','Est. size')}</th><th>{t('信心','Certainty')}</th>{actual&&<th>{t('原設定','Set size')}</th>}
     </tr></thead><tbody>
      {visible.map(n=>{
        const p=a.siteGrades![n.id],best=mode(p)
        return <tr key={n.code} data-estimate={n.code}>
          <td>{n.code}</td><td>{leakSize(best-1,t)}</td><td>{pct(p[best],0)}</td>
          {actual&&<td data-actual-level={actual[n.code]??-1}>{leakSize(actual[n.code]??-1,t)}</td>}
        </tr>
      })}
     </tbody></table>}
   </div>}
   {r&&<div className="finding" data-repair-check>
     <h3>{t('維修後複查','After repair')}</h3>
     <p>{t('已修復','Repaired')}　{r.fixed.map(k=>net.nodes[k].code).join(' · ')||'—'}</p>
     <p>{t('仍漏水','Still leaking')}　{r.remaining.map(k=>net.nodes[k].code).join(' · ')||'—'}</p>
     <p>{t('入口流量','Inlet')}　{fmt(r.beforeFlow,2)} → {fmt(r.afterFlow,2)} L/s</p>
     <p>{t('最低水壓','Min pressure')}　{fmt(r.beforePressure)} → {fmt(r.afterPressure)} kPa</p>
     <p>{t('新增三次量測的平均值','Three new readings averaged')}　{fmt(r.readings.reduce((a,v)=>a+v[0],0)/3)} kPa · {fmt(r.readings.reduce((a,v)=>a+v[1],0)/3,2)} L/s</p>
     <p>{r.restored?t('複查讀數在容許範圍內','Readings within tolerance'):t('複查讀數偏離基線','Readings outside tolerance')}</p>
   </div>}
   {s.records[0]?.district&&<details className="logger" data-zone-flows>
     <summary>{t('J06 分區流量','J06 district meters')} · L/s</summary>
     {s.records[0].district.map((v,i)=><p key={i}>{net.nodes[2*i].code} + {net.nodes[2*i+1].code}　{fmt(v,2)}</p>)}
     <p className="muted">{t('分區測試在每兩個測點共用的穩壓旁路量測總流量。單憑這個讀數無法分辨哪一端漏水。','Each regulated bypass measures the combined flow of two sites. This alone cannot distinguish the leaking side.')}</p>
   </details>}
   <h3>{t('量測紀錄','Inspection log')}</h3>
   <table data-local-readings><thead><tr><th>{t('測點','Site')}</th><th>kPa</th><th>L/s</th><th>Δ kPa</th></tr></thead><tbody>
     {s.records.map(r=><tr key={r.step}><td>{net.nodes[r.probe].code}</td>{r.reading.slice(0,3).map((v,i)=><td key={i} title={t('量測前預測 ','Prior forecast ')+fmt(r.mean[i],2)}>{fmt(v,2)}</td>)}</tr>)}
   </tbody></table>
   {s.recommended&&<p>{t('下個測點','Next meter')}　{net.nodes[s.recommended.probe].code} · {fmt(s.recommended.bits,2)} bit</p>}
   <p className="muted">{t('AI 只接收帶誤差的分區流量、水壓、管段流量和壓差。用水量、漏點及各點程度都由讀數推斷。所有數據為合成模擬。','The AI infers demand, sites and each leak size from noisy district flows, pressure, pipe flow and pressure change. All readings are synthetic.')}</p>
 </div>
}
