import * as T from 'three'
import type {Climate} from './atmosphere'
import {glazing,type Reflections} from './surfaces'

export type Point = [number,number,number]
type Shape = 'cube'|'cylinder'|'tank'|'ball'|'rock'|'hedge'|'tip'|'glass'|'tri'|'quarter'|'leaf'|'sprig'|'bole'|'palm'
const geo:Record<Shape,()=>T.BufferGeometry>={
  palm:()=>{
    const g=new T.PlaneGeometry(1,1,10,4)
    const p=g.getAttribute('position')
    for(let i=0;i<p.count;i++){
      const u=p.getX(i)+.44,v=p.getY(i)
      p.setXYZ(i,u,1.34*u*(.81-u)-.53*v*v+.14*v*u,v)
    }
    g.computeVertexNormals();return g
  },
  sprig:()=>{
    const g=new T.PlaneGeometry(1,1,2,2),v=g.getAttribute('position')
    for(let i=0;i<v.count;i++){
      const x=v.getX(i),y=v.getY(i)+.5
      v.setZ(i,y*y*.21-x*x*.31+y*x*.19)
    }
    g.computeVertexNormals();return g
  },
  bole:()=>new T.CylinderGeometry(.74,1.14,1,8,1,true),
  leaf:()=>new T.PlaneGeometry(1,1),cube:()=>new T.BoxGeometry(), cylinder:()=>new T.CylinderGeometry(1,1,1,10),tank:()=>new T.CylinderGeometry(1,1,1,36),
  ball:()=>new T.SphereGeometry(1,12,8), rock:()=>new T.DodecahedronGeometry(1,0),hedge:()=>new T.IcosahedronGeometry(1,1),
  tip:()=>new T.ConeGeometry(1,1,10),glass:()=>new T.BoxGeometry(),tri:()=>new T.ConeGeometry(1,1,4),
  quarter:()=>new T.TorusGeometry(1,.09,6,32,Math.PI)
}
const vec=(p:Point)=>new T.Vector3(...p)
export const YAXIS=new T.Vector3(0,1,0)
export const mix=(a:number,b:number,t:number)=>a+(b-a)*t
export function generator(seed=13){
  return ()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296}
}
export const pick=<U,>(rng:()=>number,items:U[])=>items[Math.floor(rng()*items.length)]
export function paint(w:number,h:number,cb:(c:CanvasRenderingContext2D)=>void){
  const el=document.createElement('canvas');el.width=w;el.height=h
  const c=el.getContext('2d')!;cb(c)
  const tex=new T.CanvasTexture(el)
  tex.colorSpace=T.SRGBColorSpace;tex.anisotropy=4
  return tex
}
type Part={m:T.Matrix4;c:T.Color}
export class Kit{
  private piles=new Map<string,Part[]>()
  private materials=new Map<string,T.Material>()
  readonly root=new T.Group()
  constructor(private plane?:T.Plane,private shadow=true){}
  private put(shape:Shape,c:string|number,m:T.Matrix4,family:string){
    const key=shape+':'+family
    let parts=this.piles.get(key)
    if(!parts){parts=[];this.piles.set(key,parts)}
    parts.push({m,c:new T.Color(c)})
  }
  shape(shape:Shape,x:number,y:number,z:number,w:number,h:number,d:number,color:string|number,yaw=0,material='std',pitch=0,roll=0){
    const m=new T.Matrix4().makeRotationFromEuler(new T.Euler(pitch,yaw,roll,'YXZ'))
    m.scale(new T.Vector3(w,h,d)).setPosition(x,y,z)
    this.put(shape,color,m,material)
  }
  box(x:number,y:number,z:number,w:number,h:number,d:number,color:string|number,yaw=0,material='std'){
    this.shape('cube',x,y,z,w,h,d,color,yaw,material)
  }
  cyl(x:number,y:number,z:number,r:number,h:number,color:string|number,round=false,material='std'){
    this.shape(round?'tank':'cylinder',x,y,z,r,h,r,color,0,material)
  }
  beam(a:Point,b:Point,r:number,color:string|number,material='std',square=false){
    const dir=vec(b).sub(vec(a))
    const length=dir.length()
    if(length<1e-6)return
    const m=new T.Matrix4().compose(vec(a).add(vec(b)).multiplyScalar(.5),new T.Quaternion().setFromUnitVectors(YAXIS,dir.normalize()),new T.Vector3(r,length,r))
    this.put(square?'cube':material==='bark'?'bole':'cylinder',color,m,material)
  }
  material(key:string,m:T.Material){
    if(this.plane){m.clippingPlanes=[this.plane];m.clipShadows=true}
    this.materials.set(key,m)
    return m
  }
  sign(x:number,y:number,z:number,w:number,h:number,text:string,back:string,ink:string,turn=0){
    const tex=paint(512,128,c=>{
      c.fillStyle=back;c.fillRect(0,0,512,128)
      c.fillStyle=ink;c.font='700 76px Arial';c.textAlign='center';c.textBaseline='middle'
      c.fillText(text,256,65,465)
    })
    const mat=new T.MeshBasicMaterial({map:tex,side:T.DoubleSide})
    if(this.plane)mat.clippingPlanes=[this.plane]
    const mesh=new T.Mesh(new T.PlaneGeometry(w,h),mat)
    mesh.position.set(x,y,z);mesh.rotation.y=turn
    this.root.add(mesh)
  }
  finish(){
    if(!this.materials.has('std'))this.material('std',new T.MeshLambertMaterial())
    if(!this.materials.has('flat'))this.material('flat',new T.MeshBasicMaterial())
    if(!this.materials.has('glazed'))this.material('glazed',new T.MeshPhongMaterial({specular:0xb0e4ff,shininess:35}))
    for(const [key,parts] of this.piles){
      const [s,material]=key.split(':')
      const g=geo[s as Shape]()
      const instance=new T.InstancedMesh(g,this.materials.get(material),parts.length)
      for(let i=0;i<parts.length;i++){
        instance.setMatrixAt(i,parts[i].m)
        instance.setColorAt(i,parts[i].c)
      }
      instance.name=key;instance.receiveShadow=material!=='flat'
      instance.castShadow=this.shadow&&material!=='flat'&&material!=='paint'&&material!=='tarmac'&&material!=='rootshadow'&&material!=='lamps'
      instance.computeBoundingSphere()
      this.root.add(instance)
    }
    this.piles.clear()
    return this.root
  }
}

// Local façades are generated once and reused in all instances of a style.
export function facade(kit:Kit,key:string,nx:number,ny:number,kind:'wall'|'office'|'hotel',seed:number,air:Climate,cube:Reflections){
  const rnd=generator(seed)
  const tex=paint(512,1024,c=>{
    const w=512/nx,h=1024/ny
    c.fillStyle=kind==='office'?'#3d647c':kind==='hotel'?'#e6e1d6':'#d0dbde'
    c.fillRect(0,0,512,1024)
    for(let j=0;j<ny;j++){
      for(let i=0;i<nx;i++){
        const x=i*w,y=j*h
        const sky=c.createLinearGradient(0,y,0,y+h)
        const top=kind==='office'?['#82abbc','#6296a8','#aed1d7','#88a8b8']:['#588397','#426785','#87afb7','#708799']
        const lit=rnd()<.068
        sky.addColorStop(0,lit?'#f9eacf':pick(rnd,top))
        sky.addColorStop(1,lit?'#edb989':pick(rnd,['#1e4759','#2b546a','#2b435a','#46748c']))
        if(kind==='office'){
          c.fillStyle=sky;c.fillRect(x+1,y+2,w-2,h-4)
          c.fillStyle='rgba(236,253,252,.72)';c.fillRect(x,y,2.5,h);c.fillRect(x,y,w,2)
          if((j+1)%5===0){c.fillStyle='#a0b7bc';c.fillRect(x,y+h*.80,w,h*.18)}
        }else{
          c.fillStyle='#3d5765';c.fillRect(x+w*.115,y+h*.12,w*.79,h*.64)
          c.fillStyle=sky;c.fillRect(x+w*.14,y+h*.18,w*.75,h*.58)
          c.fillStyle='#b3c5c7';c.fillRect(x+w*.48,y+h*.15,w*.035,h*.6)
          c.fillStyle='#f6f4e8';c.fillRect(x+w*.09,y+h*.75,w*.84,h*.05)
          if(kind==='hotel'){
            c.fillStyle='rgba(47,57,67,.52)';c.fillRect(x,y+h*.79,w,h*.15)
            c.fillStyle='#f8f6eb';c.fillRect(x,y+h*.68,w,h*.105)
          }
        }
      }
    }
    const shade=c.createLinearGradient(0,0,0,1024)
    shade.addColorStop(0,'rgba(255,255,255,.09)');shade.addColorStop(.75,'rgba(18,39,46,.04)');shade.addColorStop(1,'rgba(12,32,42,.32)')
    c.fillStyle=shade;c.fillRect(0,0,512,1024)
  })
  const mat=new T.MeshPhongMaterial({map:tex,shininess:kind==='office'?45:12,specular:kind==='office'?0x789098:0x222222})
  glazing(mat,air,cube,nx,ny,kind==='office')
  kit.material(key,mat)
}

export function cleanup(scene:T.Object3D){
  const materials=new Set<T.Material>()
  const textures=new Set<T.Texture>()
  scene.traverse(o=>{
    const m=o as T.Mesh
    if(m.geometry)m.geometry.dispose()
    if((o as T.InstancedMesh).isInstancedMesh)(o as T.InstancedMesh).dispose()
    if(m.material) for(const mat of (Array.isArray(m.material)?m.material:[m.material])){
      if(!materials.has(mat)){
        materials.add(mat)
        for(const v of Object.values(mat)) if(v instanceof T.Texture)textures.add(v)
      }
    }
  })
  materials.forEach(m=>m.dispose())
  textures.forEach(t=>t.dispose())
}
