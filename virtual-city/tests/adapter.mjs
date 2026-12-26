/** WebGL only, no system-wide preference changes or spoofed identifiers. */
import {launch,origin} from './browser.mjs'
const name='NVIDIA GeForce RTX 5050 Laptop GPU'
const modes=[
 ['prefer',['--force_high_performance_gpu','--use-angle=d3d11']],
 ['prefer-name',['--force_high_performance_gpu','--use-angle=d3d11'],name],
 ['vulkan',['--use-angle=vulkan','--force_high_performance_gpu'],name],
 ['native',['--use-angle=vulkan','--use-vulkan=native','--enable-features=Vulkan','--force_high_performance_gpu'],name],
 ['gl',['--use-angle=gl','--force_high_performance_gpu'],name]
]
for(const [mode,graphics,pref] of modes){
 let ctx
 try{
  if(pref)process.env.ANGLE_PREFERRED_DEVICE=pref
  else delete process.env.ANGLE_PREFERRED_DEVICE
  const {page,context,external}=await launch(600,450,{graphics})
  ctx=context
  await page.goto(origin+'/api/health',{waitUntil:'domcontentloaded',timeout:22000})
  const result=await page.evaluate(()=>{
   const g=document.createElement('canvas').getContext('webgl2',{powerPreference:'high-performance'})
   if(!g)return 'No WebGL 2'
   const d=g.getExtension('WEBGL_debug_renderer_info')
   g.clearColor(.3,.6,.2,1);g.clear(g.COLOR_BUFFER_BIT);g.finish()
   return d?g.getParameter(d.UNMASKED_RENDERER_WEBGL):g.getParameter(g.RENDERER)
  })
  console.log('ANGLE',mode,JSON.stringify(graphics),pref||'',result)
  if(external.length)throw Error('Non-local request')
  if(/GeForce RTX/i.test(result))break
 }catch(e){console.log(mode,String(e.message).slice(0,130))}
 finally{await ctx?.close()}
}
