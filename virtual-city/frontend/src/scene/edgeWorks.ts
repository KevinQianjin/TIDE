import * as T from 'three'
import {Kit, generator, pick, type Point} from './kit'
import type {Climate} from './atmosphere'

// Mooring structures stay inside the charted fairways. Deck height is
// tied to the pavement, while the waterline is 2.04 m below that datum.
export function edgeWorks(k:Kit,air:Climate){
 const b=k.box.bind(k),cy=k.cyl.bind(k),rod=k.beam.bind(k),s=k.shape.bind(k)
 const stone='#adb3ac',steel='#59646a',timber='#a07952',ivory='#e9ebdc',black='#263744',orange='#cf6c3b'
 const rand=generator(6425)
 const stoneMap=air.surfaces.get('ridge')
 const riprap=new T.MeshLambertMaterial({map:stoneMap})
 riprap.onBeforeCompile=q=>{
    q.vertexShader='varying float tide;\n'+q.vertexShader.replace('#include <begin_vertex>',`
      #include <begin_vertex>
      tide=(instanceMatrix*vec4(position,1.)).y;
      vMapUv=uv*.63+fract(instanceMatrix[3].xz*.67);
    `)
    q.fragmentShader='varying float tide;\n'+q.fragmentShader.replace('#include <opaque_fragment>',`
      outgoingLight*=.61+.82*smoothstep(-2.02,-.55,tide);
      outgoingLight+=vec3(.018,.038,.041)*(1.-smoothstep(-2.07,-1.41,tide));
      #include <opaque_fragment>`)
 }
 k.material('riprap',riprap)
 const colors=['#d0d4d8','#c4bdaf','#fff4d8','#b0bfc6','#b7c3b5']
 for(const sign of [-1,1]){
   for(let i=-108;i<=108;i+=1.42){
     const reach=Math.sin(i*.095+.32*sign)+.72*Math.cos(i*.214)+.34*Math.sin(.083*i+3)
     const rows=1+Math.round(1.17+.58*reach)
     for(let j=0;j<rows;j++){
       const v=.96+rand()*.76
       const x=(154+.37*rand()+1.39*j)*sign
       const z=i+rand()*1.2
       s('rock',x,-1.1-.48*j,z,v*1.26,v*.71,v*1.1,pick(rand,colors),rand()*3,'riprap',rand()*.46,rand()*.55)
     }
   }
   if(sign===1)for(let i=-151;i<151;i+=1.8){
     for(let j=0;j<(i<-85||i>94?3:1);j++){
       const size=1+rand()*.87
       s('rock',i+rand(),-1.39-j*.4,-111-j*1.73-rand(),size*1.27,size*.86,size,pick(rand,colors),rand()*3,'riprap',rand(),rand())
     }
   }
   // Perimeter lights and marine handrails.
   for(let z=-105;z<105;z+=3.5){
     const x=sign*153.21
     cy(x,1.048,z,.053,.98,steel)
     for(const h of [.834,1.14,1.48])b(x,h,z+1.75,.063,.058,3.51,h>1.3?ivory:steel)
     if((z+105)%14===0){
       cy(x,1.54,z,.096,.127,'#ffdb8d',false,'lamps')
       cy(x,1.62,z,.107,.043,steel)
     }
   }
 }
 for(let i=0;i<89;i++){
   const x=-151.1+i*3.4
   if([12,58,-75,-111,-132].some(u=>Math.abs(u-x)<6.7)||x>72&&x<114)continue
   cy(x,1.08,110.51,.061,1.02,steel)
   for(const y of [.95,1.226,1.555])b(x+1.7,y,110.51,3.43,.056,.058,y>1.5?ivory:steel)
   if(i%4===0){
     b(x,1.56,110.51,.207,.15,.206,'#ffbe6a',0,'lamps')
     cy(x,-.57,111.45,.376,2.18,black)
     cy(x,.57,111.45,.448,.22,orange)
     cy(x,.725,111.45,.363,.129,'#ffcc81',false,'lamps')
   }
 }
 // Terraced ferry promenade and the smaller embarkation platform.
 const platform=(x:number,z:number,w:number,d:number)=>{
    b(x,-.158,z,w,.95,d,stone)
    b(x,.315,z,w-.19,.12,d-.18,'#bbb3a4',0,'walk')
    for(let a=-w/2+1;a<w/2;a+=3.9){
      cy(x+a,-1.15,z+d*.5-.72,.354,2.78,steel)
      b(x+a,-.479,z+d*.5,.354,1.61,.42,black)
      b(x+a,.386,z+d*.5,.359,.09,.44,ivory)
    }
    for(const side of [-1,1]){
      for(let t=0;t<d;t+=2.8)cy(x+side*(w*.5-.36),.886,z+d*.5-.36-t,.075,1.06,steel)
      b(x+side*(w*.5-.36),1.425,z,.092,.09,d,ivory)
      b(x+side*(w*.5-.36),.89,z,.056,.05,d,steel)
    }
    b(x,1.44,z+d*.5-.38,w-.68,.07,.07,ivory)
    b(x,.907,z+d*.5-.38,w-.68,.064,.064,steel)
    for(let a=-w/2+.5;a<w/2;a+=2.6)cy(x+a,.896,z+d*.5-.38,.049,1.08,steel)
 }
 platform(91,116,37,11.6)
 platform(-141,116,9.1,11.9)
 // Doubly-curved fabric roofs, each corner attached to an actual mast.
 const geo=new T.PlaneGeometry(1,1,16,12).rotateX(-Math.PI/2)
 const pt=geo.getAttribute('position')
 for(let i=0;i<pt.count;i++){
    const x=pt.getX(i),z=pt.getZ(i)
    pt.setXYZ(i,x*(1-.22*(1-4*z*z)),4*x*z*.83+(x*x+z*z-.5)*.85,z*(1-.21*(1-4*x*x)))
 }
 geo.computeVertexNormals()
 const material=new T.MeshPhongMaterial({color:'#f2eee0',side:T.DoubleSide,emissive:0x130e07,shininess:22})
 const roofs=new T.InstancedMesh(geo,material,4)
 roofs.receiveShadow=roofs.castShadow=true
 const transform=new T.Matrix4()
 for(let i=0;i<4;i++){
   const x=i<3?79.65+i*11.2:-141,z=116.35,w=i<3?10.4:7.12,d=8.27,side=i%2?1:-1
   const y=4.916
   transform.makeRotationY(side<0?Math.PI*.5:0).scale(new T.Vector3(side<0?d:w,1.565,side<0?w:d)).setPosition(x,y,z)
   roofs.setMatrixAt(i,transform)
   for(const a of [-1,1])for(const e of [-1,1]){
      const corner:Point=[x+a*w*.5,y+1.299*a*e*side,z+e*d*.5]
      const post:Point=[corner[0]+a*.21,corner[1]+.24,corner[2]]
      rod([corner[0]-.008*a,.38,corner[2]],post,.083,steel)
      rod(post,corner,.025,black)
      cy(post[0],post[1],post[2],.105,.132,'#ffce8b',false,'lamps')
      b(x+2.17*a,.834,z+2.83*e,2.57,.153,.632,timber)
      for(const off of [-.938,.938])b(x+2.17*a+off,.596,z+2.83*e,.134,.443,.47,steel)
   }
   b(x,3.74,z,3.2,.087,.137,'#ffe2ac',0,'lamps')
   for(const delta of [-1,1])cy(x+delta*1.46,4.07,z,.024,.671,steel)
 }
 roofs.name='Tensioned canvas · south landing'
 k.root.add(roofs)
 // Loading platform, mooring bollards and striped fenders beneath the crane.
 b(135,.005,115,19,.682,8.56,'#827d72')
 for(let x=126.6;x<144.6;x+=3.02){
    cy(x,-1,118.82,.44,2.51,'#50545a')
    b(x,-.24,119.25,.65,1.83,.45,black)
    cy(x,.588,118.3,.206,.493,orange)
    cy(x,.88,118.3,.263,.162,'#f6ad41')
    for(let q=0;q<2;q++)b(x+.79*q,.152,119.32,.78,.278,.13,q?'#f3b33f':'#18232e')
 }
 for(let j=0;j<2;j++){
    const x=128.54+j*12.98
    b(x,.458,114.39,2.47,.119,6.36,steel)
    b(x,1.74,114.4,2.44,2.55,6.12,j?'#277476':'#993c29')
    for(let p=-4;p<=4;p++)b(x+p*.246,1.74,117.48,.114,2.48,.09,'#697574')
    for(const v of [-1,1])for(let p=-9;p<=9;p++)
      b(x+v*1.242,1.74,114.398+p*.31,.089,2.46,.103,j?'#235357':'#63362e')
 }
}