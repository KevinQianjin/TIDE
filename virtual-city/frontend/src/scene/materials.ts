import * as T from 'three'

// Materials ship with the local build. Original photo textures from Poly Haven
// (CC0, https://polyhaven.com/license), identified by their asset basenames.
// The botanical, architectural and interior atlases were generated for this city via Neon.
type Surface=keyof typeof files
const files={
 asphalt:'asphalt_02_diff_2k',normal:'asphalt_02_nor_gl_2k',rough:'asphalt_02_rough_1k',
 fine:'asphalt_01_diff_1k',paving:'concrete_pavers_diff_1k',pavers:'concrete_pavers_nor_gl_1k',
 cement:'concrete_wall_004_diff_1k',aggregate:'concrete_wall_004_nor_gl_1k',
 grass:'leafy_grass_diff_1k',bark:'bark_brown_01_diff_1k',ridge:'aerial_rocks_02_diff_1k',
 foliage:'banyan',rooms:'windows',shop:'shops',palm:'fanpalm',housing:'housing',office:'office',trees:'trees'
}
const linear=new Set<Surface>(['normal','rough','pavers','aggregate'])
function cutout(source:HTMLImageElement){
 // Convert the chroma key once, before generating mipmaps for both the
 // main and depth passes. Preserve a green border around distant leaves.
 const canvas=document.createElement('canvas')
 canvas.width=source.naturalWidth;canvas.height=source.naturalHeight
 const ctx=canvas.getContext('2d')!
 ctx.drawImage(source,0,0)
 const bitmap=ctx.getImageData(0,0,canvas.width,canvas.height)
 const rgb=bitmap.data
 for(let i=0;i<rgb.length;i+=4){
   const r=rgb[i],g=rgb[i+1],b=rgb[i+2]
   const key=Math.min(r,b)-g
   if(key<4)continue
   const a=T.MathUtils.smoothstep(key,4,110)
   rgb[i+3]=Math.round(255*(1-a))
   rgb[i]=Math.min(r,g+9)*(1-a)+75*a
   rgb[i+1]=g*(1-a)+101*a
   rgb[i+2]=Math.min(b,g*.91)*(1-a)+43*a
 }
 ctx.putImageData(bitmap,0,0)
 return canvas
}
export function surfaceLibrary(){
 const textures=new Map<Surface,T.Texture>()
 let disposed=false,pending=0,dirty=false
 function get(name:Surface){
   const ready=textures.get(name)
   if(ready)return ready
   const tex=new T.Texture()
   textures.set(name,tex)
   if(typeof document==='undefined')return tex
   tex.name=files[name]
   tex.wrapS=tex.wrapT=T.RepeatWrapping
   tex.anisotropy=4
   tex.colorSpace=linear.has(name)?T.NoColorSpace:T.SRGBColorSpace
   const seed=document.createElement('canvas')
   seed.width=seed.height=2
   const ctx=seed.getContext('2d')!
   const alpha=name==='foliage'||name==='palm'||name==='trees'
   if(!alpha){
     ctx.fillStyle=linear.has(name)?'#8080ff':name==='asphalt'||name==='fine'?'#595654':'#827e77'
     ctx.fillRect(0,0,2,2)
   }
   tex.image=seed;tex.needsUpdate=true
   const bitmap=new Image()
   bitmap.decoding='async';pending++
   bitmap.onload=()=>{
     if(disposed)return
     // The placeholder can already be resident on the GPU. Reallocate
     // storage before switching to the full source resolution.
     tex.dispose()
     tex.image=alpha?cutout(bitmap):bitmap
     tex.needsUpdate=true
     pending--;dirty=true
   }
   bitmap.onerror=()=>{pending--;console.error('Missing local surface '+files[name])}
   bitmap.src='/static/surface/'+files[name]+'.jpg'
   return tex
 }
 function changed(){
   if(!pending&&dirty){dirty=false;return true}
   return false
 }
 // A GPU reset releases uploads but must not cancel pending local images.
 function release(){for(const t of textures.values())t.dispose()}
 return {get,changed,release,dispose(){disposed=true;release();textures.clear()}}
}
