// The same surveyed rectangles drive pavement geometry and swept-body tests.
export const xs=[-105,-35,35,105],zs=[-64,0,64]
export const signalOffset=9.36
export const apron=1.8
export const radius=4.72
export function paving(i:number,j:number){
  const x=[-129,-70,0,70,129][i],z=[-87,-32,32,87][j]
  const w=[34,56,56,56,34][i]-(j===0||j===3?2*apron:0)
  const d=[32,50,50,32][j]-(i===0||i===4?2*apron:0)
  return {x,z,w,d}
}
export const paved=Array.from({length:20},(_,n)=>paving(Math.floor(n/4),n%4))
