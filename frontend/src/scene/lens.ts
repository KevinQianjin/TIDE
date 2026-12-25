import * as T from 'three'

// The second pass uses the *same* camera and projection as the street view.
// Image-space masking makes the bore stay coincident with the pipes at any zoom.
const reveal=/* glsl */`
 varying vec2 st;
 uniform vec2 extent,centre;
 uniform float range,clock;
 uniform sampler2D section;
 const float PI=3.14159265359;
 float stroke(float distance,float w){return 1.-smoothstep(w-.54,w+.54,abs(distance));}
 void main(){
   vec2 offset=st*extent-centre;
   float r=length(offset),d=r-range;
   if(d>22.)discard;
   float arc=(atan(offset.y,offset.x)+PI)/(2.*PI);
   float alpha=1.-smoothstep(-.65,.65,d);
   vec3 col=vec3(.001,.009,.024);
   if(d<1.){
     vec3 data=texture2D(section,st).rgb;
     vec2 offsetUV=1.6/extent;
     vec3 halo=texture2D(section,st-offsetUV).rgb+texture2D(section,st+offsetUV).rgb;
     data+=.079*max(vec3(0.),halo-.22);
     float row=sin(st.y*extent.y*2.23);
     data*=1.+.021*row;
     float edge=smoothstep(.70,1.,r/range);
     col=mix(data,vec3(.017,.33,.55),edge*.23);
     col+=vec3(.01,.22,.45)*pow(clamp((d+15.)/15.,0.,1.),3.);
     float h=range*(2.*fract(clock*.184)-1.);
     float slit=offset.y-h;
     col+=vec3(.023,.23,.33)*exp(-abs(slit)*.072)*smoothstep(-1.,1.6,slit);
     col+=vec3(.085,.35,.46)*stroke(slit,.68);
   }
   vec3 cold=vec3(.14,.93,1.);
   vec3 white=vec3(.77,1.,1.);
   float outer=stroke(d-4.,3.4);
   col=mix(col,vec3(.003,.029,.057),outer*.91);
   alpha=max(alpha,outer*.82);
   float entry=stroke(d,.94);
   float notch=stroke(d-7.9,.47)*.59;
   col=mix(col,white,entry);
   col+=notch*cold;
   alpha=max(alpha,max(entry,notch));
   float tick=abs(fract(arc*100.+.5)-.5);
   float longTick=1.-smoothstep(.04,.065,abs(fract(arc*20.+.5)-.5));
   float ridges=(1.-smoothstep(.036,.112,tick))*smoothstep(.4,1.3,d)*(1.-smoothstep(4.+longTick*2.6,5.+longTick*2.6,d));
   col+=ridges*mix(vec3(.035,.36,.64),white,.48*longTick);
   float zone=abs(fract(arc*4.+.5)-.5);
   float bracket=stroke(d-12.3,1.14)*(1.-smoothstep(.085,.088,zone));
   float cross=stroke(min(abs(offset.x),abs(offset.y)),.82)*(1.-smoothstep(15.,16.,abs(d)));
   cross*=smoothstep(6.9,7.8,abs(d));
   float highlight=stroke(d-8.3,1.43)*pow(fract(arc-clock*.079),16.);
   float glare=max(bracket,max(cross,highlight));
   col=mix(col,white,glare);
   alpha=max(alpha,glare);
   col+=cold*exp(-abs(d)*.17)*.32;
   gl_FragColor=vec4(min(col,vec3(1.)),alpha);
   #include <colorspace_fragment>
 }`

export class InspectionLens{
 private cam=new T.OrthographicCamera(-1,1,1,-1,0,1)
 private scene=new T.Scene()
 private target=new T.WebGLRenderTarget(1,1,{depthBuffer:true,minFilter:T.LinearFilter,magFilter:T.LinearFilter})
 private pixel=new T.Vector2()
 private eq={
    extent:{value:new T.Vector2()},centre:{value:new T.Vector2()},range:{value:180},
    clock:{value:0},section:{value:this.target.texture}
 }
 private plate=new T.Mesh(new T.PlaneGeometry(2,2),
       new T.ShaderMaterial({depthTest:false,depthWrite:false,transparent:true,uniforms:this.eq,
       vertexShader:'varying vec2 st;void main(){st=uv;gl_Position=vec4(position.xy,0.,1.);}',fragmentShader:reveal}))
 private fixed?:T.Vector2
 constructor(){
   this.plate.frustumCulled=false
   this.scene.add(this.plate)
 }
 clear(){this.fixed=undefined}
 track(x:number,y:number){
   this.fixed??=new T.Vector2()
   this.fixed.set(x,y)
 }
 contains(x:number,y:number,pad=0){
   const c=this.eq.centre.value
   return Math.hypot(x-c.x,this.eq.extent.value.y-y-c.y)<this.eq.range.value-pad
 }
 draw(renderer:T.WebGLRenderer,world:T.Scene,camera:T.PerspectiveCamera,w:number,h:number,time:number,anchor:T.Vector3,enter=1,widen=0){
   const x=this.fixed?.x??(.5+anchor.x*.5)*w
   const y=this.fixed?.y??(.5-anchor.y*.5)*h
   const center=this.eq.centre.value
   const portrait=h>w
   const base=Math.max(76,Math.min(322,w*(portrait?.335:.178),h*(portrait?.183:.308)))
   const radius=base*enter+widen*Math.hypot(w,h)*.71
   this.eq.extent.value.set(w,h)
   center.set(T.MathUtils.clamp(x,6,w-6),h-T.MathUtils.clamp(y,6,h-6))
   this.eq.clock.value=time
   this.eq.range.value=radius
   renderer.getDrawingBufferSize(this.pixel)
   const scale=Math.min(this.pixel.x/w,1.55,1960/w)
   this.target.setSize(Math.max(2,Math.round(w*scale)),Math.max(2,Math.round(h*scale)))
   this.target.scissor.set(Math.floor((center.x-radius-6)*scale),Math.floor((center.y-radius-6)*scale),
     Math.ceil(2*(radius+6)*scale),Math.ceil(2*(radius+6)*scale))
   this.target.scissorTest=true
   renderer.setRenderTarget(this.target)
   renderer.render(world,camera)
   renderer.setRenderTarget(null)
   const clear=renderer.autoClear
   renderer.autoClear=false
   renderer.render(this.scene,this.cam)
   renderer.autoClear=clear
 }
 dispose(){this.plate.geometry.dispose();this.plate.material.dispose();this.target.dispose()}
}
