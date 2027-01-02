import {HomeDock,MoreMenu,type Route} from './MoreMenu'
import {useInspection,type Progress} from './useInspection'
import {useMarkers,type MapControl} from './MapActions'
import {lossAt,placeRain,dropRain} from './storm'
import {QuickSurvey,Sheet,SupplyReadings,toggleLeak,type InitialSupply} from './QuickSurvey'
import {useCityClock,ClockButton,ClockControls} from './Clock'
import {explain,useLocale} from './Locale'
import {useRef,useState,useEffect,useMemo} from 'react'
import {Minimize2,Ellipsis,X} from 'lucide-react'
import {HarbourGlass,useHarbourGlass} from './HarbourGlass'
import {GlassButtonGroupItem,GlassButtonGroupSeparator} from '@/components/liquid-glass'
import {toast} from './Materials'
import type {Network,State,View,Command,Display,ScanLayer,Txt} from './model'
import type {HarbourView} from './scene/HarbourView'
import {Stage} from './Stage'
import {NetworkMap} from './NetworkMap'
import {makeDispatch,readDistrict} from './SurveyScene'
import {SectionLab} from './SectionLab'
import {useStorm} from './DrainPanel'
import {useFlood,emptyDrain} from './flood'
import {FloodPanel,FloodReadings} from './FloodPanel'
import {DrainStrategies} from './DrainStrategies'

export type Room={net:Network;state:State;error:string;busy:boolean;live:boolean;send:(cmd:Command)=>Promise<State>;clear:()=>void}
const supplyProgress=(s:State):Progress=>({
 episode:s.episode,revision:s.revision,count:s.records.length,
 phase:s.phase??(s.result?'verified':s.recommended?'checking':'located')
})
const emptySupply:InitialSupply={sites:[],severity:1,load:1,levels:{},editing:null}
type Panel='more'|'time'|'details'|'help'|'inside'|'strategies'|'repairs'|'storms'|'delay'|'spill'|'crews'|'layouts'|'verifiedStrategies'|null

export function Console({net,state:s,send,busy,error,clear}:Room){
 const {cn,language,t}=useLocale()
 const clock=useCityClock()
 const [route,routeTo]=useState<Route>('city')
 const [flat,setFlat]=useState(()=>new URLSearchParams(location.search).get('view')==='map')
 const [panel,popup]=useState<Panel>(()=>{
   const study=new URLSearchParams(location.search).get('study')
   return study==='storms'||study==='repairs'||study==='delay'||study==='spill'||study==='crews'||study==='layouts'?study:study==='drains'?'strategies':null
 })
 const [motion,play]=useState(!matchMedia('(prefers-reduced-motion: reduce)').matches)
 const [flow,animate]=useState(true)
 const [full,screen]=useState(!!document.fullscreenElement)
 const [immersive,cinema]=useState(false)
 const [hidden,hideUI]=useState(false)
 const [lens,useLens]=useState(false)
 const [pin,pinpoint]=useState(-1)
 const [draft,setDraft]=useState<InitialSupply|null>(s.service?null:emptySupply)
 const [submitting,submit]=useState(false)
 const [before,compare]=useState(false)
 const display=useRef<HarbourView|null>(null)
 const [,fps]=useState(0)
 const city=route==='city',supply=route==='supply',drain=route==='drains'
 const markers=useMarkers(route)
 const f=useFlood(drain,!panel,motion,markers.close)
 const storm=useStorm(drain&&!f.state)
 const task=s.service&&!draft
 const revealed=!!(task&&s.result)
 const selected=supply&&task&&!revealed?s.recommended?.probe??null:null
 const check=useInspection({motion,enabled:supply&&!panel,busy:busy||submitting,current:task?supplyProgress(s):null,
    read:async()=>supplyProgress(await send({op:'inspect',forRevision:s.revision})),
    onResume:()=>{markers.close();useLens(false)}})
 const following=check.auto||f.auto
 const editing=drain?!f.state:!!draft
 const flooding:Display["storm"]=drain?(f.state?f.layer:storm.layer)??emptyDrain:undefined
 const view:View=city?'city':drain||draft||!s.records.length?'network':revealed?'compare':'inference'
 const shot=drain?f.check.shot:check.shot
 const sweeping=shot==='sweep'||shot==='readings'||shot==='expand'
 const ready=supply&&task&&!s.recommended
 const surface=shot==='city'||!sweeping&&(drain?!!flooding?.surface:!!ready&&!lens)
 const layer:ScanLayer=surface?'surface':sweeping?'lens':drain?'drain':supply&&!ready&&lens?'lens':'scan'
 const district=useMemo(()=>sweeping?readDistrict(s,drain?f.state:null,shot):undefined,[s,drain,f.state,sweeping,shot])
 const dispatch=useMemo(()=>!editing&&surface&&shot!=='city'?makeDispatch(s,net,drain?flooding:undefined,
   drain?f.state?.agent.losses:undefined,before,pin):undefined,
   [s,net,flooding,editing,surface,drain,f.state,before,pin,shot])
 const minutes=flooding?.analysis&&f.state?.forecast?(clock.minutes+Math.floor(f.second/60))%1440:clock.minutes
 const d:Display=useMemo(()=>({
   compact:true,immersive,state:s,view,layer,storm:flooding,following,shot,district,dispatch,showers:clock.showers,flow,labels:true,
   selected:check.auto&&shot==='network'?selected:null,cn,motion,minutes,valve:false,
   summary:revealed&&s.result?{...s.summary,location:s.summary.location.map((_,i)=>
     ((before?s.result?.truth.sites:s.result?.verification?.remaining)??[]).includes(i)?1:0)}:s.summary,
   repaired:revealed&&!before,reveal:revealed,step:editing?0:s.records.length
 }),[s,view,layer,flooding,following,shot,district,dispatch,clock.showers,flow,check.auto,selected,cn,motion,minutes,revealed,before,editing,immersive])

 function stop(){check.stop();f.stop()}
 function close(){popup(null)}
 function show(p:Panel){stop();markers.close();popup(p)}
 function go(name:Route){
   stop();markers.close();close();useLens(false);pinpoint(-1);cinema(false);hideUI(false)
   if(name!==route)routeTo(name)
   else display.current?.go('home')
 }
 function toggleLens(){stop();markers.close();useLens(!lens)}
 const home=()=>go('city')
 function leave(){cinema(false);hideUI(false);display.current?.go('home')}
 function switchView(){
   markers.close();useLens(false);cinema(false);hideUI(false)
   setFlat(v=>!v)
 }
 function fullScreen(){
   const p=document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen()
   p.catch(()=>toast.info(t('請按 F11 切換全螢幕','Use F11 for full screen')))
 }
 useEffect(()=>{
   const sync=()=>screen(!!document.fullscreenElement)
   document.addEventListener('fullscreenchange',sync)
   return()=>document.removeEventListener('fullscreenchange',sync)
 },[])
 useEffect(()=>{
   if(!s.service&&!draft)setDraft(emptySupply)
   if(s.service&&supply&&s.result)compare(false)
 },[s.episode])
 function leak(i:number){
   if(!draft||i<0||i>=net.probes.length||busy||submitting)return
   markers.close()
   setDraft(toggleLeak(draft,i))
 }
 async function startSupply(){
   if(!draft?.sites.length||submitting||busy||document.hidden)return
   const setup=draft
   markers.clearMarks();useLens(false);pinpoint(-1);display.current?.go('home')
   await check.launch(async()=>{
     submit(true)
     try{
       const next=await send({op:'supply',forRevision:s.revision,settings:{mode:'map',
         site:setup.sites.map(i=>net.nodes[i].code).join('+'),load:setup.load,
         levels:Object.fromEntries(setup.sites.map(i=>[net.nodes[i].code,setup.levels[i]]))}})
       setDraft(null);compare(false)
       return supplyProgress(next)
     }finally{submit(false)}
   })
 }
 function repair(){
   if(!task||s.recommended||s.result||busy||check.locked||document.hidden)return
   markers.close();useLens(false);compare(false)
   void send({op:'repair',forRevision:s.revision}).then(()=>display.current?.go('home')).catch(()=>{})
 }
 function resetSupply(){
   markers.clearMarks();useLens(false);compare(false);setDraft(emptySupply)
   display.current?.go('home')
 }
 function resetDrains(){
   f.reset();pinpoint(-1);markers.clearMarks()
   storm.reset()
   display.current?.go('home')
 }
 async function startDrains(){
   if(f.state||f.busy||!storm.event.points?.length||document.hidden)return
   markers.clearMarks();pinpoint(-1)
   display.current?.go('home')
   const e=storm.event
   if(await f.start(e))storm.reset()
 }

 function focusInlet(i:number){
   if(i<0||i>=12)return
   markers.close()
   if(f.state)f.select(i)
   else storm.select(i)
 }
 function toggleClog(i:number){
   if(f.state||f.busy||i<0||i>=12)return
   markers.close();storm.toggleSite(i)
 }
 function openScanner(i=storm.focus){
   if(!drain||f.state||f.busy||i<0||i>=12)return
   focusInlet(i);show('inside')
 }
 function overview(){
   markers.close()
   if(drain&&f.state?.forecast&&f.focus!==-1)f.select(-1)
   else display.current?.go('home')
 }
 function ground(){
   markers.close()
   if(f.state)f.ground()
   else storm.above(!storm.surface)
 }
 const map:MapControl={
   ...markers,editing,enabled:!city&&!panel&&!submitting&&!busy&&!f.busy,draft:supply?draft?.sites??null:null,
   levels:supply?draft?.levels:undefined,editingLeak:supply?draft?.editing:undefined,
   leak,focus:focusInlet,blocked:i=>lossAt(storm.event,i)>0,clog:toggleClog,scan:openScanner,
   rainfall:i=>{
     if(f.state||f.busy)return
     storm.configure(placeRain(storm.event,i,'toggle'))
     focusInlet(i)
   },
   rainAt:(x,z)=>{
     if(!drain||f.state||f.busy)return
     const next=dropRain(storm.event,x,z)
     storm.configure(next);focusInlet(next.centre!)
   },
   choose:p=>{
     if(!p.edge&&supply&&dispatch?.sites.includes(p.id)){markers.close();pinpoint(p.id);return}
     if(!p.edge&&drain&&f.state?.forecast&&p.id<12&&(flat||!f.surface||f.focus!==p.id)){
       if(flat&&f.focus===p.id)f.select(-1)
       else f.street(p.id)
       return
     }
     if(!p.edge&&supply&&draft){leak(p.id);return}
     if(!p.edge&&drain&&p.id<12&&!f.state){
       toggleClog(p.id)
       return
     }
     if(markers.target?.id===p.id&&markers.target.edge===p.edge){markers.close();return}
     stop()
     if(drain&&p.id<12)focusInlet(p.id)
     markers.show(p)
   }
 }
 // A shared cut list drives both instruments. No scene transition can
  // submit a reading, dispatch a repair, or move the forecast clock.
  const aim=following&&shot==='network'?(check.auto?selected:f.inspecting):null
  const tracking=useRef(false)
  useEffect(()=>{
    if(city){tracking.current=false;return}
    if(!motion)return
    if(aim!=null&&aim>=0){
      tracking.current=true
      display.current?.go(String(aim))
    }else if(tracking.current&&!markers.target&&!surface){
      display.current?.go('home')
      tracking.current=false
    }else tracking.current=false
  },[aim,shot,following,s.records.length,f.state?.agent.count,city,motion,surface])
 useEffect(()=>{
   const keys=(e:KeyboardEvent)=>{
     if(e.defaultPrevented||e.metaKey||e.altKey||e.ctrlKey||e.repeat||document.querySelector('dialog[open]'))return
     const key=e.key.toLowerCase(),active=e.target as HTMLElement
     if(key==='escape'){
       if(markers.target)markers.close()
       else if(immersive)leave()
       else if(following||f.playing)stop()
       else if(lens)useLens(false)
       else overview()
       return
     }
     if(active.closest('input,select,textarea,[contenteditable]'))return
     if(key==='1')home()
     if(key==='2')go('supply')
     if(key==='3')go('drains')
     if(key==='0')overview()
     if(!flat&&key==='l'&&supply&&shot==='network')toggleLens()
     if(!flat&&key==='r'&&drain&&shot==='network')ground()
     if(!flat&&key==='r'&&ready)toggleLens()
     if(!flat&&key==='c'&&drain)openScanner()
     if(!flat&&key==='p'&&city)immersive?leave():cinema(true)
     if(key==='h'&&immersive)hideUI(!hidden)
     if(key===' '&&!active.closest('button')){
       e.preventDefault()
       if(supply){
         if(draft)void startSupply()
         else if(s.recommended)check.toggle()
       }
       if(drain){
         if(!f.state)void startDrains()
         else if(!f.state.forecast)f.check.toggle()
       }
     }
   }
   window.addEventListener('keydown',keys)
   return()=>window.removeEventListener('keydown',keys)
 })
 useHarbourGlass(motion)
 const lit=city||layer==='lens'||surface
 return <main className={'app serviceUI page-survey '+(cn?'cn':'en')+(immersive?' photoMode':'')+(hidden?' photoHidden':'')+
     (lit&&(minutes<375||minutes>=1110||drain&&surface)?' twilight':'')}
   data-map-only={flat||undefined} data-view={view} data-route={route} data-compact="on" data-design={supply&&draft?'on':'off'} data-quick={supply?'on':'off'}
   data-guided={following?'on':'off'} data-auto={following?'on':'off'} data-section={panel==='inside'?'on':'off'}
   data-drain={drain?'on':'off'} data-flood={drain&&f.state?'on':'off'} data-surface-active={surface?'on':'off'} data-shot={following||shot!=='network'?shot:surface?'result':city?'home':'network'} data-detail-site={dispatch?.focus}
   data-scan={city||surface?'off':'on'} data-lens={layer==='lens'?'on':'off'}>
   {flat?<NetworkMap {...{net,d,t,map}}/>:
    <Stage {...{net,d,t,map,pinpoint}} control={display} frame={fps} choose={()=>{}} openMap={switchView}/>}
   {city&&!immersive&&<HomeDock t={t} route={go} explore={flat?undefined:()=>cinema(true)}/>}
   {immersive&&<div className="photoTools">
     <button className="glassBacking exploreReturn" aria-label={t('退出漫遊','Leave explore mode')} title="Esc" onClick={leave}><Minimize2/>{t('返回','Back')}</button>
     <button className="subBtn glassBacking" onClick={e=>{e.currentTarget.blur();hideUI(!hidden)}}>{hidden?t('顯示','Show'):t('隱藏','Hide')}</button>
   </div>}
   <div className="brand" aria-label={t('Black Box 海隅灣','Black Box Victoria Reach')}>
    <img src="/icon.svg" alt="" width="38"/><div><strong>BLACK BOX</strong></div>
   </div>
   <div className="topActions">
    <HarbourGlass className="utilityGroup" label={t('工具','Utilities')}>
     {flat?<><GlassButtonGroupItem data-try-city aria-label={t('試用三維畫面','Try 3D view')} onClick={switchView}>3D</GlassButtonGroupItem><GlassButtonGroupSeparator/></>:
       lit&&<><ClockButton t={t} clock={clock} projected={drain&&f.state?.forecast?minutes:undefined} open={()=>show('time')}/><GlassButtonGroupSeparator/></>}
     <GlassButtonGroupItem title={t('English','繁體中文')} aria-label={t('English','繁體中文')} onClick={()=>language(!cn)}><span className="language">{t('EN','繁')}</span></GlassButtonGroupItem>
     {!immersive&&<>
       <GlassButtonGroupSeparator/>
       <GlassButtonGroupItem data-menu aria-haspopup="dialog" aria-expanded={panel==='more'} title={t('檢視選項','View options')} aria-label={t('檢視選項','View options')} onClick={()=>show('more')}><Ellipsis/></GlassButtonGroupItem>
     </>}
    </HarbourGlass>
   </div>

   {!city&&<div className="surveyPane">
     {drain?<FloodPanel {...{t,f,home,motion,flat}} sim={storm} start={startDrains} reset={resetDrains} closeNote={markers.close} scan={()=>openScanner()} details={()=>show('details')}/>:
       <QuickSurvey {...{d,net,t,check,draft,home,repair,flat}} pending={submitting||busy} customize={v=>{markers.close();setDraft(v)}}
         start={startSupply} lens={toggleLens} details={()=>show('details')} restart={resetSupply} before={()=>compare(!before)}/>}
   </div>}
   {panel==='more'&&<MoreMenu {...{t,close,motion,flow,full}} network={!city} play={()=>play(!motion)} animate={()=>animate(!flow)}
      openMap={flat?undefined:switchView} reset={flat?undefined:overview} fullscreen={fullScreen} help={()=>popup('help')} strategies={()=>popup('strategies')}/>}
    {(panel==='strategies'||panel==='repairs'||panel==='storms'||panel==='delay'||panel==='spill'||panel==='crews'||panel==='layouts'||panel==='verifiedStrategies')&&<Sheet t={t} title={t('雨水渠檢查策略','Drain strategies')} close={close}>
      <DrainStrategies t={t} start={panel==='verifiedStrategies'||panel==='strategies'?'locations':panel} verifiedCount={panel==='verifiedStrategies'?f.state?.validation?.points?.length:undefined}
        back={panel==='verifiedStrategies'?()=>popup('details'):undefined}/>
    </Sheet>}
   {panel==='time'&&<Sheet t={t} small title={t('城市時間','City time')} close={close}><ClockControls t={t} clock={clock} weather={city||supply}/></Sheet>}
   {panel==='details'&&<Sheet t={t} title={drain&&f.state?.forecast?t('排水方案與複查','Drainage options and checks'):t('檢查詳情','Inspection details')} close={close}>
      {drain&&f.state?<FloodReadings {...{t,f,close}} strategies={()=>popup('verifiedStrategies')}/>:<SupplyReadings {...{d,t,net}}/>}
    </Sheet>}
   {panel==='inside'&&drain&&!f.state&&<SectionLab t={t} sim={storm} motion={motion} language={()=>language(!cn)} close={()=>{storm.seek(180);close()}}/>}
   {panel==='help'&&<Help {...{t,close,flat}}/>}
   {error&&<div className="err" role="alert">{explain(error,cn)}<button aria-label={t('關閉','Close')} onClick={clear}><X/></button></div>}
 </main>
}
function Help({t,close,flat}:{t:Txt;close:()=>void;flat:boolean}){
 if(flat)return <Sheet {...{t,close}} title={t('平面圖操作','2D map controls')}>
  <div className="jobDetails">
   <h3>{t('供水與雨水渠','Supply and drains')}</h3>
   <p>{t('按 1 返回首頁，2 選供水，3 選雨水渠。點測點加入或移除漏水或堵塞，並在下方調整程度。','Press 1 for home, 2 for Supply or 3 for Drains. Tap a site to add or remove a fault. Adjust its size below.')}</p>
   <p>{t('在雨水渠平面圖點空地可加入雨心，亦可在降雨選單選擇位置。','In Drains, tap open ground to place a rain centre or choose a location in the rain menu.')}</p>
   <h3>{t('檢查與複查','Inspection and verification')}</h3>
   <p>{t('按空白鍵開始、暫停或繼續。點摘要查看讀數，拖動時間軸比較積水。確認方案後才進行修復及複查。','Space starts, pauses or resumes an inspection. Select the summary for readings. Scrub the timeline to compare flooding. Work and verification require confirmation.')}</p>
   <p>{t('這是虛構街區示意圖，僅供模擬。按 3D 可嘗試切換到三維畫面。','This schematic shows a fictional district. Select 3D to try the city view.')}</p>
  </div>
 </Sheet>
 return <Sheet {...{t,close}} title={t('操作提示','Controls')}>
  <div className="jobDetails">
   <h3>{t('1　城市','1　City')}</h3>
   <p>{t('點時鐘改時間。拖曳旋轉，雙指或滾輪縮放。P 漫遊，H 收起介面，0 回到全景。','Tap the clock to set the time. Drag to orbit, pinch or scroll to zoom. P explores, H hides controls, 0 resets the view.')}</p>
   <h3>{t('2　供水','2　Supply')}</h3>
   <p>{t('點測點選擇漏水位置，再點移除。點管段可選端點或標記。左邊選單切換漏點，分別設定輕微、中等或嚴重。選「全部」可一併調整。右邊設定全區用水量。L 切換透視。','Tap leak sites to toggle them. Tap a pipe to pick one end or flag it. Choose a leak on the left to set its size, or select All to change them together. Demand applies to the whole network. L switches the X-ray lens.')}</p>
   <h3>{t('3　雨水渠','3　Drains')}</h3>
   <p>{t('點井口設堵，再點取消。左邊調整堵塞率，用選單切換單井或全部。點地圖空地放雨心，右邊調雨勢。同一區重點可移動雨心。R 切換地面，C 查看管內。','Tap a well to toggle a clog. On the left, set the level for one well or all. Tap open ground to place rain and adjust the right slider. Tap within the same area to move its centre. R switches layers, C looks inside.')}</p>
   <h3>{t('開始 AI 檢查','Start AI check')}</h3>
   <p>{t('AI 看不到設定、標記或答案，只能根據帶誤差的讀數推斷。空白鍵可開始、暫停或繼續。先在城市中用透鏡讀取分區儀表，再透視逐點量測。完成後點紅色標記看放大框，箭頭可切換位置。查看排隊車輛和煞車燈，判斷路口擁堵。雨水渠可拖動時間軸，點水深進入街景。點摘要查看讀數或選疏通方式。執行後自動複查。','The AI sees noisy readings only. Setup, flags and answers stay hidden from it. Space starts, pauses or resumes. A city lens shows paired meters before local X-ray visits. Tap a red pin for a close-up. Use the arrows to switch sites. Look for queues and brake lights at blocked junctions. Scrub to preview flooding or tap a depth for street view. Tap the summary for readings or methods. Confirm the work to run the follow-up check.')}</p>
   <p className="muted">{t('虛構街區，僅供模擬。輕微堵塞可能漏判。','Fictional district. Simulation only. Mild blockages may be missed.')}</p>
  </div>
 </Sheet>
}
