import * as T from 'three'
export const carriers=['ferry','bus','walk'] as const
export type Carrier=typeof carriers[number]

// Every shot reads the rendered object's current pose. No prerecorded camera paths.
export class TrackingRig{
  private subject=new T.Vector3()
  private heading=new T.Vector3()
  private out=new T.Vector3()
  readonly eye=new T.Vector3()
  readonly aim=new T.Vector3()
  fov=58
  mode:Carrier|null=null
  constructor(private ferry:T.Vector4,private coach:T.Matrix4,private person:T.Matrix4){}
  sample(portrait:boolean,rain=false,time=0){
    const {eye,aim,heading:front,out,subject}=this
    const mag=portrait?1.33:1
    if(this.mode==='ferry'){
      const b=this.ferry
      subject.set(b.x,0,b.y)
      front.set(b.z,0,b.w).normalize()
      out.copy(subject).normalize()
      eye.copy(subject).addScaledVector(out,mag*31).addScaledVector(front,-mag*24)
      eye.y=10.3*mag
      aim.copy(subject).addScaledVector(front,2.25).addScaledVector(out,-6)
      aim.y=6.3
      this.fov=portrait?61:48
    }else if(this.mode==='bus'){
      subject.setFromMatrixPosition(this.coach)
      front.setFromMatrixColumn(this.coach,0).normalize()
      out.set(-front.z,0,front.x)
      // High trailing boom, just inside the carriageway through the turn.
      const bend=T.MathUtils.smoothstep(Math.abs(subject.x),rain?94:110,131)
      const low=rain?1-bend:0
      // A low outboard view looks along the sidewalls rather than
      // through the spray. Return to the high boom for the hairpin.
      // Bound the camera inside the gap between lanes. An opposing double-decker
      // has 1.24 m overhang on a centreline 5.44 m away.
      const shoulder=.48+.27*Math.sin(.59*time+.38)
      eye.copy(subject).addScaledVector(front,-mag*(14.65-low*(4.15+shoulder*.75))).addScaledVector(out,2.55+low*(.37+shoulder))
      eye.x=T.MathUtils.clamp(eye.x,-153,153)
      eye.z=64+T.MathUtils.clamp(eye.z-64,-4.92,4.92)
      eye.y=(7.2+14*bend-low*5.9)*mag
      aim.copy(subject).addScaledVector(front,3.8-2*bend-5.88*low)
      aim.y=3.36-1.79*low
      this.fov=portrait?58:54
    }else{
      subject.setFromMatrixPosition(this.person)
      front.setFromMatrixColumn(this.person,0).normalize()
      // Offset towards the street to keep the kerbside trees behind the subject.
      // The inspector crosses the avenue at x = -35. The signal releases
      // cross traffic just after they reach the kerb. Swing the camera to
      // their side before the green so it, too, clears both traffic lanes.
      const leaving=(subject.x+35)*front.x
      const turn=T.MathUtils.smoothstep(leaving,2.43,6.31)*(1-T.MathUtils.smoothstep(leaving,9.84,15.34))
      const boom=T.MathUtils.lerp((rain?3.4:4.25)*mag,portrait?2.46:2.26,turn)
      const sideways=T.MathUtils.lerp((rain?3.18:2.08)+(rain?1.3:2.3)*(1-Math.abs(front.x)),portrait?3.575:3.42,turn)
      eye.set(subject.x-boom*front.x,(rain?1.97:2.28)+turn*.185,subject.z-Math.min(sideways,3.58))
      aim.set(subject.x+T.MathUtils.lerp(rain?.63:1.53,.37,turn)*front.x,rain?1.63:1.72,subject.z)
      this.fov=portrait?56:44
    }
  }
}