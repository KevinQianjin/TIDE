import {useEffect,useState} from 'react'
import {Clock3,Sun,Sunrise,Sunset,Moon,RotateCcw,CloudRain} from 'lucide-react'
import {GlassButtonGroupItem} from '@/components/liquid-glass'
import {RangeSlider} from '@/components/liquid-glass/controls/RangeSlider'
import type {Txt} from './model'

const nowMinutes=()=>{const d=new Date();return d.getHours()*60+d.getMinutes()}
export const at=(minute:number)=>String(Math.floor(minute/60)).padStart(2,'0')+':'+String(minute%60).padStart(2,'0')
export function useCityClock(){
 const [manual,setManual]=useState<number|null>(null)
 const [clock,setClock]=useState(nowMinutes)
 const [showers,rain]=useState(false)
 useEffect(()=>{
   const sync=()=>setClock(nowMinutes())
   const timer=window.setInterval(sync,1000)
   document.addEventListener('visibilitychange',sync)
   return()=>{window.clearInterval(timer);document.removeEventListener('visibilitychange',sync)}
 },[])
 return {manual,setManual,minutes:manual??clock,showers,rain}
}
export type CityClock=ReturnType<typeof useCityClock>
export function ClockButton({t,clock,open,projected}:{t:Txt;clock:CityClock;open:()=>void;projected?:number}){
 const live=clock.manual===null
 return <GlassButtonGroupItem aria-label={t('城市時間','City time')} title={projected!==undefined?t('預測時刻 · 修改起始時間','Forecast time · edit start time'):live?t('跟隨本機時間','Device time'):t('手動指定時間','Manual time')}
    className="cityClock" onClick={open}>
   {live?<Clock3/>:clock.minutes<360||clock.minutes>1100?<Moon/>:<Sun/>}
   <span>{at(projected??clock.minutes)}</span>
 </GlassButtonGroupItem>
}
export function ClockControls({t,clock,weather}:{t:Txt;clock:CityClock;weather:boolean}){
 const {manual,setManual,minutes}=clock
 const live=manual===null
 const choices=[{minute:388,icon:<Sunrise/>,name:t('日出','Dawn')},{minute:716,icon:<Sun/>,name:t('日間','Day')},
    {minute:1075,icon:<Sunset/>,name:t('黃昏','Dusk')},{minute:1235,icon:<Moon/>,name:t('夜景','Night')}]
 return <div className="timeControl">
   <label className="clockRead"><input aria-label={t('指定時間','Set a time')} type="time" step="60" value={at(minutes)} onChange={e=>{const [h,m]=e.target.value.split(':').map(Number);if(Number.isFinite(h+m))setManual(h*60+m)}}/>
    <span className={live?'good':''}>{live?t('本機即時','Device time'):t('手動','Manual')}</span></label>
   <div className="dayChoices">{choices.map(({minute,icon,name})=><button key={minute} aria-pressed={manual===minute} onClick={()=>setManual(minute)}>{icon}<b>{name}</b><small>{at(minute)}</small></button>)}</div>
   <RangeSlider label={t('一天中的時間','Time of day')} value={minutes} onChange={v=>setManual(Math.round(v))} min={0} max={1439} step={1} startIcon="none" endIcon="none" theme="dark" showValue={false}/>
   {!live&&<button className="uiBtn" onClick={()=>setManual(null)}><RotateCcw size={16}/>{t('跟隨本機時間','Use device time')}</button>}
   {weather&&<button className="rainToggle" type="button" role="switch" aria-checked={clock.showers} data-showers onClick={()=>clock.rain(!clock.showers)}><CloudRain size={17}/>{t('城市陣雨','City showers')}<span/></button>}
   <p className="hint">{weather?t('手動時間會固定光照。城市陣雨與排水設定互相獨立。','City showers and drainage rainfall are independent.'):t('光照跟隨城市時間，降雨由排水模型控制。','Lighting follows the city clock. The drainage model sets the rain.')}</p>
 </div>
}