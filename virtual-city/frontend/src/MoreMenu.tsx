import type {Txt} from './model'
import {useRef,useEffect} from 'react'
import {Droplets,CloudRain,Camera,Maximize2,Minimize2,Scan,MoveRight,Clapperboard,Check,HelpCircle,Map,ChartColumn} from 'lucide-react'
import {HarbourGlass} from './HarbourGlass'

export type Route='city'|'supply'|'drains'
type Launch={t:Txt;route:(name:Route)=>void;explore?:()=>void}
export function HomeDock({t,route,explore}:Launch){
 return <nav className="launchStrip harbourDock" aria-label={t('選擇場景','Choose a scene')}>
   <div className="launchItems">
   {(['supply','drains','city'] as const).map((name,i)=>{
     if(name==='city'&&!explore)return null
     const Icon=[Droplets,CloudRain,Camera][i]
     const label=[t('供水','Supply'),t('雨水渠','Drains'),t('漫遊','Explore')][i]
     return <button className={i===0?'cityStart':undefined} key={name} data-dock={name}
       data-drains-start={i===1||undefined} data-explore={i===2||undefined}
       onClick={()=>i===2?explore?.():route(name)}>
       <HarbourGlass className="launchGlass">
         <span className="dockTitle"><Icon aria-hidden="true"/>{label}</span>
       </HarbourGlass>
     </button>
   })}
   </div>
 </nav>
}

type Props={t:Txt;close:()=>void;network:boolean;motion:boolean;flow:boolean;reset?:()=>void;openMap?:()=>void;
 play:()=>void;animate:()=>void;full:boolean;fullscreen:()=>void;help:()=>void;strategies:()=>void}
export function MoreMenu({t,close,network,motion,flow,reset,openMap,play,animate,full,fullscreen,help,strategies}:Props){
 const ref=useRef<HTMLDialogElement>(null)
 useEffect(()=>{
   const dialog=ref.current!
   dialog.showModal()
   return ()=>dialog.close()
 },[])
 const pick=(fn:()=>void)=>()=>{close();fn()}
 return <dialog id="moreMenu" aria-label={t('檢視選項','View options')} className="moreMenu sceneMenu" ref={ref}
   onClick={e=>{if(e.target===ref.current)close()}} onCancel={e=>{e.preventDefault();close()}}>
  <HarbourGlass className="menuFace">
    <div className="sceneRows">
     {reset&&<button data-reset-view onClick={pick(reset)}><Scan/>{t('回到全景','Reset view')}</button>}
     {openMap&&<button data-switch-map onClick={pick(openMap)}><Map/>{t('使用平面圖','Use 2D map')}</button>}
     {document.fullscreenEnabled&&<button data-full onClick={pick(fullscreen)}>{full?<Minimize2/>:<Maximize2/>}{full?t('退出全螢幕','Exit full screen'):t('全螢幕','Full screen')}</button>}
     <hr/>
     <button data-motion role="switch" aria-checked={motion} onClick={play}><Clapperboard/>{t('動態效果','Motion')}{motion&&<Check/>}</button>
     {network&&<button data-flow role="switch" aria-checked={flow} onClick={animate}><MoveRight/>{t('顯示流向','Flow arrows')}{flow&&<Check/>}</button>}
     <button data-strategies aria-haspopup="dialog" onClick={pick(strategies)}><ChartColumn/>{t('雨水渠檢查策略','Drain strategies')}</button>
     <button data-help onClick={pick(help)}><HelpCircle/>{t('操作提示','Controls')}</button>
    </div>
  </HarbourGlass>
 </dialog>
}
