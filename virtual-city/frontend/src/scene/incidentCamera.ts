import * as T from 'three'
import type {Network,Display} from '../model'
import type {Climate} from './atmosphere'
import type {streetWeather} from './showers'
import {accessZ} from './leaks'
import {inlets} from '../storm'
import type {FloodRoutes} from './floodRoutes'

/** A second perspective on the very same city, not a crop of the main view.
 * The city camera is left untouched. Both views share every actor transform. */
export class IncidentCamera{
 private view=new T.PerspectiveCamera(43,1,.15,480)
 private target=new T.WebGLRenderTarget(2,2,{minFilter:T.LinearFilter,magFilter:T.LinearFilter,depthBuffer:true})
 private screen=new T.Scene()
 private ortho=new T.OrthographicCamera(-1,1,1,-1,0,1)
 private surface=new T.Mesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({
   depthWrite:false,depthTest:false,
   uniforms:{image:{value:this.target.texture},night:{value:0}},
   vertexShader:'varying vec2 st; void main(){st=uv;gl_Position=vec4(position.xy,0.,1.);}',
   fragmentShader:`
     uniform sampler2D image;
     uniform float night;
     varying vec2 st;
     void main(){
       vec3 col=texture2D(image,st).rgb;
       vec2 e=st*2.-1.;
       col=pow(max(col,vec3(.0)),vec3(.945-.09*night))*(1.06+.22*night);
       col*=1.-.105*dot(e,e);
       gl_FragColor=vec4(col,1.);
       #include <colorspace_fragment>
     }`
 }))
 private frame:HTMLElement|null=null
 private source:SVGSVGElement|null=null
 private status:HTMLElement|null=null
 readonly priority=new T.Vector3()
 private x=0
 private z=0
 private near=0
 private distance=0
 private clock=-1
 private oldKey=''
 private lastText=''
 private focus=-1
 private heading=1
 private obstructed=false
 private hasWater=false
 private vector=new T.Vector3()
 private previous=new T.Vector4()
 constructor(){
   this.surface.frustumCulled=false
   this.screen.add(this.surface)
 }
 set(app:HTMLElement,net:Network,d:Display){
   this.frame=app.querySelector<HTMLElement>('.incidentViewport')
   this.source=app.querySelector<SVGSVGElement>('.incidentLeader')
   this.status=app.querySelector<HTMLElement>('[data-queue]')
   const active=d.dispatch
   if(!active||!this.frame){this.oldKey='';this.lastText='';return}
   const k=active.focus
   const node=d.storm?inlets[k]:net.nodes[k]
   const q=Math.max(active.leaks[k]??0,active.priorLeaks?.[k]??0)
   const key=[!!d.storm,k,active.verified,q,d.motion].join('/')
   if(key!==this.oldKey){this.oldKey=key;this.clock=-1;this.lastText=''}
   this.focus=k
   this.x=node.x;this.z=accessZ(node.z)
   this.priority.set(this.x,3,this.z)
   // Aim along a carriageway. A corner-to-corner shot would enter a tower.
   this.near=d.storm?.75:.52+Math.min(1.3,q*q*.029)
   this.distance=d.storm?9.8:4.45+q*.82
   // Face the closed approach. Followers come to rest behind the jet.
   this.hasWater=!!d.storm||(active.leaks[k]??0)>.01
   this.obstructed=!d.storm&&q>=4.9&&k<12
   this.heading=this.obstructed||d.storm?(node.x>0?1:-1):node.x>0?-1:1
 }
 render(r:T.WebGLRenderer,scene:T.Scene,camera:T.Camera,air:Climate,t:number,plan:FloodRoutes,w:number,h:number,change:boolean,weather:ReturnType<typeof streetWeather>,mirrors:boolean){
   if(!this.frame||!this.source)return
   const rect=this.frame.getBoundingClientRect()
   if(rect.width<5||rect.height<5)return
   const x=Math.round(rect.left),y=Math.round(h-rect.bottom)
   const width=Math.round(rect.width),height=Math.round(rect.height)
   if(change||this.clock<0){
     const v=this.vector.set(this.x,.93,this.z).project(camera)
     const tx=Math.round((.5+v.x*.5)*w),ty=Math.round((.5-v.y*.5)*h)
     const inside=tx>=0&&tx<w&&ty>=0&&ty<h&&v.z<1
     this.source.style.display=inside?'':'none'
     if(inside){
       const vertical=rect.bottom<ty&&w<=760&&h>w
       const fromX=vertical?rect.left+width*.5:rect.left
       const fromY=vertical?rect.bottom:rect.top+height*.53
       const mid=vertical?fromY+28:fromX-32
       const points=vertical?[fromX,mid]:[mid,fromY]
       this.source.firstElementChild?.setAttribute('d','M'+fromX+' '+fromY+' L'+points.join(' ')+' L'+tx+' '+ty)
       const dot=this.source.lastElementChild!
       dot.setAttribute('cx',String(tx));dot.setAttribute('cy',String(ty))
     }
   }
   if(this.status){
     const {held,queued,closed,longest}=plan.stats
     const cn=this.status.dataset.language==='zh'
     // Sighted users see the actual lines of vehicles. Only the accessible
     // status reports numbers, and a red-light stop is excluded.
     const label=held?(cn?'全區有 '+held+' 輛車受阻，最長車龍 '+longest+' 輛':held+' vehicles held, longest queue '+longest):''
     let waiting=0,departing=0
     for(const car of plan.drivers){
       if(car.node.i+4*car.node.j!==this.focus)continue
       if(car.trip&&car.node.direction%2===0)departing++
       else if(!car.roll&&!car.trip)waiting++
     }
     const counts={queued,drivers:plan.stats.drivers,closed,waiting,departing,longest}
     for(const [k,n] of Object.entries(counts)){
       if(this.status.dataset[k]!==String(n))this.status.dataset[k]=String(n)
     }
     if(this.lastText!==label||this.status.textContent!==label||this.status.dataset.queue!==String(held)){
       this.status.textContent=label
       this.status.dataset.queue=String(held)
       this.status.dataset.traffic=held?'queued':closed?'closed':'clear'
       this.lastText=label
     }
   }
   // Render closeups at film cadence to avoid taxing the full-screen view.
   const scale=Math.min(1.42,(this.frame.parentElement?.dataset.enlarged?870:544)/width)
   const iw=Math.round(width*scale),ih=Math.round(height*scale)
   if(t-this.clock>=.031||this.clock<0||iw!==this.target.width||ih!==this.target.height){
     this.target.setSize(iw,ih)
     this.view.aspect=width/height
     this.view.updateProjectionMatrix()
     const dist=this.distance*(this.view.aspect<1.54?.94:1)
     if(this.z>85)this.view.position.set(this.x+dist*this.heading*.81,1.5+dist*.37,this.z+dist*.68)
     else if(this.obstructed)this.view.position.set(this.x+dist*this.heading,1.2+dist*.46,this.z-dist*.54*this.heading)
     else this.view.position.set(this.x+dist*this.heading,1.0+dist*.26,this.z+dist*.26)
     this.view.lookAt(this.x,this.near,this.z)
     this.view.updateMatrixWorld()
     const echo=air.u.echoOn.value
     try{
       // Regenerate the road plane reflection in the street camera's own
       // projection. It is never valid to reuse the aerial texture here.
       weather.reflect(r,scene,this.view,mirrors&&this.hasWater,this.clock<0,.68,true)
       r.setRenderTarget(this.target)
       r.render(scene,this.view)
       this.clock=t
     }finally{r.setRenderTarget(null);air.u.echoOn.value=echo}
   }
   this.surface.material.uniforms.night.value=air.u.uNight.value
   const clear=r.autoClear
   r.getViewport(this.previous)
   try{
     r.autoClear=false
     r.setViewport(x,y,width,height)
     r.render(this.screen,this.ortho)
   }finally{r.setViewport(this.previous);r.autoClear=clear}
 }
 dispose(){this.clock=-1;this.target.dispose();this.surface.geometry.dispose();this.surface.material.dispose()}
}
