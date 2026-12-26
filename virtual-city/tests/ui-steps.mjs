/** Playwright utilities for the visible, first-level controls. */
export async function setRange(p,selector,v){
 await p.locator(selector).first().evaluate((node,x)=>{
   Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(node,x)
   node.dispatchEvent(new Event('input',{bubbles:true}))
 },v)
}
export async function liveRain(p){
 const el=q=>p.locator(q).first()
 await el('[data-rain]:enabled').waitFor()
 await p.waitForTimeout(1960)
 await el('[data-manhole=D11]').click()
 if(await el('[data-note-close]').isVisible())await el('[data-note-close]').click()
 await setRange(p,'[data-rain]',70)
 await setRange(p,'[data-clog]',75)
 await el('[data-mode=drains][data-phase=setup]').waitFor()
 await p.mouse.move(2,1)
}
export async function space(p){
 await p.evaluate(()=>document.activeElement?.blur())
 await p.keyboard.press('Space')
}
export const spill=async p=>+(await p.locator('[data-spill]').first().getAttribute('data-spill'))
