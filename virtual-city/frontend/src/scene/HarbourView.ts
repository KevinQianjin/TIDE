import {fitSiteLabels,type SiteLabel} from './siteLabels'
import * as T from 'three'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'
import type {Network,Display} from '../model'
import {cleanup} from './kit'
import {buildBlocks} from './blocks'
import {waterfront} from './harbour'
import {residents,signals,traffic} from './mobility'
import {landmarks} from './landmarks'
import {carriers,TrackingRig,type Carrier} from './tracking'
import {StreetPilot} from './walk'
import {InspectionLens} from './lens'
import {districtLens,districtLabels} from './districtSurvey'
import {IncidentCamera} from './incidentCamera'
import {leakScene,accessZ} from './leaks'
import {FinishPass} from './finish'
import {windowReflections} from './surfaces'
import {streetWeather} from './showers'
import {ocean} from './ocean'
import {atmosphere} from './atmosphere'
import {horizon} from './horizon'
import {inlets,conduits,localRate,peakRain} from '../storm'
import {stormGeometry} from './drains'
import {scanScene} from './scan'
import {pipes} from './pipework'

type Tour={from:T.Vector3;to:T.Vector3;focus:T.Vector3;target:T.Vector3;z0:number;z1:number;since:number;ms:number}
export class HarbourView{
  readonly camera=new T.PerspectiveCamera(39,1,.25,7200)
  private scene=new T.Scene()
  private controls:OrbitControls
  private pilot:StreetPilot
  private section=new T.Plane(new T.Vector3(0,0,-1),280)
  private air=atmosphere()
  private cube=windowReflections()
  private final?:FinishPass
  private lens?:InspectionLens
  private examining=false
  private shotAt=0
  private holdAt=0
  private detail=new IncidentCamera()
  private leaks=leakScene(this.air)
  private city=buildBlocks(this.section,this.air,this.cube)
  private weather=streetWeather(this.air,this.city)
  private rain=-1
  private wet=-1
  private quay=waterfront(this.section)
  private cars=traffic(this.section,this.air,this.cube)
  private walkers=residents(this.section,this.air)
  private rig=new TrackingRig(this.quay.trails[0],this.cars.coach,this.walkers.follow)
  private lamps=signals(this.section)
  private district=landmarks(this.section,this.air)
  private relight=0
  private water=ocean(this.air,this.quay.trails)
  private distant=horizon(this.air)
  private lines
  private scan:ReturnType<typeof scanScene>
  private runoff?:ReturnType<typeof stormGeometry>
  private ink=new T.Color('#041027')
  private ray=new T.Raycaster()
  private sun=this.air.sun
  private frame=0
  private size=new T.Vector2()
  private observer:ResizeObserver
  private dirty=true
  private moving?:Tour
  private state?:Display
  private last=0
  private t=0
  private hidden=false
  private coords=new T.Vector3()
  private fps=0
  private fpsStart=0
  private pacedTicks=0
  private slow=false
  private lowFrames=0
  private steadyFrames=0
  private quality=1
  private basePixel=1
  private height=800
  private width=1280
  private disposed=false
  private parallel:KHR_parallel_shader_compile|null
  private startup:'new'|'ready'|'lost'|(()=>boolean)='new'
  private glassTimer=0
  private revision=1
  private glassRevision=0
  // Request the device before constructing buildings and loading local images.
  // A failed retry should not build a second scene that can never be drawn.
  static create(canvas:HTMLCanvasElement,net:Network,pins:HTMLElement,onFrame:(fps:number)=>void,north:HTMLElement|null){
    // Three requests an alpha channel even for an opaque scene. Request the
    // same buffer explicitly so a missing device is a normal null result.
    const context=canvas.getContext('webgl2',{alpha:true,antialias:true,preserveDrawingBuffer:true,powerPreference:'high-performance'})
    if(!context||context.isContextLost())return null
    const renderer=new T.WebGLRenderer({canvas,context})
    try{return new HarbourView(renderer,canvas,net,pins,onFrame,north)}
    catch(error){renderer.dispose();throw error}
  }
  private constructor(private renderer:T.WebGLRenderer,private canvas:HTMLCanvasElement,private net:Network,private pins:HTMLElement,private onFrame:(fps:number)=>void,private north:HTMLElement|null){
    const r=this.renderer
    const gl=r.getContext()
    r.setClearAlpha(1)
    // Request the extension alongside the other renderer capabilities, before
    // the controls start compiling shaders on their separate WebGL context.
    this.parallel=this.parallelShaders()
    const dbg=gl.getExtension('WEBGL_debug_renderer_info')
    const engine=dbg?gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL):''
    this.slow=/swiftshader|llvmpipe|software/i.test(engine)
    if(!this.slow)this.final=new FinishPass(r)
    this.basePixel=Math.min(window.devicePixelRatio||1,this.slow?1:1.65)
    r.setPixelRatio(this.basePixel)
    r.localClippingEnabled=false
    r.shadowMap.enabled=true
    r.shadowMap.type=T.PCFSoftShadowMap
    r.shadowMap.autoUpdate=false
    r.shadowMap.needsUpdate=true
    this.scene.background=new T.Color('#b9d5e2')
    this.scene.fog=this.air.fog
    this.sun.castShadow=true
    this.sun.shadow.mapSize.setScalar(this.slow?1536:3072)
    Object.assign(this.sun.shadow.camera,{left:-201,right:201,top:210,bottom:-192,near:30,far:710})
    this.sun.shadow.bias=-.000125;this.sun.shadow.normalBias=.124
    this.sun.shadow.camera.updateProjectionMatrix()
    this.lines=pipes(net)
    this.scan=scanScene(net,this.city)
    this.scene.add(this.scan.root,this.weather.root,this.leaks.root)
    this.scene.add(this.sun,this.sun.target,this.air.fill,this.air.dome,this.distant,this.water.mesh,this.city,this.quay.root,this.cars.root,this.walkers.root,this.lamps.root,this.district.root,this.lines.root)
    this.camera.position.set(133,113,350)
    const orbit=this.controls=new OrbitControls(this.camera,canvas)
    this.pilot=new StreetPilot(canvas,this.camera,orbit.target,()=>{this.dirty=true;this.revision++})
    orbit.enableDamping=!this.slow
    orbit.dampingFactor=.14
    orbit.screenSpacePanning=false
    orbit.minPolarAngle=.04;orbit.maxPolarAngle=Math.PI*.487
    orbit.minDistance=8;orbit.maxDistance=1950;orbit.zoomSpeed=1.05
    orbit.target.set(0,16,0);orbit.update()
    orbit.addEventListener('start',()=>{
      if(this.rig.mode||this.cruise){
        this.canvas.dispatchEvent(new CustomEvent('trackingend'))
        this.rig.mode=null;this.cameraStyle='inspect'
      }
      this.moving=undefined;this.cruise=false;this.dirty=true
    })
    orbit.addEventListener('change',()=>{this.dirty=true;this.revision++})
    this.observer=new ResizeObserver(()=>this.resize())
    this.observer.observe(canvas)
    this.resize()
    canvas.addEventListener('webglcontextlost',this.contextLost)
    canvas.addEventListener('webglcontextrestored',this.contextRestored)
    document.addEventListener('visibilitychange',this.visibility)
    this.frame=requestAnimationFrame(this.draw)
  }
  private parallelShaders(){
    const ext=this.renderer.extensions
    return ext.has('KHR_parallel_shader_compile')?ext.get('KHR_parallel_shader_compile'):null
  }
  private contextLost=()=>{
    this.startup='lost'
    this.canvas.removeAttribute('data-city-ready')
    this.last=this.fpsStart=this.fps=this.pacedTicks=0
    // Detach Three's disposal listeners before a resize can delete old GL
    // handles in the restored context. Keep the CPU scene and camera intact.
    this.releaseGraphics();this.air.release()
  }
  private contextRestored=()=>{
    // Three registered its listener first and has rebuilt the extension cache.
    this.renderer.setClearAlpha(1)
    this.parallel=this.parallelShaders()
    this.renderer.shadowMap.needsUpdate=true
    this.cube.invalidate()
    this.revision++
    this.startup='new'
    this.dirty=true
  }
  private visibility=()=>{this.hidden=document.hidden;this.last=0;this.dirty=true}
  private resize(){
    const {clientWidth:w,clientHeight:h}=this.canvas
    if(!w||!h)return
    const changed=w!==this.width||h!==this.height
    if(changed)this.lens?.clear()
    this.width=w;this.height=h
    this.renderer.setSize(w,h,false)
    this.frameDistrict()
    if(changed&&this.state&&this.cameraStyle!=='inspect')this.go(this.cameraStyle,true)
    this.dirty=true
  }
  // Fit to the actual investigation area. Moving the projection centre keeps
  // the orbit, zoom focus, and all survey pins on one world-space camera.
  fitDetail(){
    if(!this.state?.dispatch)return
    this.frameDistrict()
    this.go('survey',true)
    this.dirty=true
    this.revision++
  }
  private frameDistrict(){
    const w=this.width,h=this.height,ratio=w/h
    const landscape=h<=620&&w>h
    const portrait=w<=760&&!landscape
    // Reserve space for the actual action strip. A centred strip has no side gutter.
    const app=this.canvas.parentElement
    const compact=this.state?.compact
    const panel=portrait||compact?app?.querySelector<HTMLElement>('.floatingInspector,.drawer'):null
    const collapsed=panel?.classList.contains('collapsed')
    const city=this.state?.view==='city'
    const shelf=panel?Math.min(panel.offsetHeight,h*.51):city?66:0
    if(compact&&!this.state?.immersive){
      const inset=app?.querySelector<HTMLElement>('.incidentWindow')
      if(inset&&this.state?.dispatch){
        const detail=inset.getBoundingClientRect()
        const cap=app?.querySelector<HTMLElement>('.floatingInspector .island')?.getBoundingClientRect().top??h-shelf-10
        const right=portrait?w-5:Math.max(w*.46,detail.left-3)
        const top=portrait?detail.bottom+3:landscape?19:62
        const foot=landscape?12:portrait?3:23
        const area=Math.max(135,cap-top-foot)
        this.fit=Math.max(310*h/Math.max(163,right-22),(landscape?173:201)*h/area,245)
        this.camera.setViewOffset(w,h,(w-right)*.46,h*.5-top-area*.51,w,h)
        this.camera.updateProjectionMatrix()
        return
      }
      if(landscape&&this.state?.storm&&!this.state.storm.surface&&!this.state?.district){
        // The wells line up in four columns. Look along them to separate all
        // three rows and the outfall even with the rain controls open.
        const usable=Math.max(128,h-Math.max(148,shelf)-9)
        this.fit=Math.max(226,288*h/(w-34),101*h/(usable-55))
        this.camera.setViewOffset(w,h,0,h*.5-usable*.51,w,h)
        this.camera.updateProjectionMatrix()
        return
      }
      const sites=landscape&&(app?.dataset.design==='on'||this.state?.state.config.mode==='map'&&!city&&!this.examining)
      const top=sites?12:portrait?61:landscape?48:70
      const spare=city?(portrait?80:82):shelf+(sites?44:landscape?10:portrait?14:28)
      const centre=(top+h-spare)/2
      const area=Math.max(h*.56,h-top-spare)
      this.fit=portrait?Math.max((city?376:353)/ratio,206*h/area):
        Math.max((city?347:352)*h/(w-34),landscape?269:Math.min(405,229*h/area),city?300:276)
      this.camera.setViewOffset(w,h,0,h*.5-centre,w,h)
      this.camera.updateProjectionMatrix()
      return
    }
    const top=portrait?(city?Math.min(160,h*.24):Math.min(144,h*.215)):0
    const bottom=h-shelf-(app?.classList.contains('touring')?89:16)
    const left=city&&!app?.classList.contains('touring')?50:landscape?265:Math.min(350,Math.max(282,w*.229)+w*.018)
    const right=landscape?47:75
    const usable=Math.max(215,w-left-right)
    this.fit=portrait?Math.max((city?392:379)/ratio,236*h/Math.max(bottom-top,148)):Math.max((landscape?360:352)*h/usable,landscape?320:304)
    const cy=portrait?(top+bottom)/2-(this.state?.storm?.surface&&!collapsed?42:0): h*.5+4
    if(this.state?.immersive)this.camera.setViewOffset(w,h,0,0,w,h)
    else this.camera.setViewOffset(w,h,portrait?0:(right-left)/2,h*.5-cy,w,h)
    this.camera.updateProjectionMatrix()
  }
  set(state:Display){
    const old=this.state
    this.state=state
    const now=performance.now()
    if(old?.shot!==state.shot){this.shotAt=now;this.holdAt=0}
    if(state.following&&this.holdAt){this.shotAt+=now-this.holdAt;this.holdAt=0}
    if(!state.following&&!this.holdAt)this.holdAt=now
    this.frameDistrict()
    if(!old||state.view!==old.view||state.layer!==old.layer||old.storm?.surface!==state.storm?.surface||!state.motion)this.revision++
    this.scan.set(state)
    if(state.storm&&!this.runoff){
      this.runoff=stormGeometry()
      this.scene.add(this.runoff.root)
    }
    this.runoff?.apply(state.storm,state.flow)
    if(this.runoff&&state.layer==='surface')this.runoff.root.visible=false
    this.leaks.set(this.net,state)
    this.detail.set(this.canvas.parentElement!,this.net,state)
    this.examining=state.view!=='city'&&state.layer==='lens'
    if(this.examining){
      this.lens??=new InspectionLens()
      if(!old||old.layer!==state.layer||old.view!==state.view||old.selected!==state.selected)this.lens.clear()
    }
    this.lines.set(state)
    const surface=state.storm?.surface?state.storm:undefined
    const place=surface&&surface.focus>=0?inlets[surface.focus]:undefined
    const localRain=surface&&place?localRate(surface.event,place.x,place.z)/Math.max(1,peakRain(surface.event)):1
    const urban=state.layer==='surface'||state.view==='city'||this.examining
    const rain=surface?Math.min(1,surface.frame.rain*localRain/90):urban&&!state.storm&&state.showers ? .82 : 0
    const pooling=surface?.analysis?.field?.depth.some(v=>v>.005)
    const wet=surface?.analysis
      ? Math.max((surface.analysis.film??1)*localRain,pooling ? .34 : 0)
      : surface?Math.min(1,peakRain(surface.event)*localRain/52)*Math.min(1,surface.frame.second/54)*(1-.56*T.MathUtils.smoothstep(surface.frame.second,480,900)):rain
    if(!old||old.minutes!==state.minutes||rain!==this.rain||!!surface!==!!old.storm?.surface||old.view!==state.view||old.layer!==state.layer){
      window.clearTimeout(this.relight)
      this.relight=window.setTimeout(()=>{this.cube.invalidate();this.dirty=true},surface?.analysis?.sites?980:215)
      this.air.mode(urban||surface?state.minutes:648,rain,wet)
      this.rain=rain
      this.renderer.shadowMap.needsUpdate=true
    }
    this.wet=wet;this.air.u.uWet.value=wet
    this.weather.set(state.storm)
    if(state.shot==='city'&&old?.shot!=='city')this.go('survey')
    else if(old?.layer==='surface'&&state.layer!=='surface'&&!state.district)this.go('survey')
    else if(state.layer==='surface'&&old?.layer!=='surface'&&!surface)this.go('survey')
    else if(state.dispatch&&(!old?.dispatch||state.dispatch.verified!==old.dispatch.verified))this.go('survey')
    else if(surface&&(!old?.storm?.surface||surface.focus!==old.storm.focus)){
      this.go(surface.focus<0?'survey':String(surface.focus))
    }else if(old?.storm?.surface&&!surface)this.go('home')
    else if(state.storm?.analysis?.sites&&state.storm.focus<0&&(old?.storm?.focus??-1)>=0)this.go('survey')
    else if((this.rig.mode||old?.immersive)&&!state.immersive){
      this.go('home')
      this.canvas.dispatchEvent(new CustomEvent('trackingend',{detail:'port'}))
    }else if(!old||old.view!==state.view&&(old.view==='city'||state.view==='city'))this.go('home',!old)
    else if(this.width>this.height&&this.height<=620&&this.cameraStyle==='survey'&&!!old.storm!==!!state.storm)this.go('survey')
    else if(this.width<=760&&this.width<this.height&&old&&this.cameraStyle!=='inspect'&&
       ['survey','port','top'].includes(this.cameraStyle)&&
       (old.state.episode!==state.state.episode||(!old.state.pending&&!old.state.records.length)!==(!state.state.pending&&!state.state.records.length)))this.go(this.cameraStyle)
    this.dirty=true
  }
  private endpoint(index:number){
    const n=(this.state?.storm?inlets:this.net.nodes)[index]
    const v=new T.Vector3(n.x,(this.state?.storm?-1.4:-2)-2*n.depth,n.z).project(this.camera)
    return {x:(v.x*.5+.5)*this.width,y:(.5-v.y*.5)*this.height,z:v.z}
  }
  // Narrow pipes at aerial scale can be much thinner than a fingertip.
  // First try the actual cylinder. A miss can snap to the nearest projected
  // centre line, using the same geometry and perspective as the shader.
  pickPipe(x:number,y:number,touch:boolean){
    const id=this.pipeAt(x,y)
    if(id>=0||!this.scan.root.visible||this.examining&&!this.lens?.contains(x,y))return id
    let best=touch?14:6,match=-1
    const pipes=this.state?.storm?conduits:this.net.edges
    for(let i=0;i<pipes.length;i++){
      const a=this.endpoint(pipes[i].a),b=this.endpoint(pipes[i].b)
      if(Math.max(a.z,b.z)>1||Math.min(a.z,b.z)<-1)continue
      const u=b.x-a.x,v=b.y-a.y
      const t=T.MathUtils.clamp(((x-a.x)*u+(y-a.y)*v)/Math.max(1,u*u+v*v),0,1)
      const dist=Math.hypot(a.x+t*u-x,a.y+t*v-y)
      if(dist<best){best=dist;match=i}
    }
    return match
  }
  // The rain field lies on this plane. Use its inverse projection after
  // every orbit, dolly and mobile view offset, never a fitted screen box.
  rainAt(x:number,y:number){
    if(!this.scan.root.visible||!this.state?.storm||this.state.storm.analysis)return null
    this.ray.setFromCamera(new T.Vector2(2*x/this.width-1,1-2*y/this.height),this.camera)
    const hit=this.ray.ray.intersectPlane(new T.Plane(new T.Vector3(0,1,0),-.66),this.coords)
    return hit&&Math.abs(hit.x)<=140&&Math.abs(hit.z)<=96?{x:Math.round(hit.x),z:Math.round(hit.z)}:null
  }
  refreshNotes(){this.dirty=true}
  private positionNote(el:HTMLElement,index:number){
    const edge=el.dataset.end!==undefined
    const a=this.endpoint(index),b=edge?this.endpoint(Number(el.dataset.end)):a
    const w=this.width,h=this.height,x=Math.round((a.x+b.x)/2),y=Math.round((a.y+b.y)/2)
    const visible=Math.max(a.z,b.z)<1&&Math.min(a.z,b.z)>-1&&x>0&&x<w&&y>0&&y<h&&(!this.examining||this.lens?.contains(x,y))
    if(!visible){el.style.visibility='hidden';return}
    el.style.visibility='visible'
    el.style.transform='translate3d('+x+'px,'+y+'px,0)'
    if(edge){
      const line=el.firstElementChild as HTMLElement
      line.style.width=Math.hypot(a.x-b.x,a.y-b.y)+'px'
      line.style.transform='translate(-50%,-50%) rotate('+Math.atan2(b.y-a.y,b.x-a.x)+'rad)'
    }
    if(el.classList.contains('noteAnchor')){
      const node=el.lastElementChild as HTMLElement
      const width=node.offsetWidth,height=node.offsetHeight
      const margin=9,header=h<=500?50:67
      const bar=this.canvas.parentElement?.querySelector<HTMLElement>('.island')
      const lower=bar?.getBoundingClientRect().top??h
      const bound=h<500?h-6:lower-8
      const left=x+width+32<w?x+21:x-width>32?x-width-21:x-width/2
      const top=left===x-width/2&&y-height-20>=header?y-height-20:y-height*.55
      const dx=T.MathUtils.clamp(left,margin,w-margin-width)-x
      const dy=T.MathUtils.clamp(top,Math.max(margin,Math.min(header,bound-height)),Math.max(margin,bound-height))-y
      node.style.transform='translate3d('+Math.round(dx)+'px,'+Math.round(dy)+'px,0)'
    }
  }
  pipeAt(x:number,y:number){
    let id=-1
    if(this.scan.root.visible&&x>=0&&y>=0){
      if(this.examining&&!this.state?.following)this.lens?.track(x,y)
      this.ray.setFromCamera(new T.Vector2(x*2/this.width-1,1-y*2/this.height),this.camera)
      const tubes=this.state?.storm&&this.runoff?this.runoff.skin:this.lines.tubes
      id=this.ray.intersectObject(tubes,false)[0]?.instanceId??-1
    }
    this.scan.pick(this.state?.storm?-1:id)
    this.runoff?.select(id)
    this.dirty=true
    return id
  }
  private fit=304
  private cruise=false
  private cameraStyle='port'
  walk(code:string,pressed:boolean){this.pilot.hold(code,pressed)}
  go(action:string,instant=false){
    if(this.pilot.active){
      if(action==='left'||action==='right'){this.pilot.turn(action==='left'?.31:-.31);return}
      if(action==='in'||action==='out'){
        this.camera.fov=T.MathUtils.clamp(this.camera.fov*(action==='in'?.8:1.25),34,79)
        this.camera.updateProjectionMatrix();this.dirty=true;return
      }
    }
    this.pilot.disable()
    this.controls.enabled=true
    if(carriers.includes(action as Carrier)&&this.state?.immersive){
      this.cruise=false;this.moving=undefined
      this.cameraStyle=action
      this.rig.mode=action as Carrier
      this.rig.sample(this.width<this.height,this.air.u.uRain.value>0,this.t)
      this.camera.position.copy(this.rig.eye)
      this.controls.target.copy(this.rig.aim)
      this.camera.fov=this.rig.fov
      this.camera.updateProjectionMatrix()
      this.camera.lookAt(this.controls.target);this.camera.updateMatrixWorld()
      this.dirty=true;this.revision++
      return
    }
    if(this.rig.mode){
      this.rig.mode=null;this.cameraStyle='inspect'
      this.canvas.dispatchEvent(new CustomEvent('trackingend',{detail:action==='home'?'port':action}))
    }
    if(Number.isInteger(Number(action)))this.cameraStyle='inspect'
    const at=this.controls.target.clone(),pos=this.camera.position.clone().sub(at)
    let target=at.clone(),delta=pos.clone(),zoom=this.camera.fov
    const aerial=!(this.state?.view==='city')
    const compact=this.width<760&&this.width<this.height
    const shot=(x:number,y:number,z:number,degree:number,scale=1)=>{
      zoom=degree
      delta.set(x,y,z).normalize().multiplyScalar(this.fit*scale/(2*Math.tan(T.MathUtils.degToRad(zoom*.5))))
    }
    this.cruise=false
    if(action==='home')action=aerial?'survey':'port'
    if(['survey','port','pier','street','rooftop','cruise','top'].includes(action))this.cameraStyle=action
    this.controls.maxPolarAngle=this.cameraStyle==='street'?Math.PI*.59:Math.PI*.487
    switch(action){
      case 'port':
        target.set(0,compact?16:16,0)
        shot(.39,compact?.475:.26,1,compact?42:39,compact?.81:.93)
        break
      case 'survey':
        if(this.state?.shot==='city'||this.state?.district){
          target.set(0,0,0)
          shot(.155,1.6,1,compact?33:29,compact?1.02:1.055)
          break
        }
        if(this.state?.dispatch){
          const flat=this.height<=620&&this.width>this.height
          target.set(0,2,10)
          shot(flat?0:.115,flat?1.1:1.75,1,compact?32:29,1.04)
          break
        }
        if(this.state?.storm?.surface&&this.state.storm.analysis?.sites){
          // Keep every inlet visible. A steep diagonal looks down the
          // streets without hiding the far bank behind towers.
          const landscape=this.height<=620&&this.width>this.height
          target.set(0,2,0)
          shot(landscape?0:.21,landscape?1:1.68,1,compact?32:26,landscape?1.18:1.015)
          break
        }
        if(this.state?.compact&&this.state.storm&&!this.state.storm.surface&&this.height<=620&&this.width>this.height){
          target.set(0,-3,16)
          shot(0,.65,1,21);break
        }
        target.set(0,aerial?-3:11,0)
        shot(compact?.22:.42,compact?1.42:.94,1,compact?31:25,1.03);break
      case 'cruise':
        this.cruise=true
        target.set(0,18,0)
        shot(.46,.34,1,41,compact?.84:.81);break
      case 'pier':
        target.set(-20,14,38);delta.set(96,12,143);zoom=53;break
      case 'street':
        target.set(-34.8,5.9,-8);delta.set(-5.65,-3.55,57);zoom=62;break
      case 'rooftop':
        target.set(4,32,-27);delta.set(51,17,97);zoom=51;break
      case 'quays':
        this.cameraStyle='inspect'
        target.set(35,-3,76)
        delta.set(20,76,98).multiplyScalar(compact?2.1:1.03);zoom=43;break
      case 'top':target.set(0,0,0);shot(0,1,.052,16,1.05);break
      case 'left':delta.applyAxisAngle(new T.Vector3(0,1,0),-.48);break
      case 'right':delta.applyAxisAngle(new T.Vector3(0,1,0),.48);break
      case 'in':delta.multiplyScalar(1/1.33);break
      case 'out':delta.multiplyScalar(1.33);break
      default:{
        const n=(this.state?.storm?inlets:this.net.nodes)[Number(action)]
        if(!n)return
        target.set(n.x,aerial?-2:4,n.z)
        if(this.state?.storm?.surface){
          target.set(n.x,1.55,n.z)
          if(this.state.storm.analysis)delta.set(3.8,5.25,16.5).multiplyScalar(compact?1.24:1)
          else delta.set(3.4,3.65,14.6).multiplyScalar(compact?1.18:1)
          zoom=51;break
        }
        delta.set(50,94,82).multiplyScalar(compact?1.3:1)
        zoom=45
      }
    }
    const to=target.clone().add(delta)
    if(instant||!this.state?.motion){
      this.moving=undefined
      this.controls.target.copy(target);this.camera.position.copy(to)
      this.camera.fov=zoom;this.camera.updateProjectionMatrix();this.controls.update()
      if(action==='street'){this.controls.enabled=false;this.pilot.enable()}
    }else{
      const distance=to.distanceTo(this.camera.position)
      this.moving={from:this.camera.position.clone(),to,focus:at,target,z0:this.camera.fov,z1:zoom,since:performance.now(),ms:Math.min(1750,480+distance*2.4)}
    }
    this.dirty=true
    this.revision++
  }
  private project(){
    const {width:w,height:h}=this
    const cam=this.camera
    const heading=Math.atan2(cam.position.x-this.controls.target.x,cam.position.z-this.controls.target.z)
    if(this.north)this.north.style.transform='rotate('+(-heading)+'rad)'
    const active=this.state?.storm?.focus??this.state?.selected
    const city=this.state?.view==='city'
    if(this.state?.district){
      districtLabels(this.canvas.parentElement!,this.state,this.net,cam,w,h)
      return
    }
    const fit=!this.examining&&(!!this.state?.dispatch||!!this.pins.dataset.editable||this.pins.hasAttribute('data-many')||this.pins.hasAttribute('data-overview'))
    if(this.pins.hasAttribute('data-fit')!==fit)this.pins.toggleAttribute('data-fit',fit)
    const sites:SiteLabel[]=[]
    const hits:number[][]=[]
    for(const el of [...this.pins.children].sort((a,b)=>Number((b as HTMLElement).dataset.priority)-Number((a as HTMLElement).dataset.priority)) as HTMLElement[]){
      const index=Number(el.dataset.node)
      if(el.dataset.rainPin){
        const v=this.coords.set(Number(el.dataset.x),.66,Number(el.dataset.z)).project(cam)
        const x=Math.round((v.x*.5+.5)*w),y=Math.round((.5-v.y*.5)*h)
        const a=this.endpoint(index)
        el.style.transform='translate3d('+x+'px,'+y+'px,0)'
        el.style.visibility=v.z>1||v.z< -1||x<0||y<0||x>w||y>h?'hidden':''
        el.style.setProperty('--distance',Math.hypot(a.x-x,a.y-y)+'px')
        el.style.setProperty('--direction',Math.atan2(a.y-y,a.x-x)+'rad')
        continue
      }
      if(el.dataset.annotation){this.positionNote(el,index);continue}
      const node=(this.state?.storm?inlets:this.net.nodes)[index]
      if(!node)continue
      const v=this.coords.set(node.x,city||this.state?.dispatch?1.3:this.state?.storm?1.5:-node.depth*2+1.2,this.state?.dispatch&&!this.state.storm?accessZ(node.z):node.z).project(cam)
      const x=Math.round((v.x*.5+.5)*w),y=Math.round((.5-v.y*.5)*h)
      const chosen=active===index
      const priority=Number(el.dataset.priority)
      if(fit){
        sites.push({node:el,index,x,y,priority,open:v.z>=-1&&v.z<=1&&x>=3&&x<=w-3&&y>=8&&y<=h-6})
        continue
      }
      const big=chosen||priority>=4
      const narrow=w<=760
      const offset=big?(narrow?26:40):12
      const baseWidth=big?(narrow?94:112):priority===3?(narrow?61:72):narrow?32:38
      const ww=el.dataset.centre||big&&narrow?(el.firstElementChild?.clientWidth||baseWidth):baseWidth
      const hh=big?32:narrow?20:23
      const separate=!this.state?.storm&&this.state?.summary.ambiguous&&[12,13].includes(index)&&w<960
      const offsetX=separate?(index===12?-1:1)*(w<500?36:18):0
      const tx=Math.max(ww/2+6,Math.min(w-ww/2-6,x+offsetX))
      let yy=y-offset-hh*.5
      const occupied=()=>hits.some(([u,z,m,n])=>Math.abs(tx-u)<(ww+m)/2+3&&Math.abs(yy-z)<(hh+n)/2+3)
      if(priority>=3&&!chosen)for(let attempt=0;occupied()&&attempt<4;attempt++)yy-=hh+7
      const off=v.z>1||v.z< -1||x<3||x>w-3||y<24||y>h-10
      const outside=this.examining&&!this.lens?.contains(x,y,big?20:15)
      const display=(off||outside||occupied()&&priority<3)?'none':''
      if(!display){
        hits.push([tx,yy,ww,hh])
        const dx=(tx-x)+'px',dy=(y-offset-hh*.5-yy)+'px'
        if(el.style.getPropertyValue('--dx')!==dx)el.style.setProperty('--dx',dx)
        if(el.style.getPropertyValue('--dy')!==dy)el.style.setProperty('--dy',dy)
        const tilt=Math.atan2(x-tx,y-hh*.5-yy)+'rad'
        if(el.style.getPropertyValue('--tilt')!==tilt)el.style.setProperty('--tilt',tilt)
      }
      if(el.style.display!==display)el.style.display=display
      const move='translate3d('+x+'px,'+y+'px,0)'
      if(el.style.transform!==move)el.style.transform=move
    }
    if(fit)fitSiteLabels(this.canvas.parentElement!,sites,w,h)
  }
  private lastReflection=-1
  private cameraChanged(){
    const moved=this.lastReflection!==this.revision
    this.lastReflection=this.revision
    return moved
  }
  private draw=(now:number)=>{
    if(this.disposed)return
    this.frame=requestAnimationFrame(this.draw)
    if(this.hidden||this.canvas.parentElement?.dataset.section==='on'){this.last=0;this.fpsStart=0;this.fps=0;this.pacedTicks=0;this.dirty=true;return}
    // Context restoration creates new programs. Never poll the old handles or
    // expose projected map targets before the replacement frame is drawn.
    if(this.startup==='lost'||(this.startup!=='ready'&&this.renderer.getContext().isContextLost()))return
    if(typeof this.startup==='function'&&this.startup())return
    const motion=this.state?.motion!==false
    const interacting=this.pilot.moving||this.moving
    if(!this.dirty&&!interacting&&(!motion||now-this.last<(this.slow?78:15.2)))return
    // 24/25/30 Hz displays and power-saving browser modes can deliver a very
    // regular slow clock. Reducing resolution cannot create more callbacks.
    const gap=now-this.last
    if(this.fpsStart&&Math.min(Math.abs(gap-1000/24),Math.abs(gap-40),Math.abs(gap-1000/30))<.9)this.pacedTicks++
    const dt=this.last?Math.min(.12,gap*.001):1/60
    this.last=now
    if(motion)this.t+=dt
    if(this.moving){
      const a=this.moving,k=Math.min(1,Math.max(0,(now-a.since)/a.ms)),f=k*k*(3-2*k)
      this.camera.position.lerpVectors(a.from,a.to,f)
      this.controls.target.lerpVectors(a.focus,a.target,f)
      this.camera.fov=T.MathUtils.lerp(a.z0,a.z1,f)
      this.camera.updateProjectionMatrix()
      if(k>=1)this.moving=undefined
    }
    const xray=this.scan.root.visible&&!this.examining
    this.scan.update(this.t,motion)
    if(this.examining){
      this.scan.root.visible=false
      if(this.runoff)this.runoff.root.visible=false
    }
    this.scene.background=xray?this.ink:null
    this.air.dome.visible=this.distant.visible=this.water.mesh.visible=!xray
    const show=!xray
    this.city.visible=this.quay.root.visible=this.cars.root.visible=this.walkers.root.visible=this.lamps.root.visible=this.district.root.visible=show
    this.water.fleet.value=show?1:0
    this.lines.root.visible=xray&&!this.state?.storm
    if(this.state?.storm)this.runoff?.update(this.t)
    if(motion&&this.cruise&&!this.moving)this.camera.position.sub(this.controls.target).applyAxisAngle(new T.Vector3(0,1,0),dt*.063).add(this.controls.target)
    this.camera.position.y=Math.max(this.camera.position.y,1.65)
    if(!this.pilot.active&&!this.rig.mode)this.controls.update()
    if(!this.moving&&this.cameraStyle==='street'&&!this.pilot.active){
      this.controls.enabled=false
      this.pilot.enable()
    }
    this.pilot.update(dt)
    // Aerial flights otherwise quantise asphalt, curbs and road paint to the
    // same depth. Keep the near plane short enough for eye-level inspection.
    const near=this.pilot.active?.18:T.MathUtils.clamp((this.camera.position.y-5)*.044,.21,20)
    if(Math.abs(this.camera.near-near)>.02){
      this.camera.near=near;this.camera.updateProjectionMatrix()
    }
    this.air.u.uClock.value=this.t
    this.air.range(this.camera.position.distanceTo(this.controls.target),!show)
    const moved=!!interacting||!!this.rig.mode||this.pilot.active||this.cameraChanged()||this.startup!=='ready'
    const updateLabels=this.dirty||moved||this.examining
    this.dirty=false
    if(show){
      const forecast=this.state?.storm?.surface?this.state.storm.analysis:this.leaks.analysis
      const eye=this.state?.dispatch?this.detail.priority:this.camera.position
      this.cars.update(this.t,forecast,eye)
      this.quay.update(this.t,this.air.u.uNight.value)
      this.walkers.update(this.t,forecast?this.cars.trafficPlan.crossing:undefined,eye)
      this.lamps.update(this.t);this.district.update(this.t)
    }
    this.walkers.illuminate(show&&this.rig.mode==='walk')
    if(show&&this.rig.mode){
      this.rig.sample(this.width<this.height,this.air.u.uRain.value>0,this.t)
      const k=1-Math.exp(-dt*(this.rig.mode==='bus'?12:7))
      this.controls.target.lerp(this.rig.aim,k)
      this.camera.position.lerp(this.rig.eye,k)
      this.camera.lookAt(this.controls.target)
      this.camera.updateMatrixWorld();this.revision++
    }
    this.lines.update(this.t)
    if(show&&this.air.surfaces.changed()){
      this.renderer.shadowMap.needsUpdate=true
      this.cube.invalidate()
    }
    if(this.startup==='new'){
      const pending=this.prepare()
      if(pending){
        this.startup=pending
        this.dirty=true
        this.last=0
        return
      }
    }
    if(show&&!this.slow)this.cube.update(this.renderer,this.scene)
    this.weather.reflect(this.renderer,this.scene,this.camera,show&&!this.slow&&this.wet>0,moved,this.quality)
    // Street reflections already sample the façades. At a low inland
    // close-up the harbour is below the quay, outside the camera frustum.
    const inland=this.state?.storm?.surface&&this.cameraStyle==='inspect'&&this.camera.position.y<17
    if(!xray&&!inland)this.water.reflect(this.renderer,this.scene,this.camera,show&&!this.slow,moved,this.quality*.51)
    if(this.final)this.final.render(this.renderer,this.scene,this.camera,this.air.u.uNight.value,show,xray)
    else this.renderer.render(this.scene,this.camera)
    if(this.examining&&this.lens){
      // Identical camera for both scenes, including off-axis projection on a phone.
      const surface=[this.air.dome,this.water.mesh,this.distant,this.city,this.quay.root,this.cars.root,this.walkers.root,this.lamps.root,this.district.root]
      for(const layer of surface)layer.visible=false
      this.scene.background=this.ink
      this.scan.root.visible=true
      this.lines.root.visible=!this.state?.storm
      if(this.runoff)this.runoff.root.visible=!!this.state?.storm
      const d=this.state!
      const index=d.reveal&&d.view==='compare'?d.state.result?.truth.site:d.selected
      const node=this.net.nodes[index!=null&&index>=0?index:5]
      this.coords.set(node.x,-node.depth*2+1.2,node.z).project(this.camera)
      const sweep=d.district?districtLens(d,this.camera,(this.holdAt||performance.now())-this.shotAt):undefined
      this.lens.draw(this.renderer,this.scene,this.camera,this.width,this.height,this.t,sweep?.anchor??this.coords,sweep?.enter,sweep?.widen)
      for(const layer of surface)layer.visible=true
      this.scene.background=null
      this.lines.root.visible=false
    }
    if(show&&this.state?.dispatch){
      this.detail.render(this.renderer,this.scene,this.camera,this.air,this.t,this.cars.trafficPlan,this.width,this.height,!!interacting||updateLabels,this.weather,!this.slow)
    }
    if(!this.rig.mode&&(interacting||this.glassRevision!==this.revision)){
      this.glassRevision=this.revision
      // Static kit controls cache the backdrop. Refresh it once at rest.
      window.clearTimeout(this.glassTimer)
      this.glassTimer=window.setTimeout(()=>{if(!this.disposed)window.dispatchEvent(new Event('resize'))},155)
    }
    if(updateLabels)this.project()
    if(this.startup!=='ready'){
      this.canvas.setAttribute('data-city-ready','')
      this.startup='ready'
    }
    if(!this.fpsStart)this.fpsStart=now
    else this.fps++
    if(now-this.fpsStart>1500){
      const value=1000*this.fps/(now-this.fpsStart)
      const paced=this.fps>=28&&this.pacedTicks/this.fps>=.94&&value>=22&&value<31
      this.onFrame(Math.round(value))
      if(this.canvas.hasAttribute('data-profile')){
        this.canvas.dispatchEvent(new CustomEvent('bbx-frame-rate',{detail:{frames:this.fps,ms:now-this.fpsStart,
          paced,quality:this.quality,w:this.canvas.width,h:this.canvas.height,renderCalls:this.renderer.info.render.calls,
          xray,traffic:{...this.cars.trafficPlan.stats},tyres:{...this.cars.tyreWater.stats},streak:this.lowFrames}}))
      }
      // React to a sustained miss, recover gradually after a quiet interval.
      // Do not mistake shader compilation or a paused scene for a slow GPU.
      if(motion&&!this.slow){
        this.lowFrames=value<33&&!paced?this.lowFrames+1:0
        this.steadyFrames=value>=48||paced?this.steadyFrames+1:0
        const floor=Math.min(1,Math.max(.53,.71/this.basePixel))
        const old=this.quality
        if(this.lowFrames>=2)this.quality=Math.max(floor,old*(value<24?.78:.89))
        else if(this.steadyFrames>=(paced?3:6))this.quality=Math.min(1,old*(paced?1.15:1.08))
        if(this.quality!==old){
          this.renderer.setPixelRatio(this.basePixel*this.quality)
          this.lowFrames=this.steadyFrames=0
          this.lastReflection=-1
        }
      }else this.lowFrames=this.steadyFrames=0
      this.fpsStart=now;this.fps=0;this.pacedTicks=0
    }
  }
  private prepare(){
    const r=this.renderer,gl=r.getContext()
    const extension=this.parallel
    if(!extension)return
    // Three's compile() normally visits hidden layers too. Supply a traversal
    // of the visible objects while retaining the real scene's lighting and fog.
    const visible=new T.Group()
    visible.traverse=visit=>this.scene.traverseVisible(visit)
    const compile=()=>r.compile(visible,this.camera,this.scene)
    if(this.final)this.final.compile(r,compile)
    else compile()
    // Use the view's frame loop so disposal also cancels readiness checks.
    const pending=r.info.programs?.slice()
    if(!pending?.length)return
    const until=performance.now()+8000
    return ()=>{
      if(performance.now()>=until)return false
      while(pending.length){
        const {program}=pending[pending.length-1]
        if(program&&!gl.getProgramParameter(program,extension.COMPLETION_STATUS_KHR))return true
        pending.pop()
      }
      return false
    }
  }
  private releaseGraphics(){
    this.detail.dispose();this.leaks.dispose();this.lens?.dispose();this.final?.dispose()
    this.cube.dispose();this.water.dispose();this.weather.dispose()
    cleanup(this.scene);this.sun.shadow.dispose()
  }
  dispose(){
    this.disposed=true
    this.canvas.removeAttribute('data-city-ready')
    this.canvas.removeEventListener('webglcontextlost',this.contextLost)
    this.canvas.removeEventListener('webglcontextrestored',this.contextRestored)
    document.removeEventListener('visibilitychange',this.visibility)
    window.clearTimeout(this.glassTimer)
    cancelAnimationFrame(this.frame);this.observer.disconnect()
    window.clearTimeout(this.relight)
    this.releaseGraphics();this.air.dispose()
    this.pilot.dispose();this.controls.dispose();this.renderer.dispose()
  }
}
