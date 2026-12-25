/** Place the real touch targets on small maps. Measurements include translated
 * labels and loaded fonts. Leader lines stay anchored to the projected wells. */
type Box={cx:number;cy:number;w:number;h:number}
export type SiteLabel={node:HTMLElement;index:number;x:number;y:number;priority:number;open:boolean}

const clamp=(x:number,min:number,max:number)=>Math.min(max,Math.max(min,x))

export function fitSiteLabels(host:HTMLElement,points:SiteLabel[],width:number,height:number){
  // Avoid interleaving repeated layout reads with transform writes.
  for(const {node,open} of points){
    if(node.style.display)node.style.display=''
    if(node.hasAttribute('data-away')===open)node.toggleAttribute('data-away',!open)
  }
  const occupied:Box[]=[]
  for(const el of host.querySelectorAll<HTMLElement>('.brand,.topActions,.incidentWindow,.floatingInspector .island,.rainSpot:not([style*="hidden"]) button')){
    const r=el.getBoundingClientRect()
    if(r.width&&r.height)occupied.push({cx:r.x+r.width*.5,cy:r.y+r.height*.5,w:r.width+4,h:r.height+6})
  }
  const items=points.filter(q=>q.open).map(q=>{
    const label=q.node.firstElementChild as HTMLElement
    return {...q,w:label.offsetWidth,h:label.offsetHeight}
  }).sort((a,b)=>b.priority-a.priority||a.index-b.index)
  for(const p of items){
    const {x,y,w,h,node}=p
    const shortRows=height<=360&&width>height&&node.classList.contains('drainPin')
    const gap=h*.5+10
    const above=y-gap
    let cx=x,cy=above,score=Infinity
    function consider(tx:number,ty:number){
      const a=clamp(Math.round(tx),w*.5+6,width-w*.5-6)
      const b=clamp(Math.round(ty),h*.5+7,height-h*.5-7)
      // Prefer the nearest unoccupied label above the well. Use the sides
      // and lower half of the screen before stacking long leaders upwards.
      let cost=(a-x)**2+1.25*(b-y)**2+(b>y?145:0)
      if(shortRows&&(a>=x||b!==y))cost+=960
      if(cost>=score)return
      if(occupied.some(r=>Math.abs(a-r.cx)<(w+r.w)*.5+5&&Math.abs(b-r.cy)<(h+r.h)*.5+5))return
      for(const spot of items){
        if(Math.abs(a-spot.x)<w*.5+6&&Math.abs(b-spot.y)<h*.5+6)cost+=spot===p?900:2700
      }
      if(cost<score){cx=a;cy=b;score=cost}
    }
    consider(x,above)
    if(shortRows||cx!==x||cy!==Math.round(above)||score>gap*gap*1.4){
      for(const sign of [-1,1]){
        const side=x+sign*(w*.5+10)
        consider(x,y+sign*gap)
        consider(side,y)
        for(const dy of [-gap,gap]){
          consider(x+sign*w*.34,y+dy)
          consider(side,y+dy)
        }
      }
      // Only a dense overlap needs a wider search, for example after an
      // orbit has projected several shafts onto nearly the same pixel.
      if(score>1250){
        const stepX=Math.ceil(w*.48)+4,stepY=h+6
        for(let i=-4;i<=4;i++)for(let j=-4;j<=4;j++)consider(x+i*stepX,above+j*stepY)
        if(!Number.isFinite(score)){
          for(let a=6+w/2;a<width-w/2;a+=16)for(let b=7+h/2;b<height-h/2;b+=12)consider(a,b)
        }
      }
    }
    occupied.push({cx,cy,w,h})
    const dx=cx-x,dy=cy-y
    const pose='translate3d('+x+'px,'+y+'px,0)'
    if(node.style.transform!==pose)node.style.transform=pose
    const vars={'--site-x':dx+'px','--site-y':dy+'px',
      '--stick':Math.hypot(dx,dy)+'px','--lean':Math.atan2(dx,-dy)+'rad'}
    for(const [name,value] of Object.entries(vars))
      if(node.style.getPropertyValue(name)!==value)node.style.setProperty(name,value)
  }
}
