import {useEffect,useRef} from 'react'
import {Check,CloudRain,Droplets,Map as MapIcon} from 'lucide-react'
import {fmt,leakSize,pct,siteName,type Display,type Network,type Txt} from './model'
import {conduits,inlets,lossAt,rainCells} from './storm'
import {streetDepth,type FloodField} from './flood'
import type {MapControl} from './MapActions'
import './networkMap.css'

// The drainage footprint is in simulator coordinates. Give the supply
// terminals extra room in the schematic so the two quays remain selectable.
const drainBox={left:-144,top:-96,w:288,h:226}
const supplyBox={left:-178,top:-96,w:322,h:244}
function position(box:typeof drainBox,x:number,z:number){
 return {left:(x-box.left)*100/box.w+'%',top:(z-box.top)*100/box.h+'%'}
}

// One pixel per cell of the same interpolated field as Street view.
function Water({field}:{field:FloodField}){
 const canvas=useRef<HTMLCanvasElement>(null)
 const {nx,nz,dx,dz}=field
 useEffect(()=>{
   const ctx=canvas.current?.getContext('2d')
   if(!ctx)return
   const pixels=ctx.createImageData(nx,nz)
   field.depth.forEach((depth,i)=>{
     if(depth<=0)return
     const k=4*i
     pixels.data[k]=22
     pixels.data[k+1]=136
     pixels.data[k+2]=255
     pixels.data[k+3]=Math.min(245,50+depth*980)
   })
   ctx.putImageData(pixels,0,0)
 },[field,nx,nz])
 return <canvas ref={canvas} aria-hidden width={nx} height={nz} className="mapWater"
   style={{...position(drainBox,-nx*dx/2,-nz*dz/2),width:nx*dx*100/drainBox.w+'%',height:nz*dz*100/drainBox.h+'%'}}/>
}

type Props={net:Network;d:Display;t:Txt;map:MapControl}
export function NetworkMap({net,d,t,map}:Props){
 const city=d.view==='city',storm=d.storm
 const editing=!city&&map.editing
 const box=storm?drainBox:supplyBox
 const nodes=storm?inlets:net.nodes.map(n=>n.code==='QA'?{...n,x:0,z:120}:n.code==='QB'?{...n,x:70,z:120}:n)
 const edges=storm?conduits:net.edges
 const cells=storm&&editing?rainCells(storm.event):[]
 const a=storm?.analysis
 const forecast=!!a?.sites
 const field=forecast?a?.field:undefined
 const supply=!city&&!storm&&!editing
 const result=supply&&d.reveal?d.state.result:null
 const district=!city&&!editing?d.district:undefined
 const title=city?t('海隅灣','Victoria Reach'):storm?t('雨水渠','Drains'):t('供水','Supply')
 const hint=city?t('選擇供水或雨水渠','Choose Supply or Drains'):
   editing?storm?t('點井口設堵，點空地降雨','Tap wells to clog or open ground for rain'):t('點測點設定漏水位置','Tap a site to add or remove a leak'):
   district?t('共用儀表','Shared meters'):
   forecast?(a?.before?t('不處理','No action'):a?.outcome?t('複查','Verified'):t('方案預測','Forecast'))+t(' · 路面積水',' · Street depth'):
   result?(d.repaired?t('修復後','After repair'):t('修復前','Before repair')):t('AI 估計','AI estimates')
 return <section className="networkMap" aria-label={title}>
  <header><MapIcon size={22}/><div><h2>{title} <span>2D</span></h2><p>{hint}</p></div></header>
  <div className="plotSpace">
   <div className="networkPlot" data-map-plot onClick={e=>{
     if(!editing||!storm||!map.enabled||e.target!==e.currentTarget)return
     const r=e.currentTarget.getBoundingClientRect()
     const x=Math.round(box.left+(e.clientX-r.left)*box.w/r.width)
     const z=Math.round(box.top+(e.clientY-r.top)*box.h/r.height)
     if(Math.abs(x)<=140&&Math.abs(z)<=96)map.rainAt(x,z)
   }}>
    <svg aria-hidden viewBox={[box.left,box.top,box.w,box.h].join(' ')} preserveAspectRatio="none">
     <defs>
      <pattern id="blocks" patternUnits="userSpaceOnUse" width="70" height="64" x="-105">
       <rect x="5" y="5" width="60" height="54" rx="4" fill="#143c52" stroke="#224c60" strokeWidth=".6"/>
       <path d="M10 10h21v17H10z M35 10h25v8H35z M35 22h25v12H35z M10 31h21v23H10z M35 38h25v16H35z" fill="#1b465a"/>
      </pattern>
     </defs>
     <path d="M-180 -98H150V83H99V91H74V82H-26V92H-58V88H-135V69H-180Z" fill="#0c283c" stroke="#2e8597"/>
     <path d="M-180 -98H150V83H99V91H74V82H-26V92H-58V88H-135V69H-180Z" fill="url(#blocks)"/>
     <path d="M-110 88v17h11V88m53 4v19h12V92m28-9v42H6V83m58 0v42h12V83m30 0v24h10V83" fill="#174357" stroke="#286074"/>
     {edges.map(({a:i,b:j},k)=>{
       const u=nodes[i],v=nodes[j]
       const q=storm?storm.frame.items[i].flow:supply&&d.step?
          (result?(d.repaired?result.repair:result.truth):d.summary).flow[k]:0
       const angle=Math.atan2(v.z-u.z,v.x-u.x)*180/Math.PI+(q<0?180:0)
       return <g key={k}>
        <line x1={u.x} y1={u.z} x2={v.x} y2={v.z} stroke="#5acbbb" strokeWidth="2" opacity=".88"/>
        {d.flow&&Math.abs(q)>1e-6&&<path transform={'translate('+(u.x+v.x)/2+' '+(u.z+v.z)/2+') rotate('+angle+')'} d="M-2 -3L2 0L-2 3" stroke="#cefff6" strokeWidth="1.7" fill="none"/>}
       </g>
     })}
    </svg>
    {field&&<Water field={field}/>}
    {cells.map(c=>{
      const p=inlets[c.site]
      return <span className="mapRainCell" key={c.site} data-rain-site={p.code}
        style={position(box,c.at?.[0]??p.x,c.at?.[1]??p.z)}><CloudRain size={16}/>{c.rain}</span>
    })}
    {district?<div className="mapPairs">
      {district.pairs.map(([i,j],k)=><div key={k}>
       <b>{nodes[i].code} + {nodes[j].code}</b>
       <span data-meter-reading={district.values[k]}>{district.values[k]==null?'…':fmt(district.values[k],storm?1:2)+(storm?' mm':' L/s')}</span>
      </div>)}
    </div>:nodes.map((node,i)=>{
      const pos=position(box,node.x,node.z)
      if(i===nodes.length-1)return <span key={node.code} className="mapTerminal" style={pos}>{node.code}</span>
      const configured=editing&&(storm?lossAt(storm.event,i)>0:map.draft?.includes(i))
      const active=storm?a?.active===i||forecast&&storm.focus===i:supply&&d.selected===i
      const original=storm?a?.actual?.includes(i):result?.truth.sites?.includes(i)
      const verified=storm?!!a?.outcome&&!a.before:!!result&&d.repaired
      const remaining=storm?a?.remaining?.includes(i):result?.verification?.remaining.includes(i)
      const reported=storm?(a?.outcome?original:a?.sites?.includes(i)):result?original:supply&&d.summary.stop&&d.summary.location[i]>=.5
      const fixed=verified&&!remaining&&original
      const probability=storm?a&&!a.wait?a.risk[i]:null:supply&&d.step?d.summary.location[i]:null
      const value=configured?storm?lossAt(storm.event,i)+'%':leakSize(map.levels?.[i]??-1,t):
        field?fmt(100*streetDepth(field,node.x,node.z),1)+' cm':
        fixed?t('已修復','Fixed'):original&&!storm?t('漏水','Leak'):
        probability!=null&&!result?pct(probability,0):''
      const label=[node.code,!storm?siteName(net.nodes[i],d.cn):'',value,
        fixed?(storm?t('已修復','Fixed'):''):remaining&&verified?t('未解決','Unresolved'):reported?t('已定位','Located'):''].filter(Boolean).join(' · ')
      return <button key={node.code} type="button" style={pos} className="mapSite"
        data-station={!storm?node.code:undefined} data-manhole={storm?node.code:undefined}
        data-configured={configured||undefined} data-report={reported||undefined} data-fixed={fixed||undefined}
        data-active={active||undefined} aria-label={label} title={label} aria-pressed={editing?!!configured:undefined}
        disabled={!map.enabled||(!editing&&!forecast)}
        onClick={()=>map.choose({id:i,edge:false})}>
        <b>{fixed?<Check size={13}/>:configured||reported?<Droplets size={12}/>:null}{node.code}</b>
        {value?<small>{value}</small>:!storm&&<span className="place">{siteName(net.nodes[i],d.cn)}</span>}
      </button>
    })}
   </div>
  </div>
 </section>
}
