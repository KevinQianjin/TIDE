import {type ReactNode,useState,useEffect} from 'react'
import {GlassCard} from '@/components/liquid-glass'
import {GlassToaster,toast as upstream} from '@/components/liquid-glass/glass-toast'
import type {Page} from './Tools'

// Use the kit's liquid surfaces on the presentation PC. The optional hybrid
// surface needs a second, expensive D3D11 shader on a cold browser profile.
export const hybrid = new URLSearchParams(location.search).get('glass')==='hybrid'
export const surface = hybrid ? 'hybrid' : 'liquid'
const notice = (message:string)=>window.dispatchEvent(new CustomEvent('bbx-notice',{detail:message}))
export const toast = hybrid?upstream:{warning:notice, error:notice, info:notice}
export function Notifications(){
 const [message,set]=useState('')
 useEffect(()=>{
   if(hybrid)return
   let timer=0
   function notify(e:Event){
     set((e as CustomEvent<string>).detail)
     window.clearTimeout(timer)
     timer=window.setTimeout(()=>set(''),3600)
   }
   window.addEventListener('bbx-notice',notify)
   return()=>{window.removeEventListener('bbx-notice',notify);window.clearTimeout(timer)}
 },[])
 if(hybrid)return <GlassToaster gather={false} side="top" align="center" offset={82}/>
 return <div aria-live="polite" role="status" className="notices">{message&&<GlassCard tint={.91} blur={12} className="notice">{message}</GlassCard>}</div>
}
type WorkspaceProps={page:Page;survey:ReactNode;drawer:(p:Exclude<Page,'survey'>)=>ReactNode}
export function Workspace({page,survey,drawer}:WorkspaceProps){
 return page==='survey'?<div className="surveyPane">{survey}</div>:<div className="drawerPane" key={page}>{drawer(page)}</div>
}
