// Match experiments/precision_eval.py for rates without published intervals.
export function wilson95(successes:number,n:number){
 const z=1.959963984540054,p=successes/n
 const centre=p+z*z/(2*n)
 const width=z*Math.sqrt(p*(1-p)/n+z*z/(4*n*n))
 return [-1,1].map(sign=>Number(((centre+sign*width)/(1+z*z/n)).toFixed(7)))
}
