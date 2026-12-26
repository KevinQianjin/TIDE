import * as T from 'three'
import {edgeWorks} from './edgeWorks'
import {streetFixtures} from './market'
import {architecture} from './architecture'
import {landscaping,promenade} from './trees'
import {streetMaterials,type Reflections} from './surfaces'
import type {Climate} from './atmosphere'
import { Kit, facade, generator, pick, paint, type Point } from './kit'

import {xs,zs,paving,apron,radius,signalOffset} from './road'
export {xs,zs} from './road'
const cream='#f3eee3', stone='#dedfd6', curb='#b7c5c2', iron='#465768',copper='#bf7350',glass='#52869c'
const avenue='#59636b'
const green=['#3c855f','#4f8c53','#789d4c','#5d9b59','#8aac60','#468061','#72a262']
export function buildBlocks(plane:T.Plane,air:Climate,cube:Reflections){
  const k=new Kit(plane)
  const b=k.box.bind(k), s=k.shape.bind(k), cy=k.cyl.bind(k), rod=k.beam.bind(k)
  const random=generator(378)
  facade(k,'civic',5,5,'wall',23,air,cube)
  facade(k,'apart',6,9,'hotel',318,air,cube)
  facade(k,'tall',8,18,'wall',364,air,cube)
  facade(k,'slab',10,26,'office',481,air,cube)
  facade(k,'hall',10,6,'office',3224,air,cube)
  streetMaterials(k,air)
  const lines=(x:number,z:number,w:number,d:number,hue:string,y=.147)=>b(x,y,z,w,.003,d,hue,0,'paint')
  const top=.38
  // Survey datum, four-sided quay, stepped coping stones.
  b(0,-1.36,0,308,2.60,222,'#869694')
  b(0,-.04,0,307,.23,221,'#dbd9cc')
  b(0,.085,0,304,.12,217,avenue,0,'tarmac')
  for(let e of [-1,1]){
    b(0,.24,e*107,307,.28,7.8,stone)
    b(e*150,.235,0,6,.27,207,stone)
    b(0,.48,e*110.6,307,.28,.5,curb)
    b(e*153.3,.48,0,.5,.28,221,curb)
    for(let x=-151;x<=151;x+=4.5){
      b(x,-.78,e*111.1,4.32,1.3,.45,pick(random,['#929d9b','#a6aead','#8e9b9c']))
      if(Math.abs(x)%18<5)b(x,-.2,e*111.45,1.4,.85,.5,'#354654')
    }
    for(let z=-108;z<108;z+=4.5)b(e*154,-.75,z,.5,1.4,4.26,curb)
  }
  const details=architecture(k,air,cube)
  const vegetation=landscaping(k,air)
  const tree=(x:number,z:number,r=2,y=top)=>vegetation(x,z,r,y)
  const block=(x:number,z:number,w:number,d:number)=>{
    b(x,.24,z,w,.26,d,'#d1d4cf')
    b(x,.352,z,w-.65,.07,d-.65,'#e3ded2',0,'walk')
    for(const u of [-1,1]){
      b(x,.30,z+u*(d/2-.15),w,.16,.21,curb)
      b(x+u*(w/2-.15),.30,z,.21,.16,d,curb)
    }
  }
  for(let i=0;i<5;i++){
    for(let j=0;j<4;j++){
      const {x,z,w,d}=paving(i,j)
      block(x,z,w,d)
      for(const u of [-1,1])for(let p=-w/2+4;p<w/2;p+=7.5){
        if(random()>.20)tree(x+p,z+u*(d/2-2.0),1.32+.65*random())
      }
      if(d>40)for(const u of [-1,1])for(let p=-16;p<=16;p+=8){
        if(random()>.28)tree(x+u*(w/2-2.0),z+p,1.5+.72*random())
      }
    }
  }
  const lamp=(x:number,z:number,v=1)=>{
    cy(x,2.85,z,.081,5.3,iron)
    cy(x,.646,z,.131,.521,'#34414c')
    cy(x,.91,z,.128,.041,'#a8b6bb')
    cy(x,1.12,z,.083,.18,'#bec2b8')
    cy(x,5.371,z,.112,.131,'#646d78')
    rod([x,5.4,z],[x+1.1*v,5.65,z],.075,iron)
    b(x+1.25*v,5.65,z,.7,.16,.30,iron)
    b(x+1.25*v,5.55,z,.69,.08,.31,'#ffdd93',0,'lamps')
  }
  for(const x of xs){
    for(let z=-101;z<=101;z+=6){
      if(zs.some(v=>Math.abs(v-z)<11))continue
      if(Math.abs(z)<84)lines(x,z,.15,3.4,'#faedb5')
      for(let t of [-1,1]){
        if(Math.abs(z)<88)lines(x+t*(Math.abs(z)>74?7.38:5.55),z,.13,6,'#d8dbcd')
        if((z+101)%24===0)lamp(x+t*(Math.abs(z)>71?7.9+apron:7.9),z,-t)
      }
    }
  }
  for(const z of zs)for(let x=-145;x<=146;x+=6){
    if(xs.some(v=>Math.abs(v-x)<11))continue
    if(Math.abs(x)<129)lines(x,z,3.7,.15,'#fff0b3')
    for(const t of [-1,1]){
      if(Math.abs(x)<132)lines(x,z+(Math.abs(x)>114?7.38:5.65)*t,6,.13,'#dcded0')
      if((x+145)%24===0)lamp(x,z+(Math.abs(x)>112?7.86+apron:7.86)*t)
    }
  }
  // Keep the swept corner of long vehicles on the marked turning aprons.
  for(const axis of [0,1])for(const lane of axis?xs:zs)for(const dir of [-1,1]){
    const centre=dir*((axis?96:140)-radius*Math.PI/2)
    const at=(q:number):Point=>{
      const a=Math.PI*(q/27-.5),u=centre+dir*7.38*Math.cos(a),v=lane+7.38*Math.sin(a)
      return axis?[v,.218,u]:[u,.218,v]
    }
    for(let j=0;j<27;j++){
      const [x,,z]=at(j),[xx,,zz]=at(j+1)
      b((x+xx)*.5,.147,(z+zz)*.5,Math.hypot(xx-x,zz-z)+.012,.003,.12,'#e7e2c8',Math.atan2(z-zz,xx-x),'paint')
    }
  }
  for(const x of xs)for(const z of zs){
    for(const t of [-1,1]){
      for(let j=-4;j<=4;j++){
        lines(x+j*1.1,z+8*t,.60,2.95,'#f0f1e4')
        lines(x+8*t,z+j*1.1,2.95,.60,'#f0f1e4')
      }
      lines(x+2.9*t,z+10.1*t,4.7,.24,cream)
      lines(x+10.1*t,z-2.9*t,.24,4.7,cream)
      // Paired signal heads behind the tactile strip, clear of both
      // pedestrian lines. Their signal bulbs use the very same datum.
      const sx=x+signalOffset*t,sz=z+signalOffset*t
      cy(sx,1.929,sz,.091,3.36,'#4c5b61')
      cy(sx,.636,sz,.166,.49,'#38454c')
      for(const h of [.472,.845,1.31,2.56,2.88])cy(sx,h,sz,.122,.062,'#97a5a7')
      cy(sx,1.12,sz,.093,.231,'#dbab53')
      b(sx,3.55,sz,.525,1.46,.522,'#384246')
      b(sx,4.294,sz,.55,.056,.55,'#54656a')
      for(const ax of [0,1]){
        const dx=ax?0:t,dz=ax?t:0
        b(sx+.275*dx,3.55,sz+.275*dz,ax?.475:.04,1.411,ax?.04:.475,'#111e23')
        b(sx-.276*dx,3.55,sz-.276*dz,ax?.369:.054,.92,ax?.054:.369,'#445051')
        for(const yy of [4.007,3.557,3.107]){
          b(sx+.38*dx,yy+.176,sz+.38*dz,ax?.34:.243,.027,ax?.243:.34,'#192727')
        }
        b(sx-.12*dx,1.522,sz-.12*dz,ax?.159:.094,.235,ax?.094:.159,'#dbb142')
        b(sx-.174*dx,1.536,sz-.174*dz,ax?.121:.023,.15,ax?.023:.121,'#29414c')
      }

    }
    cy(x,.149,z,.83,.013,'#28333d',true)
    cy(x,.157,z,.745,.009,'#666b69',true)
  }
  function building(x:number,z:number,w:number,d:number,h:number,kind:string,trim=cream,base=top){
    details.skin(x,z,w,d,h,kind,base)
    const facade=kind==='slab'||kind==='hall'
    b(x,base+1.8,z,w+.8,3.6,d+.8,facade?'#32586b':'#726d67')
    for(let a=-w/2+1;a<=w/2-.4;a+=3.6){
      for(const v of [-1,1])b(x+a,base+1.78,z+v*(d*.5+.47),.28,3.52,.3,trim)
    }
    b(x,base+3.5,z,w+1.4,.6,d+1.4,trim)
    b(x,base+(h+3.6)/2,z,w,h-3.6,d,0xffffff,0,kind)
    for(const v of [-1,1]){
      for(const p of [-1,1])b(x+v*w*.5,base+(h+3.5)*.5,z+p*d*.5,facade?.36:.64,h-3.2,facade?.36:.64,trim)
      if(kind==='apart'||kind==='tall'){
        const count=kind==='apart'?9:18
        for(let l=1;l<count;l++){
          b(x,base+3.65+(h-3.6)*l/count,z+v*(d*.5+.35),w*.71,.27,1.08,trim)
        }
      }
    }
    b(x,base+h+.18,z,w+1,.58,d+1,trim)
    b(x,base+h+.49,z,w-.90,.1,d-.90,'#abbab9')
    b(x-w*.17,base+h+1.65,z-d*.24,w*.36,2.25,d*.29,trim)
    b(x-w*.17,base+h+2.86,z-d*.24,w*.34,.18,d*.27,stone)
    const roof=Math.max(1,Math.floor(w/5))
    for(let n=0;n<roof;n++){
      const u=x-w*.5+2.3+n*3.1
      b(u,base+h+1.07,z+d*.24,2.55,1.04,2.55,'#cad2cd')
      cy(u,base+h+1.63,z+d*.24,.85,.12,'#5d7478')
      cy(u,base+h+1.72,z+d*.24,.26,.14,'#d8e3de')
    }
    if(h>43){
      cy(x-w*.17,base+h+5.48,z-d*.24,.11,6.4,iron)
      cy(x-w*.17,base+h+8.76,z-d*.24,.16,.28,'#ef4d38',false,'lamps')
    }
  }
  const strip=(x:number,z:number,w:number,d:number,h:number,color:string)=>{
    building(x,z,w,d,h,'civic',color)
    for(let n=0;n<5;n++){
      b(x-w*.4+n*w*.2,2.97,z+d/2+1,w*.186,.44,1.9,n%2?cream:color)
    }
  }
  // Northern skyline, alternating heights keep roads visible from the harbour.
  building(-132,-87,19,19,26,'apart','#f5efe0')
  building(-84,-87,21,21,54,'tall','#f7d8ba')
  building(-57,-87,21,17,46,'apart','#eeefdf')
  building(-13,-87,19,22,65,'slab','#ebeadc')
  building(10,-87,18,17,43,'tall','#d2dbd6')
  building(59,-87,22,19,29,'apart','#d0d9d4')
  building(82,-87,15,18,40,'tall','#efd1ae')
  strip(130,-87,20,20,14,copper)
  // Residential terraces to the west.
  strip(-130,-42,23,14,13,'#d57857')
  strip(-130,-22,19,17,16,'#e9cc82')
  for(let j=0;j<2;j++){
    for(let i=0;i<2;i++) {
      const x=-82+i*24,z=-43+j*22
      building(x,z,18,15,[36,48,21,31][j*2+i],'apart',[cream,'#e8b889','#b8cfcd','#f3e4cd'][j*2+i])
    }
  }
  // Two landmark towers with an inhabited skybridge over the civic plaza.
  building(0,-34,44,31,12,'hall','#f0f0e5')
  for(const side of [-1,1]){
    const x=side*12,h=side===-1?67:49
    building(x,-36,15,21,h,'slab','#deecee',12.6)
    for(const d of [-1,1]){
      for(const j of [-1,0,1])b(x+d*7.65,13+h/2,-36+j*8,.58,h,.75,'#c0dce0')
      for(const j of [-1,1])b(x+j*5,13+h/2,-36+d*10.64,.54,h,.53,'#c4dbde')
    }
    for(const h2 of [22,41])b(x,13+h2,-36,16.6,1,22.3,'#e9f3ee')
    b(x,13+h+2,-36,12.7,4,16.6,glass,0,'glazed')
    b(x,13+h+4.2,-36,13.2,.55,17.4,cream)
  }
  b(0,44,-36,12,5.5,8,glass,0,'glazed')
  b(0,47,-36,12,.55,9,cream)
  b(0,41,-36,12,.55,9,cream)
  k.sign(0,9,-18.44,19,3.2,'VICTORIA', '#203e55','#e6faff')
  // East business district and water tower.
  building(57,-40,18,24,32,'apart','#e9b987')
  building(81,-40,18,23,46,'slab','#f4ede0')
  strip(68,-17,40,12,12,copper)
  building(130,-43,20,17,27,'apart')
  tower(130,-20)
  function tower(x:number,z:number){
    for(let u of [-1,1])for(let v of [-1,1]){
      cy(x+u*3,8.1,z+v*3,.36,16,cream)
      rod([x+u*3,1,z+v*3],[x-u*3,9,z+v*3],.18,iron)
      rod([x+u*3,9,z+v*3],[x+u*3,15,z-v*3],.18,iron)
    }
    cy(x,17,z,5.5,6,cream,true)
    cy(x,17,z,5.58,1.4,'#1596ac',true)
    s('tip',x,21,z,5.9,2.45,5.9,'#366b7e')
  }
  // Rectangular aeration tanks and an intake head house.
  for(const z of [21,43]){
    cy(-128,.88,z,8.4,1.28,curb,true)
    cy(-128,1.54,z,7.7,.16,'#2798a9',true,'glazed')
    cy(-128,1.66,z,1.6,.54,cream,true)
    b(-128,2.22,z,16.8,.48,.91,'#f0ac47')
    for(let i=0;i<=4;i++)b(-142,.65,z+i*1.15-2,4,.5,.50,'#668590')
  }
  b(-143,2.51,0,5,4.5,8,'#f6b35d')
  b(-143,5,0,6,.62,9,cream)
  for(let i=0;i<3;i++){
    b(-143+i*1.4-1.4,3,4.15,.98,1,.18,glass)
    rod([-143+i*1.3,1.4,4],[-143+i*1.3,1.4,17],.42,['#e08644',cream,'#4096a5'][i])
  }
  // Market sheds and little shops.
  strip(-83,22,18,16,15,'#c06452');strip(-57,22,21,16,17,'#dca24f')
  for(let i=0;i<3;i++){
    let x=-85+15*i
    b(x,3.05,42,12,5.4,17,'#cfb092')
    for(let d of [-1,1])s('cube',x+d*3.38,6.54,42,7.24,.52,19,i===1?'#e4dac1':'#bd6043',0,'std',0,-d*.26)
    for(let j=0;j<3;j++)b(x-3.5+j*3.5,2.2,50.6,2.4,3.6,.4,'#4f6065')
  }
  // A public park with paths, hedges, water, lawns and a bandstand.
  b(0,.45,32,48,.16,42,'#89b66c',0,'turf')
  b(0,.55,32,49,.085,3.5,'#f0ddb9',.37)
  b(0,.56,32,3.6,.09,43,'#f4dcb1',-.20)
  cy(-1,.63,32,8.5,.26,'#e7dac3',true)
  cy(-1,.80,32,6.2,.19,'#7aa8a5',true)
  cy(-1,.93,32,5.8,.17,'#32afba',true,'glazed')
  cy(-1,1.5,32,1.05,1.2,stone,true)
  for(let i=0;i<50;i++){
    const x=random()*44-22,z=random()*38-19
    if(Math.hypot(x,z)<10||Math.abs(x-z*.20)<3||Math.abs(z+x*.38)<3)continue
    tree(x,z+32,1.6+random()*1.78,.53)
  }
  for(let i=0;i<8;i++){
    const t=i*Math.PI*.25
    b(-1+7.3*Math.cos(t),1.19,32+7.3*Math.sin(t),2.55,.32,.70,'#a3714c',-t+Math.PI/2)
  }
  // Court, community centre, east plaza.
  building(59,33,19,34,19,'hall','#f9ebdd')
  b(81,.48,32,18,.18,33,'#4b9a93')
  b(81,.59,32,14,.09,26,'#487ea5')
  for(const t of [-1,1]){
    lines(81+t*6.8,32,.25,26,cream,.65)
    lines(81,32+t*12.8,14,.25,cream,.65)
    lines(81,32+t*6,14,.22,cream,.65)
    lines(81,32+t*3,.2,6,cream,.65)
  }
  b(81,1.25,32,16,1.1,.11,iron)
  strip(130,21,19,14,10,'#469493');strip(130,42,18,18,16,copper)
  // Promenade and marina terminal.
  strip(-128,88,18,18,11,'#519aaa')
  building(-71,86,40,15,11,'hall')
  b(-71,11.8,86,45,.65,21,'#eff2e9')
  k.sign(-71,7,93.65,20,3.4,'PIER   03','#076c82','#fff9ee')
  for(let i=0;i<4;i++){
    b(-89+i*12,6.3,95,.65,12,1.1,cream)
    for(let j=0;j<4;j++)b(-89+i*12+j*2.1,12.3,85,1.88,.24,9.65,'#304e61',0,'glazed')
  }
  for(let i=-2;i<=2;i++){
    b(i*8,.57,87,6.4,.37,18,'#76a066',0,'turf')
    tree(i*8,87,2.04,.765)
  }
  for(let i=0;i<3;i++)strip(53+i*17,86,13.25,20,9+i*2,[copper,'#52978d','#ecc87b'][i])
  // Cargo wharf with an articulated crane and containers.
  for(let i=0;i<3;i++)for(let j=0;j<4;j++){
    const h=(random()>.5?2:1)
    for(let t=0;t<h;t++){
      const x=118+i*4.1,z=78+j*6.65
      const c=pick(random,['#d76d44','#16637b','#e2b252','#eee7d4','#568d84'])
      b(x,1.74+t*2.7,z,3.95,2.63,6.45,c)
      for(let l=-1;l<2;l++)b(x+l,1.74+t*2.7,z+3.24,.12,2.48,.12,curb)
    }
  }
  const c='#ee9b3c'
  for(let i of [-1,1]){
    rod([135+3*i,.5,83],[135+1.3*i,26,89],.42,c)
    rod([135+3*i,.5,94],[135+1.3*i,26,89],.42,c)
    rod([135+1.3*i,26,89],[135+1.3*i,33,113],.32,c)
    rod([135+1.3*i,26,89],[135+1.3*i,28,113],.32,c)
    rod([135+1.3*i,33,113],[135+1.3*i,28,113],.22,c)
    for(let j=0;j<6;j++)rod([135+1.3*i,26+7*j/6,89+4*j],[135+1.3*i,26+2*(j+1)/6,93+4*j],.16,c)
    rod([135+1.3*i,28,113],[135+1.3*i,16,113],.09,iron)
  }
  b(135,16,113,4,.42,1.37,c)
  b(135,23.8,86,5.33,3.74,7.2,c)
  b(135,24,89.8,4.5,1.78,1.42,glass)
  // Pavement life, utility covers and public masts.
  for(let x=-144;x<=144;x+=8) {
    if(Math.abs(x)<24)continue
    lamp(x,108)
    b(x,1.06,106,2.6,.32,.75,copper)
  }
  edgeWorks(k,air)
  promenade(k,air)
  streetFixtures(k,air)
  return k.finish()
}
