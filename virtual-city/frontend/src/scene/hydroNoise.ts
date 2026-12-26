import * as T from 'three'

// Periodic, fully mipmapped turbulence for broken water surfaces, mist and
// fine cellular foam. All octaves line up at the wrap to avoid moving seams.
export function turbulence(){
 const side=256, image=new Uint8Array(side*side*4)
 let seed=18533
 const rnd=()=>{seed=Math.imul(seed,1664525)+1013904223>>>0;return seed/4294967296}
 const mix=(a:number,b:number,t:number)=>a+(b-a)*t
 const fade=(u:number)=>u*u*(3-2*u)
 const layer=(size:number)=>{
    const mask=size-1,a=Float32Array.from({length:size*size},rnd)
    return (u:number,v:number)=>{
       const x=u*size,y=v*size,i=Math.floor(x),j=Math.floor(y)
       const m=i&mask,n=(i+1)&mask,p=(j&mask)*size,q=((j+1)&mask)*size
       const t=fade(x-i)
       return mix(mix(a[p+m],a[p+n],t),mix(a[q+m],a[q+n],t),fade(y-j))
    }
 }
 const octave=[4,8,16,32,64,128,256].map(layer)
 const turbulence=(u:number,v:number)=>{
   let sum=0,k=.389
   for(const noise of octave){
     sum+=k*noise(u,v)
     k*=.625
   }
   return sum
 }
 const cx=Float32Array.from({length:256},rnd),cy=Float32Array.from({length:256},rnd)
 for(let y=0,j=0;y<side;y++)for(let x=0;x<side;x++){
   const u=x/side,v=y/side
   const a=turbulence(u,v),b=turbulence(v-.17,1-u)
   const px=u*16+.43*a,py=v*16+.38*b
   let d=5,e=5
   for(let iy=Math.floor(py)-1;iy<=Math.floor(py)+1;iy++){
     for(let ix=Math.floor(px)-1;ix<=Math.floor(px)+1;ix++){
       const i=(ix&15)+16*(iy&15),dx=px-ix-cx[i],dy=py-iy-cy[i]
       const r=dx*dx+dy*dy
       if(r<d){e=d;d=r}
       else if(r<e)e=r
     }
   }
   image[j++]=255*a
   image[j++]=255*b
   image[j++]=Math.round(255*(1-Math.min(1,Math.sqrt(e)-Math.sqrt(d))))
   image[j++]=Math.round(255*(1-Math.min(1,Math.sqrt(d))))
 }
 const map=new T.DataTexture(image,side,side,T.RGBAFormat)
 map.name='Periodic density, wind shear, foam border, cell interior'
 map.wrapS=map.wrapT=T.RepeatWrapping
 map.minFilter=T.LinearMipmapLinearFilter;map.magFilter=T.LinearFilter
 map.generateMipmaps=true;map.needsUpdate=true
 return map
}
