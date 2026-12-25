import type {ReactNode} from 'react'
import {ChevronLeft,ChevronDown,Info,Pause,Play,RotateCcw,Check,Wrench} from 'lucide-react'
import {GlassButton} from '@/components/liquid-glass'
import {HarbourGlass} from './HarbourGlass'
import {type Txt,pct} from './model'
import type {Inspection} from './useInspection'

function HomeKey({home,t}:{home:()=>void;t:Txt}){
 return <button data-home className="islandKey" aria-label={t('返回城市','Back to city')} title={t('城市 (1)','City (1)')} onClick={home}><ChevronLeft/></button>
}

function Strip({children,drain=false}:{children:ReactNode;drain?:boolean}){
 return <HarbourGlass className={'island serviceCard'+(drain?' floodCard':' quickCard')}>{children}</HarbourGlass>
}
function Action({action,name,disabled=false,icon,children}:{action:()=>void;name:string;disabled?:boolean;icon?:ReactNode;children:ReactNode}){
 return <div className="quickActions"><GlassButton key={name} size="lg" material="tinted" className="strongAction bg-blue-600 text-white" data-job-action={name}
   disabled={disabled} icon={icon} iconPosition="start" onClick={action}><span className="actionText">{children}</span></GlassButton></div>
}

function Summary({head,sub,more,warn=false,choices=false,proposal}:{head:string;sub:string;more?:()=>void;warn?:boolean;choices?:boolean;proposal?:string}){
 const text=<span aria-live="polite" aria-atomic="true"><strong data-finding>{head}</strong><small>{sub}</small>{proposal&&<small data-recommendation>{proposal}</small>}</span>
 return more?<button className="readout estimate" data-details data-methods={choices||undefined} data-warning={warn||undefined} onClick={more}>{text}{choices?<ChevronDown/>:<Info/>}</button>:
    <div className="readout staticSummary" data-warning={warn||undefined}>{text}</div>
}
export const summarize=(codes:string[],t:Txt,unit='leak')=>codes.length>3?codes.length+
 (unit==='leak'?t(' 處漏水',' leaks'):t(' 處堵塞',' clogs')):codes.join(' · ')
export function statusLine(t:Txt,count:number,confidence?:number){
 return t('已檢查 ','')+count+t(' 次',count===1?' visit':' visits')+
   (confidence===undefined?'':' · '+pct(confidence))
}
export function selection(t:Txt,codes:string[],drain=false){
 const n=codes.length
 return n?{head:t('已選 ','')+n+(drain?t(' 處堵塞',n===1?' clog site':' clog sites'):t(' 處漏水',n===1?' leak site':' leak sites')),
    sub:n>4?t('再點一次可移除','Tap again to remove'):codes.join(' · ')}:
   {head:drain?t('點選堵塞位置','Tap clog sites'):t('點選漏水位置','Tap leak sites'),
    sub:drain?t('可多選 · 點空地放雨心','Tap open ground for rain'):t('可多選測點或水管','Select one or more pipes')}
}

type Props={
 t:Txt;system:'supply'|'drains';check:Inspection;count:number;busy:boolean
 head:string;sub:string;warn?:boolean;proposal?:string;verifyOnly:boolean
 canStart:boolean;home:()=>void;details:()=>void;start:()=>void;repair:()=>void;restart:()=>void
 comparison?:{before:boolean;toggle:()=>void}
 tools?:ReactNode;children?:ReactNode;onError?:(()=>void)
}

// A single action slot for both networks. The timer can only inspect. Only
// clicking the explicit confirmation can trigger a physical replay.
export function InspectionBar({t,system,check,count,busy,head,sub,warn,proposal,verifyOnly,canStart,
 home,details,start,repair,restart,comparison,tools,children,onError}:Props){
 const drain=system==='drains'
 const {auto,phase,locked}=check
 return <section className={'floatingInspector '+(drain?'floodPanel':'quickPanel')}
   data-phase={phase} data-mode={system} data-running={auto?'yes':'no'} data-usage={count}
   aria-label={drain?t('雨水渠檢查','Drain inspection'):t('供水檢查','Supply inspection')}>
   <Strip drain={drain}>
    {children}
    <div className="islandRow">
     <HomeKey {...{home,t}}/>
     <Summary {...{head,sub,warn,proposal}} choices={!!proposal} more={phase!=='setup'?details:undefined}/>
     {phase==='verified'&&comparison?
       <button data-before data-compare={drain||undefined} className="islandKey switchGround" aria-pressed={comparison.before}
         onClick={comparison.toggle}><RotateCcw/>{comparison.before?t('複查','After'):drain?t('疏通前','Before'):t('修復前','Before')}</button>:tools}
     {onError?<Action name="sync" action={onError} disabled={busy}>{t('同步','Sync')}</Action>:
      phase==='setup'?<Action name="start" action={start} disabled={busy||locked||!canStart} icon={<Play/>}>{busy?t('準備中','Preparing'):t('開始 AI 檢查','Start AI check')}</Action>:
      phase==='verified'?<Action name="restart" action={restart} disabled={busy}>{t('重新設定','Set up again')}</Action>:
      phase==='located'?<Action name="repair" action={repair} disabled={busy||locked} icon={verifyOnly?<Check/>:<Wrench/>}>
        {busy?t('複查中','Checking'):verifyOnly?t('複查','Verify'):drain?t('疏通並複查','Clear & verify'):t('修復並複查','Fix & verify')}</Action>:
      <Action name={auto?'pause':'resume'} disabled={!auto&&locked} action={check.toggle} icon={auto?<Pause/>:<Play/>}>
        {auto?t('暫停','Pause'):t('繼續檢查','Resume')}</Action>}
    </div>
   </Strip>
 </section>
}
