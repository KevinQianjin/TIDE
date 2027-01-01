/** Build-time only. Send the chart aggregate counts, never per-case setups. */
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

function summarize(rows:Row[]){
 const total=(field:string)=>rows.reduce((sum,row)=>sum+Number(row[field]),0)
 const n=rows.length
 assert(n>0,'Missing service group')
 const complete=rows.filter(r=>r.remaining==='0').length
 const agreement=rows.filter(r=>(r.remaining!=='0')===(r.flag==='1')).length
 const waits=rows.filter(r=>r.option==='wait').length
 return {n,complete,agreement,waits,visits:total('visits')/n,
   untreated:total('untreatedCm')/n,peak:total('afterCm')/n}
}

function byCount(data:Map<string,Row>){
 const rows=[...data.values()]
 const groups:Record<string,ReturnType<typeof summarize>>={all:summarize(rows)}
 groups['4-12']=summarize(rows.filter(r=>Number(r.count)>=4))
 for(let k=1;k<=12;k++)groups[k+'-'+k]=summarize(rows.filter(r=>Number(r.count)===k))
 return groups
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
   }
 }
 return {pulsed:byCount(pulsed),limited:byCount(limited),previous:byCount(previous)}
}
