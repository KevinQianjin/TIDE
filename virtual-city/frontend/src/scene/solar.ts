import * as T from 'three'

// A fictional coastal location. The dial is civil clock time on this device.
// No geolocation or network. The highlights and colour operator are art-directed.
type Key=[number,string,string,string,string,string,string,number,number,number,number]
const palette:Key[]=[
 [0,'#9baded','#435172','#051125','#263d5a','#052439','#7d9bcc',.48,.81,1,.00104],
 [4.7,'#adbdf9','#565982','#0a1936','#344d71','#083458','#96a7dc',.51,.80,1,.00103],
 [5.5,'#c1b8f3','#db9596','#242e63','#8a829b','#134769','#b7bde6',.85,.67,.79,.00105],
 [6.4,'#ffae6a','#ffd294','#5679ab','#e9b799','#205576','#c9bcdc',1.4,1.84,.17,.0010],
 [7.4,'#ffdaac','#ffe7bd','#5988b8','#c1d1dc','#166587','#cadeff',1.55,3.08,.0,.0008],
 [9.8,'#fff1d9','#dcf3ff','#247bc4','#b0ccdf','#0a7496','#e6f0ff',1.65,2.71,.0,.00070],
 [12.2,'#fff8ea','#cde6ef','#247cc6','#b2d3e4','#0a7895','#d9e9fe',1.63,2.86,.0,.00063],
 [15.5,'#fff1db','#e4f0fb','#3278ba','#b6cddd','#146d8f','#ddebff',1.69,2.73,.0,.00071],
 [17.25,'#ffdaa0','#ffe5b9','#4476ac','#c4c5cd','#1c6680','#c7deff',1.57,3.21,.01,.00082],
 [18.12,'#ffa065','#ffc48f','#535e94','#dda28b','#214f68','#c4c8ee',1.31,2.38,.34,.00105],
 [18.82,'#a9b9fa','#ce7983','#172952','#655f87','#07304e','#a3b8df',.73,.64,.96,.00106],
 [19.9,'#9daef5','#626885','#061735','#304b72','#092939','#8ba9e5',.52,.78,1,.00102],
 [24,'#9baded','#435172','#051125','#263d5a','#052439','#7d9bcc',.48,.81,1,.00104]
]
export function sunlight(minutes:number){
  const hour=T.MathUtils.euclideanModulo(minutes,1440)/60
  const h=palette.findIndex(k=>k[0]>hour)
  const [a,b]=[palette[h-1],palette[h]]
  const t=T.MathUtils.smoothstep(hour,a[0],b[0])
  const color=(i:1|2|3|4|5|6)=>new T.Color(a[i]).lerp(new T.Color(b[i]),t)
  const value=(i:7|8|9|10)=>T.MathUtils.lerp(a[i],b[i],t)
  const angle=(hour-6.15)*Math.PI/12
  const night=value(9)
  const sun=new T.Vector3(-Math.cos(angle),Math.max(.095,.88*Math.sin(angle)),.34-.14*Math.cos(angle)).normalize()
  const moon=new T.Vector3(Math.sin(angle)*.65,.56,-.7).normalize()
  // The moon can lie almost opposite the sun. Spherical interpolation avoids
  // a sudden change of shadow direction near dusk and the midnight wrap.
  const rotation=new T.Quaternion().setFromUnitVectors(sun,moon)
  sun.applyQuaternion(new T.Quaternion().slerp(rotation,night)).normalize()
  return {sun,sunColor:color(1),horizon:color(2),zenith:color(3),mist:color(4),water:color(5),secondary:color(6),
    ambient:value(7),intensity:value(8),stars:night,fog:value(10)}
}