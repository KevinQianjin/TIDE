import type {State,Command,Network} from './model'
import {useState,useEffect,useRef,useCallback} from 'react'
export const field=location.pathname==='/field'
const key=field?location.hash.slice(1):''
export async function get<T>(endpoint:string,body?:unknown):Promise<T>{
  const resp=await fetch('/api/'+endpoint,{cache:'no-store',headers:{...(key?{'X-Field-Key':key}:{}),...(body?{'Content-Type':'application/json'}:{})},...(body?{method:'POST',body:JSON.stringify(body)}:{})})
  if(!resp.ok){
    const detail=(await resp.json().catch(()=>null))?.detail
    throw Error(typeof detail==='string'?detail:'Check your settings and try again')
  }
  return resp.json()
}
export function useRoom(){
  const [state,setState]=useState<State|null>(null)
  const [net,setNet]=useState<Network|null>(null)
  const [error,failure]=useState('')
  const [busy,disable]=useState(false)
  const [live,connect]=useState(false)
  const version=useRef(-1)
  const announced=useRef(-1)
  const active=useRef(false)
  const consume=useCallback((next:State,force=false)=>{
    if(next.revision>version.current||force){version.current=next.revision;setState(next)}
  },[])
  useEffect(()=>{
    let stopped=false,clock=0,ws:WebSocket|undefined
    const reload=async(force:boolean)=>{
      try{
        const at=version.current
        const latest=await get<State>('state')
        if(!stopped){consume(latest,force&&!active.current&&version.current===at);failure('')}
      }catch(e){failure((e as Error).message)}
    }
    function start(){
      if(stopped)return
      ws=new WebSocket(location.origin.replace('http','ws')+'/events')
      ws.onopen=()=>{if(key)ws?.send(key);connect(true);reload(true)}
      ws.onmessage=({data})=>{
        announced.current=JSON.parse(data).revision
        if(announced.current>version.current&&!active.current)reload(false)
      }
      ws.onclose=()=>{connect(false);if(!stopped)clock=window.setTimeout(start,2100)}
    }
    get<Network>('network').then(setNet).catch(e=>failure(e.message))
    reload(false);start()
    return()=>{stopped=true;window.clearTimeout(clock);ws?.close()}
  },[consume])
  const send=useCallback(async(payload:Command)=>{
    if(active.current)throw Error('A request is in progress')
    active.current=true;disable(true)
    try{
      const {forRevision,...command}=payload
      const next=await get<State>('op',{...command,expected:forRevision??version.current})
      consume(next);failure('');return next
    }catch(e){
      failure((e as Error).message)
      await get<State>('state').then(s=>consume(s,true)).catch(()=>{})
      throw e
    }finally{
      active.current=false;disable(false)
      if(announced.current>version.current)get<State>('state').then(s=>consume(s)).catch(()=>{})
    }
  },[consume])
  return {state,net,error,busy,live,send,clear:()=>failure('')}
}
export const toCSV=(s:State,n:Network)=>{
  const header='visit,station,cost,pressure_kpa,flow_ls,delta_kpa,expected_p,expected_q,expected_delta,posterior_choice,confidence,alarm'
  return header+'\n'+s.records.map(r=>[r.step,n.nodes[r.probe].code,r.cost,...r.reading,...r.mean,r.summary.choice,r.summary.confidence,r.alarm].join(',')).join('\n')
}
