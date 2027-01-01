import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {repairStudy} from '../frontend/repairStudy.ts'
import {wilson95} from '../frontend/src/studyRanges.ts'

const {light}=JSON.parse(readFileSync(new URL('../reports/economy-holdout.json',import.meta.url),'utf8'))
const study=repairStudy()

test('Wilson bounds match the published location study, including perfect scores',()=>{
 for(const policy of ['pulsed','limited','previous']){
   const study=light[policy]
   for(const row of [study,...Object.values(study.count)]){
     assert.deepEqual(wilson95(row.exact,row.n),row.wilson95)
   }
 }
 // Even a perfect or zero score has uncertainty in a small group.
 assert.deepEqual(wilson95(5,5),[0.5655175,1])
 assert.deepEqual(wilson95(0,5),[0,0.4344825])
 assert.deepEqual(wilson95(2,5),[0.1176208,0.7692757])
})

test('the service bootstrap preserves the designed case mix and is reproducible',()=>{
 assert.deepEqual(repairStudy(),study)
 // Independent resampling of the published CSVs with fixed stratum sizes.
 assert.deepEqual(study.pulsed.all.visits95,[5.296875,5.59375])
 assert.deepEqual(study.limited.all.visits95,[4.69921875,5.08203125])
 assert.deepEqual(study.previous.all.visits95,[12.96875,13.0546875])
 for(const groups of [study.pulsed,study.limited,study.previous]){
   assert.deepEqual(Object.keys(groups).sort(),['all',...Object.keys(light.pulsed.count)].sort())
   for(const job of Object.values(groups)){
     for(const metric of ['visits','peak']){
       const [low,high]=job[metric+'95']
       assert.ok(0<=low && low<=job[metric]+1e-10 && job[metric]<=high+1e-10 && Number.isFinite(high))
     }
   }
 }
 // Identical paired depth outcomes should produce the same endpoints.
 const full=study.pulsed['11-11'],limited=study.limited['11-11']
 assert.equal(full.n,5)
 assert.deepEqual(full.visits95,[13,13])
 assert.deepEqual(limited.visits95,[3,11])
 assert.deepEqual(full.peak95,study.previous['11-11'].peak95)
 assert.deepEqual(full.peak95.map(x=>x.toFixed(6)),['7.434718','12.026759'])
})

test('wait comparisons include tied peaks and reconcile with total visits saved',()=>{
 const all=study.limited.all
 assert.equal(all.waits,15)
 assert.equal(all.whenWaiting.saved,142)
 assert.equal(all.whenWaiting.higher,13)
 assert.equal(all.whenWaiting.meanChange.toFixed(6),'0.676148')
 for(const [key,job] of Object.entries(study.limited)){
   const paired=job.whenWaiting
   if(job.waits===0){
     assert.equal(paired,null)
     continue
   }
   const full=study.pulsed[key]
   assert.equal(paired.saved+paired.otherSaved,Math.round((full.visits-job.visits)*job.n))
   assert.equal(paired.otherSaved,0)
   // In this study the non-waiting cases also have identical depths.
   assert.ok(Math.abs((job.peak-full.peak)*job.n-paired.meanChange*job.waits)<1e-8)
 }
})

function trialRows(file){
 const [header,...rows]=readFileSync(new URL('../reports/'+file,import.meta.url),'utf8').trim().split(/\r?\n/)
 const columns=header.split(',')
 return rows.map(line=>{
   const fields=line.split(',')
   const value=key=>fields[columns.indexOf(key)]
   return {policy:value('policy')??'previous',id:Number(value('id')),task:value('task'),clogs:Number(value('count')),
     result:{option:value('option'),visits:Number(value('visits')),remaining:Number(value('remaining')),peak:Number(value('afterCm'))}}
 }).filter(r=>r.task==='light')
}

test('every storm matches all three public outcomes with no case identifiers or setup fields',()=>{
 const all=trialRows('service.csv').concat(trialRows('economy-service.csv'))
 const result=(id,policy)=>all.find(row=>row.id===id&&row.policy===policy).result
 const expected=all.filter(r=>r.policy==='limited').sort((a,b)=>a.id-b.id).map(r=>({
   clogs:r.clogs,limited:r.result,previous:result(r.id,'previous'),pulsed:result(r.id,'pulsed')
 }))
 expected.sort((a,b)=>b.limited.peak-a.limited.peak||a.pulsed.peak-b.pulsed.peak)
 assert.equal(expected.length,study.limited.all.n)
 assert.deepEqual(study.storms,expected)
 const waits=study.storms.filter(r=>r.limited.option==='wait')
 assert.equal(waits.length,study.limited.all.waits)
 assert.equal(waits.filter(r=>r.limited.peak===r.pulsed.peak&&r.limited.remaining>0).length,2)
})
