import {useEffect,type PointerEvent,type ReactNode} from 'react'
import {GlassCard} from '@/components/liquid-glass'

// The same optics, text colour and highlights in every scene, including
// the kit's dark-mode path. Only the geometry of a face changes.
const optics={
 bendMode:'bezel' as const,bendDepth:.48,refraction:1.75,zoom:1.032,dispersion:.16,
 frostMix:.72,frostEdge:.28,saturation:1.32,light:.75,rimShine:.78,
 fresnel:.73,reflection:.72,rim:.91,bevel:1.08,mirror:.73,
 borderColor:'#f2fcff',borderAlpha:.32,borderWidth:.88,outlineColor:'#062948',
 outlineAlpha:.18,cursorLight:true,pointerLight:true,tintColor:'#06233d',
 dark:{tintColor:'#06233d'}
}
function glint(e:PointerEvent<HTMLElement>){
 if(e.pointerType==='touch')return
 const b=e.currentTarget.getBoundingClientRect()
 e.currentTarget.style.setProperty('--gx',e.clientX-b.x+'px')
 e.currentTarget.style.setProperty('--gy',e.clientY-b.y+'px')
}
type Face={className:string;children:ReactNode;label?:string}
export function HarbourGlass({className,children,label}:Face){
 return <GlassCard className={'harbourGlass '+className} surface="liquid" tint={.24} blur={6.5} optics={optics}
   onPointerMove={glint} onPointerLeave={e=>{e.currentTarget.style.removeProperty('--gx');e.currentTarget.style.removeProperty('--gy')}}
   role={label?'group':undefined} aria-label={label}>
   {children}
 </GlassCard>
}

// One refresh clock for the whole console. Re-sample the moving WebGL
// canvas at 4 Hz while allowing glints and the scene itself to run freely.
export function useHarbourGlass(motion:boolean){
 useEffect(()=>{
   const update=()=>{
     if(document.hidden)return
     const modal=document.querySelector('dialog[open]')
     ;(modal??document).querySelectorAll('.harbourGlass').forEach(el=>el.dispatchEvent(new Event('glass-measure')))
   }
   const id=window.setInterval(update,motion?250:680)
   return()=>window.clearInterval(id)
 },[motion])
}
