import type {Txt} from './model'

declare const __DRAIN_REPAIRS__:ReturnType<typeof import('../repairStudy').repairStudy>
export const service=__DRAIN_REPAIRS__
const waits=service.storms.filter(r=>r.limited.option==='wait')
const counts=[...new Set(waits.map(r=>r.clogs))].sort((a,b)=>a-b)

export function StormSample({t}:{t:Txt}){
 const groups=counts.map(n=>{
   const total=waits.filter(r=>r.clogs===n).length
   return t(total+' 場有 '+n+' 處',total+' with '+n)
 })
 return <p className="stormSample" data-storm-sample>
   <b>{t('固定樣本 · '+service.storms.length+' 場輕微堵塞模擬中，限額策略選擇等候的 '+waits.length+' 場。',
     'Fixed sample · '+waits.length+' limited-policy waits among '+service.storms.length+' simulated mild-clog cases.')}</b>{' '}
   {t(groups.join('、')+'堵塞。篩選和即時檢查不會改變樣本。',
     groups.join(', ')+' clogged inlets. Filters and the live inspection leave this sample unchanged.')}
 </p>
}
