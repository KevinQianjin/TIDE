/** Read-only presentation measurements, with fresh profiles and a fixed city clock. */
import {launch,origin,root} from './browser.mjs'
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'

const label=process.argv[2]
assert(label&&/^[a-z0-9-]+$/.test(label),'Supply a new measurement label')
const output=path.join(root,'.work','startup-profiles',label)
fs.mkdirSync(path.dirname(output),{recursive:true})
fs.mkdirSync(output,{recursive:false})
const {context,page,errors,external}=await launch(1440,900,{hasTouch:true})
try{
 page.setDefaultTimeout(60000) // Observation window, not a navigation acceptance timeout.
 await page.addInitScript(()=>{
   const RealDate=Date
   window.Date=class extends RealDate{
     constructor(...args){if(args.length)super(...args);else super(2027,0,1,11,56,0)}
   }
   window.__startupTasks=[]
   window.__startupLinks=[]
   new PerformanceObserver(list=>window.__startupTasks.push(...list.getEntries().map(entry=>({start:entry.startTime,duration:entry.duration})))).observe({entryTypes:['longtask']})
   const original=WebGL2RenderingContext.prototype.getProgramParameter
   WebGL2RenderingContext.prototype.getProgramParameter=function(program,parameter){
     const start=performance.now(),value=original.call(this,program,parameter)
     if(parameter===this.LINK_STATUS)window.__startupLinks.push({canvas:this.canvas.className,duration:performance.now()-start})
     return value
   }
 })
 const start=Date.now()
 await page.goto(origin)
 const loaded=Date.now()-start
 await page.locator('.cityStart').waitFor()
 const dockReady=Date.now()-start
 const pending=await page.locator('.launchGlass:not([data-glass-ready])').count()
 const before=await page.locator('html').getAttribute('lang')
 await page.locator('.language').tap()
 await page.waitForFunction(before=>document.documentElement.lang!==before,before)
 const languageChanged=Date.now()-start
 await page.waitForFunction(()=>[...document.querySelectorAll('.harbourGlass')].every(node=>node.hasAttribute('data-glass-ready')))
 const glassReady=Date.now()-start
 await page.waitForTimeout(100)
 const details=await page.evaluate(()=>{
   const gl=document.querySelector('canvas.city').getContext('webgl2')
   const extension=gl.getExtension('WEBGL_debug_renderer_info')
   return {tasks:window.__startupTasks,linkQueries:window.__startupLinks,
     renderer:extension?gl.getParameter(extension.UNMASKED_RENDERER_WEBGL):'unavailable',
     devicePixelRatio,ua:navigator.userAgent,cityClock:document.querySelector('.cityClock').innerText}
 })
 assert.deepEqual(errors,[]);assert.deepEqual(external,[])
 const summary={label,preview:process.env.BBX_TEST_WEB??null,loadedMs:loaded,
   dockReadyMs:dockReady,languageChangedMs:languageChanged,glassReadyMs:glassReady,
   pendingFacesAtDock:pending,
   maximumGlassLinkQueryMs:Math.max(0,...details.linkQueries.filter(query=>!query.canvas).map(query=>query.duration)),
   maximumLongTaskMs:Math.max(0,...details.tasks.map(task=>task.duration)),
   renderer:details.renderer}
 fs.writeFileSync(path.join(output,'result.json'),JSON.stringify({...summary,details,errors,external},null,2)+'\n')
 console.log(JSON.stringify(summary))
}finally{await context.close()}
