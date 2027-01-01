/** Build-time only. Send published outcomes, never per-case setups. */
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'

type Row=Record<string,string>

// The two published service exports have different columns and use plain,
// unquoted CSV fields. Reject a changed format instead of shifting columns.
function lightCases(file:string):Row[]{
 const csv=readFileSync(new URL('../reports/'+file,import.meta.url),'utf8')
 assert(!csv.includes('"'),file+' requires an updated CSV reader')
 const [head,...lines]=csv.trimEnd().split(/\r?\n/)
 const keys=head.split(',')
 return lines.map(line=>{
   const fields=line.split(',')
   assert.equal(fields.length,keys.length,file)
   return Object.fromEntries(keys.map((key,i)=>[key,fields[i]]))
 }).filter(row=>row.task==='light')
}

function index(rows:Row[]){
 const cases=new Map(rows.map(row=>[row.id,row]))
 assert.equal(cases.size,rows.length,'Duplicate service case ID')
 return cases
}

// Reproduce the service experiment's fixed mix of 1, 2, 3 and 4–12 clogs.
// Sorting by case ID and restarting the same stream per policy keeps each
// draw paired even if one of the input files is reordered.
function meanRanges(rows:Row[]){
 const samples=[1,2,3,4].map(k=>rows.filter(r=>Math.min(4,Number(r.count))===k)
   .sort((a,b)=>Number(a.id)-Number(b.id))
   .map(r=>({visits:Number(r.visits),peak:Number(r.afterCm)})))
 const draws=10000
 const visits=new Float64Array(draws),peaks=new Float64Array(draws)
 let state=1
 for(let i=0;i<draws;i++){
   let v=0,p=0
   for(const group of samples){
     for(let j=0;j<group.length;j++){
       state=state*48271%2147483647
       const sample=group[Math.floor(state/2147483647*group.length)]
       v+=sample.visits
       p+=sample.peak
     }
   }
   visits[i]=v/rows.length
   peaks[i]=p/rows.length
 }
 const middle=(values:Float64Array)=>{
   values.sort()
   const trim=draws/40
   return [values[trim],values[draws-1-trim]]
 }
 return {visits95:middle(visits),peak95:middle(peaks)}
}

function summarize(rows:Row[]){
 const total=(field:string)=>rows.reduce((sum,row)=>sum+Number(row[field]),0)
 const n=rows.length
 assert(n>0,'Missing service group')
 const complete=rows.filter(r=>r.remaining==='0').length
 const agreement=rows.filter(r=>(r.remaining!=='0')===(r.flag==='1')).length
 const waits=rows.filter(r=>r.option==='wait').length
 return {n,complete,agreement,waits,visits:total('visits')/n,
   untreated:total('untreatedCm')/n,peak:total('afterCm')/n,...meanRanges(rows)}
}

// Condition on the limited policy's decision. Compare those same storms
// under full verification, including ties in the average depth change.
function waitComparison(rows:Row[],full:Map<string,Row>){
 let waits=0,saved=0,otherSaved=0,higher=0,delta=0
 for(const row of rows){
   const reference=full.get(row.id)
   assert(reference,'Unpaired service case')
   const difference=Number(reference.visits)-Number(row.visits)
   if(row.option!=='wait'){
     otherSaved+=difference
     continue
   }
   waits++
   saved+=difference
   const change=Number(row.afterCm)-Number(reference.afterCm)
   if(change>0)higher++
   delta+=change
 }
 return waits?{saved,otherSaved,higher,meanChange:delta/waits}:null
}

function byCount<T>(data:Map<string,Row>,measure:(rows:Row[])=>T){
 const rows=[...data.values()]
 const groups:Record<string,T>={all:measure(rows)}
 groups['4-12']=measure(rows.filter(r=>Number(r.count)>=4))
 for(let k=1;k<=12;k++)groups[k+'-'+k]=measure(rows.filter(r=>Number(r.count)===k))
 return groups
}

// Deliberately project the public scores. Pairing IDs, rain cells, sites,
// losses and inspection paths stay in the build process.
function outcome(row:Row){
 const {option}=row
 assert(option==='wait'||option==='jet'||option==='pump'||option==='mechanical','Unknown service decision')
 const visits=Number(row.visits),remaining=Number(row.remaining),peak=Number(row.afterCm)
 assert(Number.isInteger(visits)&&visits>0&&Number.isInteger(remaining)&&remaining>=0
   &&remaining<=Number(row.count)&&peak>=0,'Invalid storm outcome')
 return {option,visits,remaining,peak} as const
}

export function repairStudy(){
 const previous=index(lightCases('service.csv'))
 const current=lightCases('economy-service.csv')
 const pulsed=index(current.filter(r=>r.policy==='pulsed'))
 const limited=index(current.filter(r=>r.policy==='limited'))
 assert.equal(current.length,pulsed.size+limited.size)
 for(const policy of [pulsed,limited,previous]){
   assert.equal(policy.size,previous.size)
   for(const [id,row] of policy){
     const original=previous.get(id)
     assert(original,'Unknown service case ID')
     for(const field of ['id','count','sites','loss','cells','origins','untreatedCm']){
       assert(field in original && row[field]===original[field],'Mismatched service input: '+field)
     }
     for(const field of ['count','visits','remaining','flag','afterCm','untreatedCm']){
       assert(row[field] && Number.isFinite(Number(row[field])),'Invalid service field: '+field)
     }
     assert(row.option,'Missing service decision')
   }
 }
 const storms=[...previous.keys()].sort((a,b)=>Number(a)-Number(b)).map(id=>{
   const clogs=Number(previous.get(id)!.count)
   assert(Number.isInteger(clogs)&&clogs>=1&&clogs<=12,'Invalid storm group')
   return {clogs,pulsed:outcome(pulsed.get(id)!),limited:outcome(limited.get(id)!),previous:outcome(previous.get(id)!)}
 })
 // For equal limited peaks, retain the most affected storm first.
 storms.sort((a,b)=>b.limited.peak-a.limited.peak||a.pulsed.peak-b.pulsed.peak)
 return {
   storms,
   pulsed:byCount(pulsed,summarize),
   limited:byCount(limited,rows=>({...summarize(rows),whenWaiting:waitComparison(rows,pulsed)})),
   previous:byCount(previous,summarize)
 }
}
