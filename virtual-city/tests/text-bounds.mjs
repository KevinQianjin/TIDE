/** Measure the actual visible labels, separately from Liquid Glass optics.
 * The refracting canvas deliberately extends outside its host; it is clipped
 * by the rounded mask. Scroll sizes include this non-interactive overdraw.
 * Check ink against each button, its row, its containing panel and viewport.
 */
export function textBounds(host){
 if(!host)return []
 const errors=[]
 const tree=document.createTreeWalker(host,NodeFilter.SHOW_TEXT)
 const range=document.createRange()
 while(tree.nextNode()){
  const n=tree.currentNode
  if(!n.nodeValue.trim()||n.parentElement.closest('script,style,option,.sr-only,svg'))continue
  const e=n.parentElement
  if(!e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true}))continue
  const closest=e.closest('button,label,.rainBoundary,.readout')
  const clip=e.closest('.islandRow,.track,.rainInputs,.launchItems')
  const targets=new Set([closest,clip,host])
  range.selectNodeContents(n)
  for(const rect of range.getClientRects()){
   if(rect.width<=0||rect.height<=0)continue
   for(const target of targets){
    if(!target)continue
    const area=target.getBoundingClientRect()
    const overflow=[area.left-rect.left,area.top-rect.top,rect.right-area.right,rect.bottom-area.bottom,
       -rect.left,-rect.top,rect.right-innerWidth,rect.bottom-innerHeight]
    const worst=Math.max(...overflow)
    if(worst>2.5)errors.push([e.innerText.trim().slice(0,42),target.classList[0],+worst.toFixed(1)])
   }
  }
 }
 return errors.slice(0,8)
}
