import * as T from 'three'

// Single fullscreen pass. AO is evaluated in view space using the perspective
// depth texture so it stays anchored to the architecture while orbiting.
const film=/* glsl */`
varying vec2 st;
uniform sampler2D frame;
uniform highp sampler2D depthBuf;
uniform vec2 size;
uniform mat4 invProjection;
uniform float haze,night,urban,xray;
vec3 point(vec2 uv){
  float depth=texture2D(depthBuf,uv).x;
  vec4 v=invProjection*vec4(uv*2.-1.,depth*2.-1.,1.);
  return v.xyz/v.w;
}
float randomValue(vec2 p){return fract(52.98214*fract(dot(p,vec2(.06711056,.00583715))));}
float shadowing(vec3 at,vec3 normal,float radius,float phase){
  vec2 dir=vec2(cos(phase),sin(phase));
  const mat2 rotate=mat2(-.73736888,.67549029,-.67549029,-.73736888);
  float occ=0.;
  float sizeView=clamp(radius*size.y/max(.15,-at.z)/max(.1,invProjection[1][1]),4.,68.);
  vec2 scale=.5*sizeView/size;
  for(int i=0;i<14;i++){
    dir=rotate*dir;
    vec2 q=st+dir*scale*(.11+.071*float(i));
    vec3 diff=point(q)-at;
    float d2=dot(diff,diff);
    float dotN=dot(diff,normal)*inversesqrt(max(d2,.00004));
    occ+=max(0.,dotN-.061)*max(0.,1.-d2/(radius*radius));
  }
  return clamp(1.-occ*(1.7/14.),.32,1.);
}
void main(){
  vec3 p=point(st);
  vec3 px=point(st+vec2(1./size.x,0.))-p;
  vec3 py=point(st+vec2(0.,1./size.y))-p;
  vec3 left=p-point(st-vec2(1./size.x,0.));
  vec3 bottom=p-point(st-vec2(0.,1./size.y));
  vec3 n=cross(abs(px.z)<abs(left.z)?px:left,abs(py.z)<abs(bottom.z)?py:bottom);
  n*=inversesqrt(max(1.e-12,dot(n,n)));
  float r=randomValue(gl_FragCoord.xy);
  vec3 color=texture2D(frame,st).rgb;
  if(-p.z<655.){
     float radius=min(13.,.98+.027*abs(p.z));
     float ao=shadowing(p,n,r*0.03+radius,r*1.96);
     color*=mix(1.,ao,(1.-smoothstep(460.,650.,-p.z))*(.61+.32*urban));
  }
  // Energy-preserving soft shoulder and a small bloom around luminous areas.
  vec3 glow=textureLod(frame,st,2.8).rgb*.47+textureLod(frame,st,4.).rgb*.33+textureLod(frame,st,5.5).rgb*.20;
  color+=max(vec3(0.),glow-vec3(.49-.356*night))*(.175+.43*night)*urban;
  if(xray>.5){
    vec3 halo=textureLod(frame,st,2.1).rgb*.5+textureLod(frame,st,3.4).rgb*.3+textureLod(frame,st,5.).rgb*.2;
    color+=max(vec3(0.),halo-vec3(.084))*.39;
    color*=1.0-.095*dot(st*2.-1.,st*2.-1.);
  }
  float lum=dot(color,vec3(.2126,.7152,.0722));
  color=mix(vec3(lum),color,1.012+urban*(.049-.063*night));
  vec3 accent=mix(vec3(.885,.97,1.06),vec3(1.055,1.011,.953),smoothstep(.026,.47,lum));
  color=mix(color,color*accent,urban);
  // Film toe retains shape in shaded fabrics and on the night quay.
  vec3 toe=vec3(.0026,.0031,.0044)*(.45+night);
  vec3 dark=max(color,vec3(0.));
  float mask=1.-smoothstep(.008,.17,lum);
  color=mix(color,dark*(1.069+.33*night*mask)+toe*mask,urban);
  color*=1.-urban*.058*(1.-night)*smoothstep(.02,.12,lum)*(1.-smoothstep(.15,.48,lum));
  float peak=max(color.b,max(color.r,color.g));
  if(peak>.76){
    float top=.76+.28*(1.-exp(-3.57143*(peak-.76)));
    color*=top/peak;
    color=mix(color,vec3(top),.21*smoothstep(1.,3.,peak));
  }
  vec2 edge=st*2.-1.;
  color*=1.-urban*.087*dot(edge,edge);
  gl_FragColor=vec4(max(color,vec3(.0)),1.);
  #include <colorspace_fragment>
  gl_FragColor.rgb+=(r-.5)*.006*urban;
}`

export class FinishPass{
 private camera=new T.OrthographicCamera(-1,1,1,-1,0,1)
 private screen=new T.Scene()
 private quad
 private target
 private uniforms
 private dims=new T.Vector2()
 constructor(r:T.WebGLRenderer){
   const depth=new T.DepthTexture(1,1,T.UnsignedIntType)
   depth.format=T.DepthFormat
   this.target=new T.WebGLRenderTarget(1,1,{
     depthBuffer:true,depthTexture:depth,samples:Math.min(r.capabilities.maxSamples,2),
     type:r.extensions.has('EXT_color_buffer_float')?T.HalfFloatType:T.UnsignedByteType,
     minFilter:T.LinearMipmapLinearFilter,magFilter:T.LinearFilter,generateMipmaps:true
   })
   this.uniforms={size:{value:this.dims},frame:{value:this.target.texture},depthBuf:{value:depth},invProjection:{value:new T.Matrix4()},night:{value:0},urban:{value:1},xray:{value:0}}
   this.quad=new T.Mesh(new T.PlaneGeometry(2,2),
       new T.ShaderMaterial({depthTest:false,depthWrite:false,uniforms:this.uniforms,
         vertexShader:'varying vec2 st;void main(){st=uv;gl_Position=vec4(position.xy,0.,1.);}',fragmentShader:film}))
   this.quad.frustumCulled=false;this.screen.add(this.quad)
 }
 compile(r:T.WebGLRenderer,compileWorld:()=>void){
   // Select the offscreen colour space without retaining a framebuffer from
   // before a possible context loss or resize during compilation.
   const previous=r.getRenderTarget()
   const scratch=new T.WebGLRenderTarget(1,1,{depthBuffer:false})
   try{
     r.setRenderTarget(scratch)
     compileWorld()
   }finally{
     r.setRenderTarget(previous)
     scratch.dispose()
   }
   r.compile(this.screen,this.camera)
 }
 render(r:T.WebGLRenderer,world:T.Scene,view:T.PerspectiveCamera,night:number,urban:boolean,xray=false){
   r.getDrawingBufferSize(this.dims)
   this.target.setSize(this.dims.x,this.dims.y)
   this.uniforms.night.value=night
   this.uniforms.urban.value=urban?1:0
   this.uniforms.xray.value=xray?1:0
   this.uniforms.invProjection.value.copy(view.projectionMatrixInverse)
   r.setRenderTarget(this.target);r.render(world,view)
   r.setRenderTarget(null);r.render(this.screen,this.camera)
 }
 dispose(){
   this.target.dispose()
   this.quad.geometry.dispose();this.quad.material.dispose()
 }
}
