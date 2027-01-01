import {useEffect,useRef,useState} from 'react'
import {CloudRain,ArrowRight,ArrowUp,ArrowDown,ArrowLeft,Crosshair,Waves,Pipette,Ship,BusFront,Footprints,ScanLine,Check,ChevronUp,Camera,RotateCw} from 'lucide-react'
import {HarbourGlass} from './HarbourGlass'
import {GlassButtonGroupItem} from '@/components/liquid-glass'
import {leakSize} from './model'
import {Marks,type MapControl} from './MapActions'
import {riskClass,streetDepth} from './flood'
import {inlets,conduits,lossAt,rainCells} from './storm'
import {HarbourView} from './scene/HarbourView'
import {siteName, fmt, type Display, type Network, type Txt} from './model'

import {DistrictMeters,IncidentWindow} from './SurveyScene'

export function Stage({net,d,t,choose,frame,control,map,openMap,pinpoint=()=>{}}:{openMap:()=>void;pinpoint?:(i:number)=>void;map:MapControl;net:Network;d:Display;t:Txt;choose:(i:number)=>void;frame:(fps:number)=>void;control:{current:HarbourView|null}}){
 const canvas=useRef<HTMLCanvasElement>(null),pins=useRef<HTMLDivElement>(null),north=useRef<HTMLDivElement>(null)
 const [attempt,restart]=useState(0)
 const [notice,notify]=useState<'loading'|'recovering'|'stalled'|'unavailable'>('loading')
 const canRetry=notice==='stalled'||notice==='unavailable'
 const [angle,setAngle]=useState('port')
 const tap=useRef<{id:number;x:number;y:number;menu:boolean}|null>(null)
 useEffect(()=>{
   const c=canvas.current!
   let timer=0
   const lost=()=>{
     tap.current=null
     notify('recovering')
     window.clearTimeout(timer)
     timer=window.setTimeout(()=>notify('stalled'),5000)
   }
   const restored=()=>{window.clearTimeout(timer);notify('loading')}
   const end=(e:Event)=>setAngle((e as CustomEvent).detail||'custom')
   try{control.current=HarbourView.create(c,net,pins.current!,frame,north.current)}
   catch(e){console.error(e);control.current=null}
   if(!control.current){notify('unavailable');return}
   notify('loading')
   c.addEventListener('webglcontextlost',lost)
   c.addEventListener('webglcontextrestored',restored)
   c.addEventListener('trackingend',end)
   return()=>{
     window.clearTimeout(timer)
     c.removeEventListener('webglcontextlost',lost)
     c.removeEventListener('webglcontextrestored',restored)
     c.removeEventListener('trackingend',end)
     control.current?.dispose();control.current=null
   }
 },[net,attempt])
 useEffect(()=>{control.current?.set(d)},[d,net,attempt])
 const [anglesOpen,showAngles]=useState(false)
 const anglesRef=useRef<HTMLDialogElement>(null)
 useEffect(()=>{
   const dialog=anglesRef.current
   if(!dialog||!anglesOpen)return
   dialog.showModal()
   return()=>dialog.close()
 },[anglesOpen])
 const [hit,pickPipe]=useState({id:-1,x:0,y:0})
 const scan=d.view!=='city'&&d.layer!=='surface'
 useEffect(()=>{control.current?.refreshNotes()},[map.target,map.marked,map.enabled])
 useEffect(()=>{
   if(map.target||d.following){pickPipe({id:-1,x:0,y:0});control.current?.pipeAt(-1,-1)}
 },[map.target,d.following])
 const storm=d.storm
 const cells=storm?rainCells(storm.event):[]
 const drain=storm&&!storm.surface&&hit.id>=0?conduits[hit.id]:null
 const probe=!storm&&hit.id>=0?net.edges[hit.id]:null
 const truth=d.view==='compare'&&d.reveal?d.state.result:null
 const source=truth?(d.repaired?truth.repair:truth.truth):(d.valve?d.state.pending?.restricted:null)??d.summary
 const q=source.flow[hit.id]
 const aiming=(x:number,y:number)=>{
   if(!scan||storm?.surface||map.target||d.following)return
   const id=control.current?.pipeAt(x,y)??-1
   if(id<0&&hit.id<0)return
   pickPipe({id,x:Math.max(10,Math.min(innerWidth-222,x+17)),y:Math.max(78,Math.min(innerHeight-146,y-100))})
 }
 useEffect(()=>{pickPipe({id:-1,x:0,y:0});control.current?.pipeAt(-1,-1)},[d.view,d.layer,d.step,d.state.episode,storm?.surface,attempt])
 useEffect(()=>{setAngle('port');showAngles(false)},[d.view,d.state.episode,d.immersive,attempt])
 useEffect(()=>{
   const key=(e:KeyboardEvent)=>{if(e.key==='Escape'&&!d.immersive&&!document.querySelector('dialog[open]'))setAngle('port')}
   window.addEventListener('keydown',key)
   return ()=>window.removeEventListener('keydown',key)
 },[d.immersive])
 const go=(action:string)=>{
   if(!['in','out','left','right'].includes(action))setAngle(action==='home'?'port':action)
   control.current?.go(action)
 }
 const canCompare=d.reveal&&d.state.result
 const heat=d.view==='inference'||d.view==='compare'
 const many=storm
   ?!!storm.analysis&&(!storm.surface||storm.focus<0)&&(!!storm.analysis.sites||cells.length>=5||storm.analysis.risk.filter(p=>p>=.12).length>=5)
   :(d.dispatch?.sites.length??0)>=5||d.state.config.mode==='map'&&d.layer==='scan'&&heat&&
    ((truth?.truth.sites?.length??0)>=5||d.summary.location.filter(p=>p>.12).length>=5)
 return <>
    <canvas key={attempt} ref={canvas} className="city" style={{cursor:drain?'pointer':scan&&probe?'crosshair':undefined}}
      onPointerMove={e=>{
        const p=tap.current
        if(p&&Math.hypot(p.x-e.clientX,p.y-e.clientY)>7)tap.current=null
        if(!e.buttons&&e.pointerType!=='touch')aiming(e.clientX,e.clientY)
      }}
      onPointerDown={e=>{
        tap.current=scan&&!storm?.surface&&e.button===0&&e.isPrimary?{id:e.pointerId,x:e.clientX,y:e.clientY,menu:!!map.target}:null
        if(map.target)map.close()
        if(e.pointerType==='touch')aiming(e.clientX,e.clientY)
        else aiming(-1,-1)
      }}
      onPointerCancel={()=>{tap.current=null}}
      onPointerUp={e=>{
        const p=tap.current;tap.current=null
        if(map.enabled&&scan&&!storm?.surface&&p?.id===e.pointerId&&Math.hypot(p.x-e.clientX,p.y-e.clientY)<=7){
          const k=control.current?.pickPipe(e.clientX,e.clientY,e.pointerType==='touch')??-1
          if(k>=0){aiming(-1,-1);map.choose({id:k,edge:true})}
          else if(storm&&map.editing&&!p.menu){
            const at=control.current?.rainAt(e.clientX,e.clientY)
            if(at)map.rainAt(at.x,at.z)
          }
        }
      }}
      onDoubleClick={()=>{if(!map.editing){map.close();go('home')}}} onPointerLeave={e=>{if(e.pointerType!=='touch')aiming(-1,-1)}} onWheel={()=>aiming(-1,-1)} aria-label={t('海隅灣三維街區，可拖動旋轉，滾輪縮放','Victoria Reach. Drag to orbit, scroll to zoom.')}/>
    <div className="cityLoading" data-retry={canRetry||undefined}>
      <img width={48} height={48} src="/icon.svg" alt=""/>
      <div role="status">
        {notice==='unavailable'?t('無法啟動三維畫面','3D view unavailable'):
          notice==='loading'?t('正在載入海隅灣…','Loading Victoria Reach…'):t('正在恢復三維畫面…','Restoring the 3D view…')}
        {canRetry&&<p>{notice==='unavailable'?
          t('請在支援 WebGL 2 的瀏覽器開啟硬體加速，然後再試。','Enable hardware acceleration in a WebGL 2 browser and try again.'):
          t('可繼續等候，或重啟畫面。重啟會重設視角，保留目前的設定。','You can wait or restart the view. Restarting resets the camera and keeps your setup.')}</p>}
      </div>
      {canRetry&&<div className="cityChoices">
        <button type="button" data-open-map onClick={openMap}>{t('使用平面圖','Use 2D map')}</button>
        <button type="button" data-retry-city onClick={()=>{notify('loading');restart(n=>n+1)}}>
          <RotateCw size={17} aria-hidden/>{t('重啟三維畫面','Restart 3D')}
        </button>
      </div>}
    </div>
    <DistrictMeters {...{d,t,net}}/>
    <IncidentWindow {...{d,t,net,pinpoint}} frame={()=>control.current?.fitDetail()}/>
    <div ref={pins} className="pins" data-testid="pins" data-inset={d.dispatch?.focus} data-surveying={!!d.district||d.shot==='city'||undefined}
      data-editable={map.draft?'supply':storm&&!storm.analysis&&!storm.surface?'drain':undefined}
      data-many={many||undefined}
      data-overview={storm?.surface&&storm.analysis?.sites&&storm.focus===-1||undefined}
      data-dense={many||(map.draft?.length??0)>=5||storm&&Math.max(cells.length,storm.frame.items.filter((s,i)=>s.spill>.000001||lossAt(storm.event,i)>0).length)>=5?true:undefined}>
      {storm?inlets.map((n,i)=>{
         const active=storm.focus===i,discharge=i===12
         const cell=cells.find(c=>c.site===i)
         const s=storm.frame.items[i],flood=s?.spill>.000001
         const risk=storm.analysis&&!discharge?storm.analysis.risk[i]:0
         const rank=riskClass(risk,storm.analysis?.active===i)
         const blocked=storm.analysis?rank>=2:lossAt(storm.event,i)>0
         const value=discharge?storm.frame.outflow:storm.surface?s.spill:s.flow
         const meaning=storm.surface?t('溢流','Spill'):t('流量','Flow')
         const sites=storm.analysis?.sites
         const reported=sites?.includes(i)
         const tested=storm.analysis?.tested?.includes(i)&&!reported
         const resolved=storm.analysis?.outcome&&!storm.analysis?.forecasting
         const actual=resolved&&storm.analysis?.actual?.includes(i)
         const missed=actual&&(storm.analysis?.before||storm.analysis?.remaining?.includes(i))
         const label=actual?(storm.analysis?.before?t('堵塞','Clog'):missed?t('仍堵塞','Clogged'):t('已疏通','Cleared')):
           resolved&&reported?t('未堵塞','Clear'):reported&&storm.analysis?.located&&!storm.analysis.forecasting?
           (risk>.99995?'>99.99%':fmt(100*risk,1)+'%'):''
         const area=!!(storm.surface&&sites&&storm.focus===-1)
         if(area&&storm.analysis?.outcome&&!storm.analysis.forecasting&&!reported)return null
         const pond=area&&!discharge?streetDepth(storm.analysis?.field,n.x,n.z):0
         if(!active&&storm.surface&&!(area&&!discharge&&(reported||!sites?.length||pond>=.05||flood)))return null
         if(!active&&!cell&&!discharge&&!d.labels&&!flood&&!blocked)return null
         return <div key={'D'+i} data-on-screen={d.dispatch?.focus===i||undefined} data-node={i} data-report={reported||undefined} data-resolved={resolved&&reported||undefined} data-missed={missed||undefined} data-unread={storm.analysis?.wait||undefined} data-measured={tested||undefined} data-pond={area?Math.round(pond*1000):undefined} data-centre={cell?true:undefined} data-cell-rate={cell?.rain} data-rain-selected={cell&&storm.event.centre===i?true:undefined} data-configured={!storm.analysis&&blocked?true:undefined} data-risk={storm.analysis?rank:undefined} data-priority={active?5:reported||flood?4:cell||area||blocked||discharge?3:1} className={'pinSpot drainPin'+(active?' active':'')+(flood?' surge':'')+(discharge?' outfall':'')}>
           <button type="button" className="mapPin" data-manhole={n.code} aria-pressed={!storm.analysis&&!discharge?blocked:undefined} aria-label={n.code+(label?' · '+label:'')+(area?' · '+t('路面積水 ','Surface water ')+fmt(pond*100,1)+' cm · '+t('查看近景','Street view'):'')+' · '+meaning+' '+fmt(value*1000)+' L/s'+(cell?' · '+cell.rain+' mm/h':'')+(!storm.analysis&&blocked?' · '+t('堵塞 ','Clog ')+lossAt(storm.event,i)+'%':'')} title={storm.analysis?.wait?n.code+t(' · 等待首次量測',' · Awaiting readings'):storm.analysis?n.code+(discharge?'':' · '+fmt(100*risk,1)+'%'):blocked?n.code+t(' · 移除堵塞',' · Remove clog'):n.code+t(' · 設置堵塞',' · Add clog')} onClick={()=>map.enabled?map.choose({edge:false,id:i}):go(String(i))}>
             {!storm.analysis&&blocked?<Check size={14}/>:actual?<Waves size={16}/>:cell&&!storm.surface?<CloudRain className="cellIcon" size={14}/>:active?<ScanLine size={16}/>:tested?<Check size={13}/>:null}<b>{n.code}</b>{!storm.surface&&label&&<span className="drainOutcome">{label}</span>}{area&&<span className="localDepth">{fmt(pond*100,1)} cm</span>}{cell&&!storm.surface&&!storm.analysis&&<span className="cellRate">{cell.rain}</span>}{active&&storm.surface&&<span>{meaning} {fmt(value*1000,0)} L/s</span>}{!storm.analysis&&blocked&&<span>{lossAt(storm.event,i)}%</span>}{storm.analysis&&!storm.surface&&!discharge&&!label&&active&&rank!==4&&<span>{risk>.999?'>99.9':fmt(100*risk,1)}%</span>}
           </button><span className="stem"/><span className="targetDot"/>
         </div>
       }):net.nodes.map((n,i)=>{
        const actual=!!canCompare&&d.view==='compare'&&(canCompare.truth.sites??[canCompare.truth.site,canCompare.truth.secondary]).includes(i)
        const residual=actual&&d.repaired&&!!d.state.result?.verification?.remaining.includes(i)
        const score=map.draft?0:d.summary.location[i]||0
        const likely=heat&&score>.12
        const isExtra=i>=net.standard&&i<net.probes.length
        const configured=!!map.draft?.includes(i)
        const active=i===d.selected
        const isSource=i===net.probes.length
        const basic=d.view==='city'
        const fmtScore=score>.99995?'>99.99%':(100*score).toFixed(score>.995?2:1)+'%'
        const special=!map.draft&&isExtra&&d.summary.ambiguous&&!d.reveal
        if(!active&&!actual&&!likely&&!special&&(!d.labels||basic||isSource&&d.view!=='network'))return null
        const seen=d.state.records.slice(0,d.step).some(r=>r.probe===i)
        const grade=configured?map.levels?.[i]:undefined
         const desc=siteName(n,d.cn)+' '+n.code+(grade==null?'':' · '+leakSize(grade,t)+t('漏水 · 點選移除',' leak · Tap to remove'))
        const status=actual?(residual?t('仍漏水','Leaking'):d.repaired?t('已修復','Fixed'):t('漏水','Leak')):heat&&likely?fmtScore:''
        const details=desc+(status?' · '+status:'')
        if(map.draft&&isSource)return null
        if(d.layer==='surface'&&!d.dispatch?.sites.includes(i))return null
        return <div key={n.id} data-missed={residual||actual&&!d.repaired||undefined} data-editing-leak={configured&&map.editingLeak===i||undefined} data-on-screen={d.dispatch?.focus===i||undefined} data-supply-report={d.dispatch?.sites.includes(i)||undefined} data-leak-level={grade} data-configured={configured?true:undefined} data-node={i} data-priority={active?5:actual||configured?4:likely||special?3:seen?2:1} className={'pinSpot'+(active?' active':'')+(seen?' seen':'')+(likely?' likely':'')+(actual?' truth':'')}>
          <button type="button" className="mapPin" aria-pressed={map.draft?configured:undefined} aria-label={details} data-station={n.code} title={details} onClick={()=>map.enabled?map.choose({edge:false,id:i}):isSource?go(String(i)):choose(i)}>
            {(active||actual)&&<span className="pingIcon">{actual?<Waves size={16}/>:<Crosshair size={17}/>}</span>}
            {special&&!active&&!likely&&<Pipette size={11}/>}
            {grade!=null&&<i aria-hidden className="gradeBars"><i/><i/><i/></i>}<b>{n.code}</b>
            {grade!=null&&<span className="gradeName">{leakSize(grade,t)}</span>}
            {active&&(!heat||score<=.01)&&<span>{siteName(n,d.cn)}</span>}
            {actual&&<span>{status}</span>}
            {heat&&!d.repaired&&!actual&&(likely||actual||active&&score>.01)&&<span>{fmtScore}</span>}
          </button>
          <span className="stem"/><span className="targetDot"/>
        </div>
      })}
      {storm&&!storm.analysis&&!storm.surface&&cells.map(cell=>cell.at&&
        <div className="rainSpot" data-node={cell.site} data-priority="0" data-rain-pin={inlets[cell.site].code}
         data-x={cell.at[0]} data-z={cell.at[1]} data-chosen={cell.site===storm.event.centre||undefined} key={'rain'+cell.site}>
         <button aria-label={inlets[cell.site].code+' · '+cell.rain+' mm/h'} onClick={()=>map.focus(cell.site)}><CloudRain size={14}/></button>
        </div>)}
      <Marks actions={map} {...{d,net,t,go}}/>
    </div>
    <div hidden><i ref={north}/></div>
    {d.view==='city'&&angle==='street'&&<div className="walkGuide">
     <span className="glassBacking">{t('WASD 移動 · 拖曳環視','WASD to walk · Drag to look')}</span>
     <div className="walkPad" role="group" aria-label={t('步行方向','Walk')}>
       {['KeyW','KeyA','KeyS','KeyD'].map((key,i)=><button type="button" className="glassBacking" key={key} aria-label={[t('前進','Forward'),t('左移','Step left'),t('後退','Backward'),t('右移','Step right')][i]}
       onPointerDown={e=>{e.currentTarget.setPointerCapture(e.pointerId);control.current?.walk(key,true)}}
       onPointerCancel={()=>control.current?.walk(key,false)} onLostPointerCapture={()=>control.current?.walk(key,false)} onPointerUp={()=>control.current?.walk(key,false)}>
       {[<ArrowUp/>,<ArrowLeft/>,<ArrowDown/>,<ArrowRight/>][i]}</button>)}
     </div>
    </div>}
    {d.view==='city'&&d.immersive&&<div className="tracking">
      <HarbourGlass className="followGroup" label={t('跟隨鏡頭','Follow camera')}>
       {(['ferry','bus','walk'] as const).map((v,i)=><GlassButtonGroupItem key={v} data-camera={v} aria-pressed={angle===v} onClick={()=>go(v)}>
         {[<Ship/>,<BusFront/>,<Footprints/>][i]}{[t('跟船','Ferry'),t('跟車','Bus'),t('行人','Walker')][i]}
       </GlassButtonGroupItem>)}
      </HarbourGlass>
    </div>}
    {d.view==='city'&&d.immersive&&<div className="shotPicker">
      <button type="button" data-angles aria-haspopup="dialog" aria-expanded={anglesOpen} className="glassBacking" onClick={()=>showAngles(true)}>
        <Camera size={17}/>{t('視角','Views')}<ChevronUp size={15}/>
      </button>
      {anglesOpen&&<dialog ref={anglesRef} className="moreMenu angleMenu" aria-label={t('選擇視角','Choose view')}
         onCancel={e=>{e.preventDefault();showAngles(false)}} onClick={e=>{if(e.target===anglesRef.current)showAngles(false)}}>
       <HarbourGlass className="angleFace">
        {(['port','survey','pier','rooftop','street','cruise'] as const).map((v,i)=><button type="button" key={v} data-camera={v} aria-pressed={angle===v} onClick={()=>{go(v);showAngles(false)}}>
         {[t('海港','Harbour'),t('全景','Aerial'),t('碼頭','Pier'),t('天台','Rooftop'),t('街道','Street'),t('巡航','Orbit')][i]}{angle===v&&<Check size={17}/>}
        </button>)}
       </HarbourGlass>
      </dialog>}
    </div>}
    {storm&&drain&&<div className="pipeTrace" data-testid="drain-info" style={{left:hit.x,top:hit.y}}>
      <strong><span>{inlets[drain.a].code}</span> <ArrowRight size={14}/>{inlets[drain.b].code}</strong>
      <div><span>{t('排水流量','Discharge')}</span><b>{fmt(storm.frame.items[drain.a].flow*1000,1)} L/s</b></div>
      <div><span>Ø {fmt(drain.diameter*1000,0)} mm</span><span>{fmt(drain.slope*1000,1)} ‰</span></div>
      <div><span>{storm.analysis?t('堵塞機率 ','Blockage ')+fmt(100*storm.analysis.risk[drain.a],1)+'%':t('點選以標記或檢查','Tap to flag or inspect')}</span><ScanLine size={14}/></div>
    </div>}
    {scan&&probe&&<div className="pipeTrace" data-testid="pipe-info" style={{left:hit.x,top:hit.y}}>
      <strong><span>{net.nodes[q<0?probe.b:probe.a].code}</span> <ArrowRight size={14}/>{net.nodes[q<0?probe.a:probe.b].code}</strong>
      <div><span>{truth?(d.repaired?t('修復後流量','After repair'):t('模擬流量','Simulated flow')):t('估計流量','Estimated flow')}</span><b>{fmt(Math.abs(q),2)} L/s</b></div>
      <div><span>Ø {probe.diameter} mm</span><span>{fmt(probe.length)} m</span></div>
    </div>}
 </>
}
