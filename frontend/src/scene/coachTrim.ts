import * as T from 'three'
import {paint} from './kit'
import type {Climate} from './atmosphere'

// Rounded beltline sections, with a receding rear screen on the saloon and
// tall rear glass on the estate. Roof, pillars and glass use the same sill.
export function cabin(wagon:boolean,roof:boolean){
 const pos:number[]=[],indices:number[]=[],uv:number[]=[]
 const cells=7,n=(cells+1)*4
 const rear=wagon?-.427:-.307,front=.205
 const rows=roof?[.884,.936,.976,1.,1.036,1.065,1.078]:[0,.15,.32,.55,.71,.824,.908,.951]
 for(const [i,t] of rows.entries()){
   const f=Math.min(1,t)
   const crown=roof?T.MathUtils.smoothstep(t,.943,1.08):0
   const a=rear*f-.496*(1.-f)-.028*Math.sin(f*3.142)
   const b=front*f+.49*(1.-f)+.032*Math.sin(f*3.142)
   const centre=(a+b)*.5
   const rx=(b-a)*.5*(1.-crown*.28)
   const rz=(.50-.093*f+.018*Math.sin(f*3.142))*(1.-crown*.71)
   const trim=roof?.010:0
   for(let k=0;k<4;k++)for(let j=0;j<=cells;j++){
     const x=k===0||k===3?1:-1,z=k<2?1:-1
     const theta=Math.PI*.5*(k+j/cells)
     const dx=rx*(.149+.19*crown),dz=rz*(.275+crown*.24)
     const px=centre+(rx-dx+trim*.61)*x+Math.cos(theta)*dx
     const pz=(rz-dz+trim)*z+Math.sin(theta)*dz
     pos.push(px,t-.5,pz)
     uv.push(.5+px,.5+pz)
     if(i>0){
       const l=k*(cells+1)+j,lower=(i-1)*n+l,next=(i-1)*n+(l+1)%n
       indices.push(lower,lower+n,next,next,lower+n,next+n)
     }
   }
 }
 const last=n*(rows.length-1)
 const d=pos.length/3
 pos.push((front+rear)/2,roof?.602:.466,0);uv.push(.5,.5)
 for(let i=0;i<n;i++)indices.push(last+i,d,last+(i+1)%n)
 const geo=new T.BufferGeometry()
 geo.setAttribute('position',new T.Float32BufferAttribute(pos,3))
 geo.setAttribute('uv',new T.Float32BufferAttribute(uv,2))
 geo.setIndex(indices);geo.computeVertexNormals()
 return geo
}

export function fleetPlates(actors:{bus:boolean;matrix:T.Matrix4}[],root:T.Group,air:Climate,plane:T.Plane){
 if(typeof document==='undefined')return ()=>{}
 const atlas=paint(2048,2048,g=>{
   const letters=['VW','BB','RK','HK','YS','MJ','PV','KC','KA','HB','VR','KF','TK','AS']
   for(let k=0;k<192;k++){
     const row=k%96,x=(k%8)*256,y=Math.floor(k/8)*85
     const back=k>=96
     g.fillStyle=back?'#edba37':'#e9eadf';g.fillRect(x,y,256,85)
     g.fillStyle='#252c32';g.font='700 61px Arial';g.textBaseline='middle';g.textAlign='center'
     g.fillText(letters[row%letters.length]+' '+(1037+(row*367+731)%8703),x+128,y+44,234)
     g.fillStyle='#99907a';g.fillRect(x+6,y+40,5,5);g.fillRect(x+245,y+40,5,5)
   }
 })
 const material=new T.MeshLambertMaterial({map:atlas,clippingPlanes:[plane]})
 material.onBeforeCompile=s=>{
   Object.assign(s.uniforms,air.u)
   s.vertexShader=s.vertexShader.replace('#include <uv_vertex>',`
      #include <uv_vertex>
      float plateId=floor(float(gl_InstanceID)*.5)+96.*mod(float(gl_InstanceID),2.);
      vMapUv.x=(mod(plateId,8.)+.02+.96*uv.x)/8.;
      vMapUv.y=1.-(floor(plateId/8.)+.947-uv.y*.89)*85./2048.;
   `)
   s.fragmentShader='uniform float uNight;\n'+s.fragmentShader.replace('#include <opaque_fragment>',`
     outgoingLight+=diffuseColor.rgb*(.14+.41*uNight);
     #include <opaque_fragment>`)
 }
 const mesh=new T.InstancedMesh(new T.PlaneGeometry(.509,.145),material,actors.length*2)
 mesh.name='Fleet registration';mesh.frustumCulled=false;mesh.receiveShadow=true
 mesh.instanceMatrix.setUsage(T.DynamicDrawUsage)
 const matrix=new T.Matrix4(),basis=[false,true].map(bus=>[1,-1].map(s=>new T.Matrix4().makeRotationY(s*Math.PI/2).setPosition(s*(bus?5.579:2.318),.64,0)))
 root.add(mesh)
 return ()=>{
    for(let i=0;i<actors.length;i++){
       const a=actors[i]
       for(let k=0;k<2;k++)mesh.setMatrixAt(i*2+k,matrix.multiplyMatrices(a.matrix,basis[a.bus?1:0][k]))
    }
    mesh.instanceMatrix.needsUpdate=true
 }
}
