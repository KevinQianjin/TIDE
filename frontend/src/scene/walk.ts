import * as T from 'three'
import {xs,zs} from './blocks'

// A pedestrian-height inspection camera confined to the public corridors.
// Only the street preset takes over pointer rotation. No pointer lock needed.
export class StreetPilot{
  active=false
  private held=new Set<string>()
  private yaw=0
  private pitch=.06
  private drag={pointer:-1,x:0,y:0}
  private forward=new T.Vector3()
  private delta=new T.Vector3()
  private stop=new AbortController()
  constructor(private canvas:HTMLCanvasElement,private camera:T.PerspectiveCamera,private target:T.Vector3,private invalidate:()=>void){
    const opts={signal:this.stop.signal}
    window.addEventListener('keydown',e=>{
      if(!this.active||e.ctrlKey||e.altKey||e.metaKey||document.querySelector('dialog[open]'))return
      if(['KeyW','KeyA','KeyS','KeyD','ShiftLeft','ShiftRight'].includes(e.code)){this.hold(e.code,true);e.preventDefault()}
    },opts)
    window.addEventListener('keyup',e=>this.hold(e.code,false),opts)
    window.addEventListener('blur',()=>this.held.clear(),opts)
    canvas.addEventListener('pointerdown',e=>{
      if(!this.active||this.drag.pointer>=0)return
      this.drag={pointer:e.pointerId,x:e.clientX,y:e.clientY}
      this.canvas.setPointerCapture(e.pointerId)
    },opts)
    canvas.addEventListener('pointermove',e=>{
      if(!this.active||e.pointerId!==this.drag.pointer)return
      this.yaw-=(e.clientX-this.drag.x)*.0043
      this.pitch=T.MathUtils.clamp(this.pitch-(e.clientY-this.drag.y)*.004,-.90,1.31)
      this.drag.x=e.clientX;this.drag.y=e.clientY
      this.invalidate()
    },opts)
    const end=(e:PointerEvent)=>{if(this.drag.pointer===e.pointerId)this.drag.pointer=-1}
    canvas.addEventListener('pointerup',end,opts);canvas.addEventListener('pointercancel',end,opts)
    canvas.addEventListener('lostpointercapture',end,opts)
  }
  enable(){
    this.active=true
    this.camera.getWorldDirection(this.forward)
    this.yaw=Math.atan2(-this.forward.x,-this.forward.z)
    this.pitch=Math.asin(this.forward.y)
    this.invalidate()
  }
  disable(){this.active=false;this.held.clear();this.drag.pointer=-1}
  hold(key:string,down:boolean){
    if(down&&this.active)this.held.add(key)
    else this.held.delete(key)
    this.invalidate()
  }
  turn(angle:number){this.yaw+=angle;this.invalidate()}
  get moving(){return this.active&&this.held.size>0}
  private open(x:number,z:number){
    if(Math.abs(x)>151.25||Math.abs(z)>109.45)return false
    if(x< -139&&Math.abs(z)<6.5)return false
    return xs.some(a=>Math.abs(x-a)<7.1)||zs.some(b=>Math.abs(z-b)<7.1)||Math.abs(z)>104.3||Math.abs(x)>147.4
  }
  update(dt:number){
    if(!this.active)return
    const d=this.camera.position
    const a=this.yaw,cos=Math.cos(a),sin=Math.sin(a)
    const key=(s:string)=>this.held.has(s)?1:0
    const forward=key('KeyW')-key('KeyS'),side=key('KeyD')-key('KeyA')
    if((forward||side)&&!document.querySelector('dialog[open]')){
      const speed=key('ShiftLeft')||key('ShiftRight')?8.3:3.85
      this.delta.set(cos*side-sin*forward,0,-sin*side-cos*forward).normalize().multiplyScalar(speed*dt)
      if(this.open(d.x+this.delta.x,d.z))d.x+=this.delta.x
      if(this.open(d.x,d.z+this.delta.z))d.z+=this.delta.z
      this.invalidate()
    }
    this.forward.set(-sin*Math.cos(this.pitch),Math.sin(this.pitch),-cos*Math.cos(this.pitch))
    this.target.copy(d).addScaledVector(this.forward,10)
    this.camera.lookAt(this.target)
    this.camera.updateMatrixWorld()
  }
  dispose(){this.stop.abort();this.disable()}
}