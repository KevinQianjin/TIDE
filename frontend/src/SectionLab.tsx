import {useEffect,useRef,useState,useMemo} from 'react'
import {ChevronLeft,ChevronRight,X,Play,Pause,RotateCcw,ScanLine,Move3D,ArrowRight} from 'lucide-react'
import {GlassButtonGroup,GlassButtonGroupItem} from '@/components/liquid-glass'
import type {StormControls} from './DrainPanel'
import {lossAt,setLoss,setIntensity,mmss,inlets,conduits,DURATION,RAIN_END,type StormFrame} from './storm'
import {fmt,type Txt} from './model'
import {SectionScan} from './scene/section'
import './section.css'

function Plot({frames,second,t}:{frames:StormFrame[];second:number;t:Txt}){
 const water=frames[second]
 const top=Math.max(.05,frames[1].inflow,...frames.map(f=>f.outflow))
 const make=(key:'inflow'|'outflow')=>frames.filter((_,i)=>i%3===0).map((q,i)=>(i?'L':'M')+fmtPath(q.second*300/DURATION)+','+fmtPath(60-54*q[key]/top)).join(' ')
 const curves=useMemo(()=>[make('inflow'),make('outflow')],[frames])
 const pos=second*300/DURATION
 return <div className="drainPlot">
  <div className="subline"><span><i/>{t('流入','Runoff')} {fmt(water.inflow*1000,0)}</span><span><i/>{t('排海','Outlet')} {fmt(1000*water.outflow,0)} L/s</span></div>
  <svg viewBox="0 0 300 65" role="img" aria-label={t('十五分鐘雨水流量曲線，首八分鐘降雨','Runoff and outfall rates. Rain ends at eight minutes.')}>
   <rect x="0" y="0" width={300*RAIN_END/DURATION} height="60" fill="#308fed" opacity=".13"/>
   {[6,33,60].map(y=><path key={y} d={'M0 '+y+' H300'} stroke="#64acda" strokeOpacity=".31" strokeDasharray="2 3"/>)}
   <path d={curves[0]} fill="none" stroke="#67a7ff" strokeWidth="1.66"/>
   <path d={curves[1]} fill="none" stroke="#50ffe2" strokeWidth="2"/>
   <path d={'M'+pos+' 0 V63'} stroke="#d7f4ff" strokeWidth="1.2"/>
   <circle cx={pos} cy={60-54*water.outflow/top} r="3.1" fill="#50ffe2" stroke="#064569"/>
  </svg>
  <div className="stormTimes"><span>0</span><span>{t('停雨','Rain ends')} 08:00</span><span>15:00</span></div>
 </div>
}
function fmtPath(n:number){return n.toFixed(2)}

export function SectionLab({sim,t,motion,language,close}:{sim:StormControls;t:Txt;motion:boolean;language:()=>void;close:()=>void}){
 const dialog=useRef<HTMLDialogElement>(null),canvas=useRef<HTMLCanvasElement>(null)
 const scanner=useRef<SectionScan|null>(null)
 const [side,set]=useState<'cut'|'face'|'user'>('cut')
 const [failed,fail]=useState(false)
 const {event,configure,focus,layer,select,second,seek,frames,reference}=sim
 useEffect(()=>{
   const pane=dialog.current
   if(!pane||!canvas.current)return
   pane.showModal()
   try{scanner.current=new SectionScan(canvas.current)}
   catch(e){console.error(e);fail(true)}
   return ()=>{scanner.current?.dispose();scanner.current=null;pane.close()}
 },[])
 useEffect(()=>{if(layer)scanner.current?.set(layer,motion)},[layer,motion])
 if(!layer||!frames||!reference)return null
 const {frame}=layer
 const delta=frame.spilled-reference.spilled
 const item=frame.items[focus],e=conduits[focus],code=inlets[focus].code
 const lost=lossAt(event,focus)
 const action=(v:number)=>configure(setLoss(event,focus,v))
 const aim=(front:boolean)=>{set(front?'face':'cut');scanner.current?.aim(front)}
 const move=(n:number)=>select((focus+n+conduits.length)%conduits.length)
 const spill=item.spill>.000001
 const state=spill?t('井口溢流','Overflow'):item.ratio>=1?t('滿管','Full bore'):item.ratio>.001?t('未滿管','Part full'):t('空管','Empty')
 return <dialog className="sectionLab" ref={dialog} aria-labelledby="sectionTitle"
   onCancel={e=>{e.preventDefault();close()}} onKeyDown={e=>{
     if(e.key.toLowerCase()==='c'&&!e.ctrlKey&&!e.metaKey&&!e.altKey){e.preventDefault();close()}
   }}>
   <header className="sectionHeader">
     <ScanLine className="sectionIcon" size={24}/>
     <h2 id="sectionTitle">{t('管內斷層掃描','Pipe section scan')}</h2>
     <div className="sectionPager">
       <button aria-label={t('上一段','Previous pipe')} data-pipe-prev onClick={()=>move(-1)}><ChevronLeft/></button>
       <strong data-section-node>{code} <ArrowRight size={15}/> {inlets[e.b].code}</strong>
       <button aria-label={t('下一段','Next pipe')} data-pipe-next onClick={()=>move(1)}><ChevronRight/></button>
     </div>
     <button className="sectionLang" onClick={language}>{t('EN','繁')}</button>
     <button className="sectionClose" data-section-exit aria-label={t('返回雨水渠','Return to drains')} onClick={close}><X/></button>
   </header>
   <div className="sectionArea">
     <div className="sectionCanvas">
       <canvas ref={canvas} aria-label={t('放大管段，拖曳以旋轉','Enlarged pipe. Drag to turn.')}
         onPointerDown={e=>{e.currentTarget.setPointerCapture(e.pointerId);scanner.current?.grab(e.clientX,e.clientY)}}
         onPointerMove={e=>{if(e.currentTarget.hasPointerCapture(e.pointerId)){scanner.current?.move(e.clientX,e.clientY);set('user')}}}
         onLostPointerCapture={()=>scanner.current?.release()}/>
       <div className="scopeTop"><span data-status={spill?'spill':item.ratio>=1?'full':'ok'}>{state}</span><b>Ø {fmt(e.diameter*1000,0)} mm</b><b>{fmt(e.slope*1000,1)} ‰</b></div>
       <div className="scopeBottom">
         <span className="scopeRing">{t('橙色弧線表示堵塞','Orange arc marks blockage')}</span>
         <GlassButtonGroup className="bg-[#0c2740] text-white" material="tinted" size="md" tint={.69} aria-label={t('掃描方向','Scan angle')}>
           <GlassButtonGroupItem data-angle="cut" onClick={()=>aim(false)} aria-pressed={side==='cut'}><Move3D/>{t('立體','Oblique')}</GlassButtonGroupItem>
           <GlassButtonGroupItem data-angle="face" onClick={()=>aim(true)} aria-pressed={side==='face'}><ScanLine/>{t('正視','End view')}</GlassButtonGroupItem>
         </GlassButtonGroup>
       </div>
       {failed&&<div className="scopeError">{t('請開啟 WebGL 2。仍可操作下方數據。','Enable WebGL 2. Data controls are still available.')}</div>}
     </div>
     <aside>
       <div className="sectionValues">
         <div><label>{t('水深／內徑','Depth / diameter')}</label><output data-ratio>{fmt(item.ratio*100,1)}<small> %</small></output></div>
         <div><label>{t('管段流量','Discharge')}</label><output data-channel>{fmt(item.flow*1000,0)}<small> L/s</small></output></div>
         <div><label>{t('井內水深','Shaft depth')}</label><output>{fmt(item.depth,2)}<small> m</small></output></div>
         <div><label>{t('井口溢流','Surface spill')}</label><output data-channel-spill className={spill?'hot':''}>{fmt(item.spill*1000,0)}<small> L/s</small></output></div>
       </div>
       <div className="sectionSettings">
         <label><span>{event.centre!==undefined&&event.centre<12?inlets[event.centre].code+t(' 雨心',' rain'):t('降雨強度','Rain intensity')} <b>{event.rain} mm/h</b></span>
           <input type="range" data-section-rain min="0" max="180" step="1" value={event.rain} onChange={e=>configure(setIntensity(event,+e.currentTarget.value))}/></label>
         <label><span>{code} · {t('堵塞','Capacity lost')} <b>{lost}%</b></span>
           <input type="range" data-section-loss min="0" max="100" step="1" value={lost} onChange={e=>action(+e.currentTarget.value)}/></label>
       </div>
       <details className="stormEvidence">
        <summary>{t('流量與蓄水','Flow and storage')}</summary>
        <Plot {...{frames,second,t}}/>
        <div className="evidence"><span>{t('井深','Shaft height')}</span><b>{fmt(inlets[focus].depth,2)} m</b></div>
        <div className="evidence"><span>{t('排水上限','Capacity')}</span><b>{fmt(item.capacity*1000,0)} L/s</b></div>
        <div className="evidence"><span>{t('管網蓄水','In storage')}</span><b>{fmt(frame.stored)} m³</b></div>
        <p className="hint" data-benefit>{delta>.05?t('若所有渠管暢通，累計溢流可減少 ','Keeping all drains clear avoids ')+fmt(delta)+t(' m³。',' m³.'):t('選一個檢查井可測試堵塞。每次更改會從零重算。','Pick a manhole to test one blockage. Edits recalculate from the start.')}</p>

        <p>{t('合成降雨持續八分鐘。地面水紋只標示溢流位置，不代表水浸面積或深度。','Eight minutes of synthetic rain. Street ripples indicate spill locations, without predicting flood extent or depth.')}</p>
       </details>
       <p>{t('拖曳可旋轉管段。更改參數後會從零重算。','Drag to rotate. Edits rerun the storm from its start.')}</p>
     </aside>
   </div>
   <div className="scopeTrack">
     <button data-section-play onClick={sim.toggle} aria-label={sim.running?t('暫停','Pause'):t('播放','Play')}>{sim.running?<Pause/>:<Play/>}</button>
     <button data-section-reset onClick={()=>seek(0)} aria-label={t('回到起點','Rewind')}><RotateCcw/></button>
     <b>{mmss(second)}</b>
     <input aria-label={t('降雨時間軸','Storm time')} data-section-time type="range" min="0" max={DURATION} step="1" value={second} onChange={e=>seek(+e.currentTarget.value)}/>
     <span>15:00</span><em>20×</em>
   </div>
 </dialog>
}
