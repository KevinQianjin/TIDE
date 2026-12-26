import path from 'node:path'
import {launch,origin,root} from './browser.mjs'
import assert from 'node:assert/strict'
const {context,page:p,errors,external,snap}=await launch(1440,900)
const camera=name=>p.locator('[data-camera="'+name+'"]').first().click()
const time=async word=>{
 await p.locator('.cityClock').first().click()
 await p.getByText(word,{exact:true}).first().click()
 await p.keyboard.press('Escape')
}
try{
 p.setDefaultTimeout(18000)
 await p.goto(origin+'/?lang=en')
 await p.locator('.cityStart').first().waitFor()
 await time('Dusk')
 await p.keyboard.press('p')
 await p.mouse.move(0,0)
 for(const label of ['ferry','bus','walk']){
   await camera(label);await p.mouse.move(0,0)
   await snap('follow-'+label,p,650)
   assert.equal(await p.locator('[data-camera="'+label+'"]').first().getAttribute('aria-pressed'),'true')
   await p.keyboard.press('h')
   await snap('follow-'+label+'-2',p,1450)
   await p.keyboard.press('h')
 }
 await p.locator('.cityClock').first().click()
 await p.locator('[data-showers]').first().click()
 await p.locator('input[type=time]').first().fill('14:10')
 await p.keyboard.press('Escape')
 for(const subject of ['walk','bus']){
   await camera(subject)
   await p.mouse.move(0,0)
   await p.keyboard.press('h')
   await p.waitForTimeout(1790)
   const shot=async suffix=>p.screenshot({path:path.join(root,'reports','gallery','rain-'+subject+suffix+'.png')})
   await shot('')
   await snap('rain-'+subject+'-2',p,870)
   await snap('rain-'+subject+'-3',p,1270)
   if(subject==='bus'){
     await p.evaluate(()=>{const c=document.querySelector('canvas.city');c.dataset.profile='true';window.bestTyre=null
       c.addEventListener('bbx-frame-rate',e=>{if(e.detail.tyres.largest>.29)window.bestTyre=e.detail.tyres})
     })
     await p.waitForFunction(()=>window.bestTyre!==null,null,{timeout:29000})
     await shot('-spray')
     console.log('A moving bus with street spray',await p.evaluate(()=>window.bestTyre))
   }
   await p.keyboard.press('h')
 }
 await p.locator('.cityClock').first().click()
 await p.locator('[data-showers]').first().click()
 await p.keyboard.press('Escape')
 await time('Night')
 await camera('bus')
 await p.keyboard.press('h')
 await p.mouse.move(0,0)
 await snap('follow-dark-bus',p,2400)
 await p.keyboard.press('h')
 await camera('walk')
 await snap('follow-dark-walk',p,2300)
 await p.keyboard.press('Escape')
 await p.locator('.cityStart').first().waitFor()
 assert.equal(await p.locator('.shotPicker').count(),0)
 await p.keyboard.press('p')
 await p.locator('[data-angles]').click()
 await p.locator('[data-camera=port]').first().waitFor()
 assert.equal(await p.locator('[data-camera=port]').first().getAttribute('aria-pressed'),'true')
 await p.keyboard.press('Escape')
 console.log({errors:errors.map(x=>x.slice(0,250)),external})
 assert.deepEqual(errors,[]);assert.deepEqual(external,[])
 console.log('PASS night and dusk chase cameras and escape')
}finally{await context.close()}