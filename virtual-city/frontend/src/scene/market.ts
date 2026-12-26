import * as T from 'three'
import {Kit,paint,generator,pick} from './kit'
import {xs,zs} from './road'
import type {Climate} from './atmosphere'

// Hand-laid arcade on the east face of the market sheds. Signs and the local
// line map are drawn to canvas once, in both languages, with no asset requests.
export function streetFixtures(k:Kit,air:Climate){
 const b=k.box.bind(k),cy=k.cyl.bind(k),rod=k.beam.bind(k),s=k.shape.bind(k)
 const rng=generator(8854)
 const ink='#233a49',ivory='#f4e6cc',copper='#a95c36',grey='#b6b6a8'
 const sign=(name:string,w:number,h:number,draw:(c:CanvasRenderingContext2D)=>void)=>{
   const m=new T.MeshBasicMaterial({map:paint(w,h,draw)})
   m.customProgramCacheKey=()=>'enamel street signs'
   m.onBeforeCompile=shader=>{
     shader.uniforms.night=air.u.uNight
     shader.fragmentShader='uniform float night;\n'+shader.fragmentShader.replace('#include <opaque_fragment>','outgoingLight*=.93+night*.74;\n#include <opaque_fragment>')
   }
   k.material(name,m)
 }
 sign('marketStrip',384,1024,c=>{
   c.fillStyle='#103b43';c.fillRect(0,0,384,1024)
   c.strokeStyle='#ebc177';c.lineWidth=8;c.strokeRect(20,20,344,984)
   c.fillStyle='#70e0cd';c.textAlign='center'
   c.font='bold 67px Arial';c.fillText('03',192,129)
   c.font='bold 169px "Microsoft JhengHei",sans-serif';c.fillStyle=ivory
   Array.from('海隅街市').forEach((text,i)=>c.fillText(text,192,329+i*182))
   c.fillStyle='#ebc177';c.font='bold 50px Arial';c.fillText('MARKET',192,967)
 })
 for(let i=0;i<3;i++){
   const z=36.47+i*5.5
   const colour=['#226766','#b54c33','#35623d'][i]
   // Recessed display, folded striped awning and the raised shutters.
   b(-48.96,2.60,z,5.3,4.18,.148,'#ffffff',Math.PI/2,'shop'+[2,0,6][i])
   b(-48.89,2.47,z-2.692,.237,4.35,.149,ink)
   for(let j=0;j<7;j++)b(-48.849,4.79+j*.128,z,.14,.069,5.38,j%2?grey:ink)
   for(let j=0;j<18;j++){
     const p=z-2.55+.30*j,shade=j%2?ivory:colour
     s('cube',-47.888,3.59,p,2.08,.075,.301,shade,0,'std',0,-.209)
     b(-46.88,3.277,p,.054,.217,.298,shade)
   }
   for(const u of [-1,1]){
     rod([-48.96,3.03,z+u*2.57],[-46.86,3.382,z+u*2.57],.036,ink)
     b(-47.96,3.46,z+u*1.41,.061,.048,1.87,'#ffd898',0,'lamps')
   }
   for(let n=0;n<4;n++){
     const a=z-1.84+n*1.23
     const inside=pick(rng,['#ffb822','#c04532','#77a448','#e7ad57','#a93723'])
     b(-47.94,.84,a,1.15,.912,1.17,'#644636')
     for(let j=0;j<6;j++)b(-47.335,.519+j*.136,a,.061,.114,1.19,j%2?'#b58055':'#bf8350')
     for(const d of [-1,1]){
       b(-47.94,1.404,a+d*.556,1.16,.237,.059,copper)
       b(-47.94+d*.56,1.404,a,.06,.23,1.09,copper)
     }
     for(let u=-2;u<=2;u++)for(let v=-2;v<=2;v++){
       s('hedge',-47.94+.20*u,1.446+rng()*.114,a+.2*v,.111,.119,.112,inside,rng())
     }
     b(-47.29,1.357,a,.05,.162,.268,ivory)
   }
 }
 b(-48.13,4.81,48.94,1.82,.091,.106,ink)
 b(-48.13,6.8,48.94,1.82,.091,.106,ink)
 b(-47.25,5.66,48.94,1.04,2.91,.28,'#ffffff',0,'marketStrip')
 sign('busStop',768,1024,c=>{
   c.fillStyle='#edede3';c.fillRect(0,0,768,1024);c.fillStyle='#0a5d63';c.fillRect(0,0,768,181)
   c.fillStyle=ivory;c.font='800 105px Arial';c.fillText('18X',52,124)
   c.font='bold 68px "Microsoft JhengHei",sans-serif';c.fillText('海濱公園',307,90)
   c.font='bold 34px Arial';c.fillText('WATERFRONT PARK',313,141)
   c.fillStyle='#10787a';c.fillRect(113,268,14,590)
   const route=['北門  North Gate','街市  Market','海濱公園  Waterfront Park','海堤  Sea Wall','海隅碼頭  Victoria Pier']
   route.forEach((line,i)=>{
     c.beginPath();c.arc(120,268+i*146,26,0,Math.PI*2)
     c.fillStyle=i===2?'#e75538':'#145169';c.fill();c.fillStyle='#153848'
     c.font='bold 35px "Microsoft JhengHei",sans-serif';c.fillText(line,184,282+i*146,530)
     c.fillStyle='#a7b8b4';c.fillRect(182,309+i*146,495,3)
   })
   c.fillStyle='#095765';c.fillRect(0,949,768,90);c.fillStyle='white'
   c.font='bold 26px Arial';c.fillText('VICTORIA REACH     /     WATERFRONT      •      PIER 03',35,995)
 })
 const shelter=(x:number,z:number,d:number)=>{
   const pivot=(a:number)=>x+d*a
   for(const v of [-1,1]){
     cy(pivot(1.44),1.741,z+v*3,.078,2.79,ink)
     cy(pivot(-.86),1.741,z+v*3,.058,2.79,ink)
     b(pivot(1.4),1.6,z+v*2.94,.094,2.31,.086,copper)
     b(pivot(1.32),.655,z+v*1.26,.548,.58,.242,ink)
   }
   b(x,3.143,z,3.37,.17,6.83,'#d7e1dc')
   b(pivot(-1.656),3.06,z,.154,.362,6.84,'#1c7168')
   b(pivot(-1.75),2.889,z,.08,.06,6.72,'#ffd3a3',0,'lamps')
   b(pivot(1.466),1.482,z,.096,2.195,5.945,'#375665',0,'glazed')
   b(pivot(1.392),1.8,z+.45,2.88,1.14,.04,'#ffffff',-d*Math.PI/2,'shop11')
   b(pivot(-.778),1.852,z+d*2.43,.93,1.237,.089,'#ffffff',-d*Math.PI/2,'busStop')
   cy(pivot(-.778),1.268,z+d*2.43,.04,1.73,ink)
   for(let i=0;i<4;i++)b(pivot(.71+.153*i),.97,z,.142,.067,3.95,'#ba7f4a')
   k.sign(pivot(-1.756),3.06,z,5.35,.35,'18X     WATERFRONT PARK   /   PIER 03','#155857',ivory,-d*Math.PI/2)
 }
 shelter(-24.44,36,1)
 // Drainage grates, manhole spokes and narrow safety lines across the district.
 for(const x of xs)for(const z of zs){
    cy(x,.161,z,.676,.006,'#52616a',true)
    cy(x,.165,z,.606,.007,'#2c3942',true)
    for(let i=-4;i<=4;i++)b(x,.169,z+i*.12,1.19*Math.sqrt(1-(i*.192)**2),.007,.042,'#6b767b')
    for(const j of [-1,1])b(x+j*.328,.172,z,.038,.007,1.026,'#849195')
    for(const j of [-1,1]){
      const xx=x+6.28*j,zz=z+12.95*j
      b(xx,.150,zz,.54,.011,.94,'#203442')
      for(let i=-4;i<=4;i++)b(xx,.159,zz+i*.102,.55,.01,.038,'#72808a')
    }
 }
}
