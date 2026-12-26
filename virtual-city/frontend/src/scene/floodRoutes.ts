import {xs,zs} from './road'
import type {FloodField} from '../flood'

type Pose={x:number;z:number;heading:number}
type Approach={key:number;i:number;j:number;direction:number;stop:Pose}
type Link={from:Approach;to:Approach;turn:number;length:number;at:(s:number)=>Pose;exit:number}
type Trip={detour:boolean;link:Link;started:number;duration:number;depth:number;length:number;back:number}
export type Driver={id:number;half:number;back:number;roll?:{from:number;started:number;duration:number;arriving:boolean};obstruction?:boolean;node:Approach;trip?:Trip;odometer:number;distance:number;waiting:number;pose:Pose}
export type FloodStats={drivers:number;slow:number;detours:number;held:number;moves:number;closed:number;crossings:number;queued:number;waiting:number;joining:number;longest:number;released:number}

const heading=[[1,0],[0,1],[-1,0],[0,-1]] as const
const lane=2.72,stop=15.4
const ease=(v:number)=>v<=0?0:v>=1?1:v*v*(3-2*v)
const axes:Approach[]=[]
const key=(i:number,j:number,d:number)=>4*(i+4*j)+d
const pose=(x:number,z:number,d:number)=>({x,z,heading:d*Math.PI/2})
for(let j=0;j<3;j++)for(let i=0;i<4;i++)for(let d=0;d<4;d++){
  const [dx,dz]=heading[d]
  axes.push({key:key(i,j,d),i,j,direction:d,stop:pose(xs[i]-stop*dx+lane*dz,zs[j]-stop*dz-lane*dx,d)})
}

// Stops are reserved, so a car cannot turn into an occupied approach. Turns
// use a straight, a tangent arc, and a straight on the left-hand carriageway.
function connect(a:Approach,turn:number):Link{
  const {i,j,direction:d}=a
  const [ux,uz]=heading[d],exit=(d+turn+4)%4,[vx,vz]=heading[exit]
  const x=xs[i],z=zs[j]
  const b=axes[key(i+vx,j+vz,exit)]
  const start=a.stop
  const inner=i+vx>=0&&i+vx<4&&j+vz>=0&&j+vz<3
  const radius=turn===-1?6.45:turn===1?11.3:0
  const first=stop+turn*lane-radius
  const arc=radius*Math.PI/2
  const approach=(s:number):Pose=>{
    if(s<=first)return pose(start.x+ux*s,start.z+uz*s,d)
    const t=s-first
    const angle=radius?Math.min(Math.PI/2,t/radius):0
    const f=first+Math.sin(angle)*radius
    const g=(1-Math.cos(angle))*radius+Math.max(0,t-arc)
    return {x:start.x+ux*f+vx*g,z:start.z+uz*f+vz*g,heading:d*Math.PI/2+turn*angle}
  }
  if(inner){
    const end=approach(first+arc)
    const along=(b.stop.x-end.x)*vx+(b.stop.z-end.z)*vz
    return {from:a,to:b,turn,length:first+arc+along,at:approach,exit}
  }
  // At the quay there is no next crossing. Turn around on a wider apron
  // and join the opposite approach. Keep the turn clear of the pavements.
  const to=axes[key(i,j,(exit+2)%4)]
  const reach=exit%2?29.5:31.8
  const r=4.68
  const end=approach(first+arc)
  const straight=reach-((end.x-x)*vx+(end.z-z)*vz)
  const offset=first+arc+straight
  const remaining=reach-stop
  const length=offset+Math.PI*r+remaining
  function at(s:number):Pose{
    if(s<first+arc)return approach(s)
    const back=s-offset>Math.PI*r
    const along=back?reach-(s-offset-Math.PI*r):reach+s-offset
    if(s<offset||back){
      const ratio=(along-stop)/remaining
      const gap=lane+(r-lane)*ease(ratio)
      const derivative=ratio<=0||ratio>=1?0:6*(r-lane)*ratio*(1-ratio)/remaining
      const sign=back?-1:1
      return {x:x+vx*along+sign*vz*gap,z:z+vz*along-sign*vx*gap,
        heading:exit*Math.PI/2+(back?Math.PI:0)-sign*Math.atan(derivative)}
    }
    const angle=(s-offset)/r
    const f=reach+r*Math.sin(angle),g=r*Math.cos(angle)
    return {x:x+vx*f+vz*g,z:z+vz*f-vx*g,heading:exit*Math.PI/2+angle}
  }
  return {from:a,to,turn,at,length,exit}
}
export const links=axes.map(a=>[connect(a,0),connect(a,-1),connect(a,1)])
export function hazard(link:Link,field:FloodField,length=link.length){
  let depth=0
  for(let i=0;i<=Math.ceil(length);i++){
    const p=link.at(Math.min(i,length))
    const dx=-Math.sin(p.heading),dz=Math.cos(p.heading)
    depth=Math.max(depth,field.sample(p.x,p.z),field.sample(p.x+dx,p.z+dz),field.sample(p.x-dx,p.z-dz))
  }
  return depth
}

export function closedCrossings(field:FloodField){
  const wet:boolean[]=[]
  for(const z of zs)for(const x of xs){
    let high=0
    for(const side of [-8.37,8.37])for(let k=-7;k<=7;k++){
      high=Math.max(high,field.sample(x+side,z+k),field.sample(x+k,z+side))
    }
    wet.push(high>=.027||!!field.blocked?.[wet.length])
  }
  return wet
}
export function crossingPlan(i:number,j:number){
  const axis=(i+j)%2
  return {axis,sign:(i%2)*2-1,centre:(axis?8:1)+14*((i+2*j)%3)}
}

// A green for the incoming direction does not grant a right to cut across a
// parallel pedestrian crossing. Reserve that turning arm for its whole walk
// phase, even if the current depth may send the pedestrian back to the kerb.
function yieldsToWalkers(link:Link,tick:number){
  if(!link.turn)return false
  const {i,j}=link.from
  const zebra=crossingPlan(i,j)
  if(tick%2!==zebra.axis||heading[link.exit][1-zebra.axis]!==zebra.sign)return false
  return (tick*7+1-zebra.centre)%42===0
}

const fresh=():FloodStats=>({drivers:0,slow:0,detours:0,held:0,moves:0,closed:0,crossings:0,queued:0,waiting:0,joining:0,longest:0,released:0})
const interior=(a:Approach)=>{
  const [dx,dz]=heading[a.direction]
  return a.i-dx>=0&&a.i-dx<4&&a.j-dz>=0&&a.j-dz<3
}
const retreat=(a:Approach,back:number):Pose=>{
  const [dx,dz]=heading[a.direction]
  return {x:a.stop.x-back*dx,z:a.stop.z-back*dz,heading:a.stop.heading}
}
const atRisk=(a:Approach,f:FloodField)=>!!f.blocked?.[a.i+4*a.j]||f.sample(xs[a.i],zs[a.j])>=f.closed
const halfLength=(id:number)=>id%10===3?5.59:2.34
const space=(first:Driver,next:Driver)=>first.half+next.half+1.93
const freeTail=(a:Approach,back:number,half:number)=>back+half<=(interior(a)?36.0:14.02)
type Lane=Driver[]

/** Reserved stop lines, individual queue positions and signal releases.
 * The same vehicles persist when the operator moves the forecast slider.
 * No driver can traverse a closed junction. A vehicle can approach a
 * closure, then join a queue if the road up to the new stopping point is dry
 * enough and the tail still fits downstream of the previous crossing. */
export class FloodRoutes{
  drivers:Driver[]=[]
  stats=fresh()
  private phase=-1
  private last=-1
  private previous?:FloodField
  private episode=''
  crossing:boolean[]=[]
  reset(){
    this.phase=-1
    this.previous=undefined
    this.drivers=[]
    this.stats=fresh()
    this.last=-1
    this.crossing=[]
  }
  private lanes():Lane[]{
    const byKey:Lane[]=axes.map(()=>[])
    for(const car of this.drivers)if(!car.trip)byKey[car.node.key].push(car)
    for(const lane of byKey)lane.sort((a,b)=>a.back-b.back)
    return byKey
  }
  private spawn(node:Approach,back:number,start:number,t:number){
    const id=this.drivers.length
    const car:Driver={id,half:halfLength(id),node,back,pose:retreat(node,start),waiting:0,odometer:0,distance:0}
    if(start>back)car.roll={from:start,started:t,duration:Math.sqrt((start-back)*2/1.46),arriving:true}
    this.drivers.push(car)
    return car
  }
  private enter(t:number,episode:string,field:FloodField){
    this.reset()
    this.episode=episode
    // The long roads into a closed junction carry the inbound queues.
    // Both have space for several cars, including at the port boundary.
    const chosen=axes.filter(a=>{
      if(!atRisk(a,field))return (a.direction<2)===((a.i+a.j)%2===0)
      const east=a.i>=xs.length/2, south=a.j>0&&(a.j===zs.length-1||a.i%2===0)
      return a.direction===(east?0:2)||a.direction===(south?1:3)
    })
    for(const a of chosen)this.spawn(a,0,0,t)
    const lanes=this.lanes()
    // Fleet size stays fixed. At entry more drivers occupy the approaches to
    // a known closure. They coast down at 1.46 m/s² with staggered arrivals.
    const order=[...chosen].sort((a,b)=>Number(atRisk(b,field))-Number(atRisk(a,field)))
    const fill=(a:Approach)=>{
      const lane=lanes[a.key]
      const prev=lane[lane.length-1]
      const half=halfLength(this.drivers.length)
      const back=prev.back+prev.half+half+1.93
      if(this.drivers.length>=48||!freeTail(a,back,half))return
      const queue=atRisk(a,field)
      const extra=queue?Math.min(interior(a)?1.66*lane.length:.91, (interior(a)?36:14)-back-half):0
      // Preserve an open gap to the previous bumper, even on the last short bay.
      const previous=prev.roll?.from??prev.back
      const start=Math.max(back,Math.min(back+extra,interior(a)?36-half:14-half))
      if(start-previous<half+prev.half+.45)return
      lane.push(this.spawn(a,back,start,t))
    }
    for(const a of order)if(atRisk(a,field))fill(a)
    for(let i=0;i<3;i++)for(const a of order)if(atRisk(a,field)&&interior(a))fill(a)
    for(const a of order)if(interior(a)&&lanes[a.key].length===1)fill(a)
    for(const a of order)if(!interior(a)&&lanes[a.key].length===1)fill(a)
    for(const a of order)if(interior(a))fill(a)
    this.stats.drivers=this.drivers.length
    this.phase=Math.floor((t+2.5)/7)-1
  }
  private plan(tick:number,field:FloodField){
    const lanes=this.lanes()
    const entries=new Map<number,Link>()
    const locked=new Set<number>()
    const closed=new Set<number>()
    for(let j=0;j<zs.length;j++)for(let i=0;i<xs.length;i++){
      if(field.blocked?.[i+4*j]||field.sample(xs[i],zs[j])>=field.closed)closed.add(i+4*j)
    }
    this.stats.closed=closed.size
    const applicants=lanes.filter(l=>l.length&&l[0].node.direction%2===tick%2)
    applicants.sort((a,b)=>b[0].waiting-a[0].waiting||b.length-a.length||a[0].id-b[0].id)
    for(const lane of applicants){
      const d=lane[0],a=d.node,junction=a.i+4*a.j
      const reserved=entries.get(junction)
      let reason=false
      const options=links[a.key].map(link=>{
        const dest=link.to
        const q=lanes[dest.key]
        const last=q.at(-1)
        const back=last?last.back+space(last,d):0
        const full=!!last&&(!interior(dest)||!freeTail(dest,back,d.half))
        const blockedAhead=closed.has(dest.i+4*dest.j)
        const length=link.length-back
        const depth=hazard(link,field,length)
        const blocked=depth>=field.closed||full
        if(!link.turn&&(blocked||blockedAhead))reason=true
        // Some through drivers reach the back of a closed road. Those with
        // a usable side street can choose a dry bypass at the previous light.
        const penalty=blockedAhead?(link.turn||d.id%3!==0?1.22:.06):0
        const score=depth/field.closed+Math.abs(link.turn)*.33+(link.turn===1?.05:0)+q.length*.23+penalty
        return {link,depth,score,blocked,back,length}
      }).filter(o=>!o.blocked&&!locked.has(o.link.to.key)&&!yieldsToWalkers(o.link,tick)&&
        (!reserved||!reserved.turn&&!o.link.turn))
      options.sort((a,b)=>a.score-b.score)
      if(!options.length||closed.has(junction)||locked.has(a.key)||lane.some(c=>c.roll)){
        for(const car of lane){
          car.obstruction=reason||closed.has(junction)
          car.waiting++
        }
        continue
      }
      const {link,depth,length,back}=options[0]
      const k=ease((depth-.005)/(field.closed-.005))
      const duration=4.96+1.52*k
      if(d.obstruction||d.waiting>=2)this.stats.released++
      d.obstruction=false
      d.trip={link,detour:!!link.turn&&reason,started:tick*7-2.5+.39,duration,depth,length,back}
      d.waiting=0
      entries.set(junction,link)
      locked.add(a.key)
      locked.add(link.to.key)
      // A follower advances only as far as the next safe waiting place. It
      // must earn its own green. Tail cars yield to the car directly ahead.
      let target=0
      for(let i=1;i<lane.length;i++){
        const c=lane[i]
        if(i>1)target+=space(lane[i-1],c)
        c.roll={from:c.back,started:d.trip.started+.12*i,duration:Math.min(5.65,4.3+.17*i),arriving:false}
        c.back=target;c.obstruction=false;c.waiting=0
      }
      if(depth>=.012)this.stats.slow++
      if(link.turn&&reason)this.stats.detours++
      this.stats.moves++
    }
  }
  update(t:number,field:FloodField,episode:string){
    if(!this.drivers.length||this.last>t||this.episode!==episode||t-this.last>2)this.enter(t,episode,field)
    this.last=t
    if(this.previous!==field){
      this.crossing=closedCrossings(field)
      this.stats.crossings=this.crossing.filter(Boolean).length
      this.stats.closed=axes.filter(a=>a.direction===0&&atRisk(a,field)).length
      this.previous=field
    }
    const tick=Math.floor((t+2.5)/7)
    for(const d of this.drivers){
      if(d.trip&&t>=d.trip.started+d.trip.duration){
        d.node=d.trip.link.to
        d.back=d.trip.back
        d.pose=retreat(d.node,d.back)
        d.odometer+=d.trip.length
        d.distance=d.odometer
        d.trip=undefined
      }
      if(d.roll&&t>=d.roll.started+d.roll.duration){
        d.pose=retreat(d.node,d.back)
        d.odometer+=d.roll.from-d.back
        d.distance=d.odometer
        d.roll=undefined
      }
    }
    if(tick!==this.phase){this.plan(tick,field);this.phase=tick}
    let held=0,waiting=0,queued=0,longest=0,joining=0
    const lengths=new Uint8Array(axes.length)
    for(const d of this.drivers){
      if(d.trip){
        const {link,started,duration,length}=d.trip
        const distance=length*ease((t-started)/duration)
        d.distance=d.odometer+distance
        d.pose=link.at(distance)
      }else if(d.roll){
        const {from,started,duration,arriving}=d.roll
        const u=Math.max(0,Math.min(1,(t-started)/duration))
        const distance=(from-d.back)*(arriving?1-(1-u)**2:ease(u))
        d.distance=d.odometer+distance
        d.pose=retreat(d.node,from-distance)
        joining++
      }else{
        waiting++
        if(atRisk(d.node,field)||d.waiting>0&&(d.obstruction||d.waiting>=2)){
          held++
          const n=++lengths[d.node.key]
          longest=Math.max(longest,n)
          if(n===2)queued+=2
          if(n>2)queued++
        }
      }
    }
    Object.assign(this.stats,{held,queued,waiting,joining,longest})
    return this.drivers
  }
}
