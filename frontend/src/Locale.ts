import {useCallback,useLayoutEffect,useState} from 'react'
import type {Txt} from './model'

export const initialChinese=()=>new URLSearchParams(location.search).get('lang')!=='en'
const message:Record<string,string>={
 'Inconsistent phone observations':'這組讀數與先前的評審測量不一致。',
 'The reveal conflicts with the observations':'選擇的真值與測量不符，請確認評審端的情境。',
 'Unknown hidden scenario':'找不到這個情境，請重新選擇。',
 'Forecast already committed, station unavailable or run closed':'預測已鎖定、測點不可用或檢查已結束。',
 'Commit a forecast first':'請先鎖定預測。',
 'No phone observation requested':'主畫面尚未請求測量。',
 'Unsupported sensor reading':'讀數與這個測點的模型不符。',
 'Change is allowed only between local observations':'請在兩次本機測量之間變更故障。',
 'Measure before another change':'請先完成下一次測量。',
 'Choose a different state':'請改選另一個故障或負載。',
 'Finish a measurement before revealing':'請先完成測量再揭曉。',
 'Reveal on the paired phone':'請在已配對的評審裝置上揭曉。',
 'Local judge already selected':'已指定本機情境。',
 'Operate from the local screen':'請在主畫面上操作。',
 'Pair first':'請先配對。',
 'Invalid pairing code':'配對碼失效，請在主畫面的設定中重新取得。',
 'Pair this device first':'請先將這個裝置配對。',
 'The session has moved on':'檢查狀態已更新，請確認最新畫面。',
 'Choose a local case':'請選擇本機情境。',
 'Unsupported action in this mode':'此模式不支援這個操作。',
 'Use this server\'s own address':'請使用本機服務顯示的網址。',
 'A request is in progress':'請等待上一項操作完成。',
 'The observer chooses each visit':'請讓 AI 選擇測點。',
 'Finish the inspection before checking the repair':'請先完成檢查。',
 'Choose leak locations and demand':'請選擇漏水位置和用水量。',
 'Check your settings and try again':'請檢查參數後重試。',
 'Failed to fetch':'本機連線中斷，請確認伺服器仍在運行。',
 'This request timed out':'請求逾時，請確認本機服務狀態。'
}
export const explain=(reason:string,cn:boolean)=>!cn?reason:message[reason]||'操作未完成，請檢查連線或重新整理。'
export const linkLanguage=(url:string,cn:boolean)=>{
 const next=new URL(url,location.href)
 next.searchParams.set('lang',cn?'zh-Hant':'en')
 return next.href
}
export function useLocale(){
 const [cn,language]=useState(initialChinese)
 const t:Txt=useCallback((z,e)=>cn?z:e,[cn])
 useLayoutEffect(()=>{
   document.documentElement.lang=cn?'zh-Hant':'en'
   document.title='BLACK BOX · '+(location.pathname==='/field'?t('評審控制台','Judge device'):t('海隅灣','Victoria Reach'))
   const url=linkLanguage(location.href,cn)
   if(location.href!==url)history.replaceState(history.state,'',url)
 },[cn,t])
 return {cn,language,t}
}