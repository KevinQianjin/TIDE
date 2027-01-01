import assert from 'node:assert/strict'
import {execFile} from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import test from 'node:test'
import {promisify} from 'node:util'
import {artifact} from './run-output.mjs'

const execute=promisify(execFile)

// Exercise the real module in a disposable checkout, including the case
// where the caller's current directory is the reference folder itself.
function checkout(t){
 const parent=fs.realpathSync(os.tmpdir())
 const root=fs.mkdtempSync(path.join(parent,'tide-output-'))
 t.after(()=>{
   assert.equal(path.dirname(fs.realpathSync(root)),parent)
   fs.rmSync(root,{recursive:true})
 })
 const tests=path.join(root,'tests'),reports=path.join(root,'reports')
 fs.mkdirSync(tests)
 fs.mkdirSync(reports)
 fs.writeFileSync(path.join(reports,'result.json'),'reference')
 fs.copyFileSync(path.join(import.meta.dirname,'run-output.mjs'),path.join(tests,'run-output.mjs'))
 fs.writeFileSync(path.join(tests,'driver.mjs'),`
   import {artifact} from './run-output.mjs'
   import fs from 'node:fs'
   fs.writeFileSync(artifact('result.json'),process.argv[2])
   fs.writeFileSync(artifact('gallery','frame.png'),process.argv[2])
   if(process.argv[2]==='throw')throw Error('Assertion after writing report')
   if(process.argv[2]==='nonzero')process.exitCode=9
   if(process.argv[2]==='killed')process.kill(process.pid,'SIGKILL')
 `)
 const entry=path.join(tests,'wrapper.mjs')
 fs.writeFileSync(entry,"import './driver.mjs'")
 const run=(label,info,reserved='')=>execute(process.execPath,[entry,label],{cwd:reports,
   env:{...process.env,BBX_TEST_RUN:reserved,BBX_TEST_URL:'http://127.0.0.1',BBX_TEST_INFO:info?JSON.stringify(info):''}})
 return {root,reports,run}
}

test('concurrent invocations retain both sets of files and leave references alone',async t=>{
 const {root,reports,run}=checkout(t)
 const runs=path.join(root,'.work','test-runs')
 const browser={frontend:'preview',indexSha256:'abc',drainPolicy:'original',sensorSeed:26}
 const results=await Promise.all([run('one',{...browser,other:'private'}),run('two')])
 const dirs=fs.readdirSync(runs)
 assert.equal(dirs.length,2)
 const labels=dirs.map(name=>{
   assert.match(name,/^wrapper-/)
   const dir=path.join(runs,name)
   const label=fs.readFileSync(path.join(dir,'result.json'),'utf8')
   const info=JSON.parse(fs.readFileSync(path.join(dir,'run.json'),'utf8'))
   assert.deepEqual(info,{script:'wrapper.mjs',node:process.version,...(label==='one'?{browser}:{})})
   assert.deepEqual(JSON.parse(fs.readFileSync(path.join(dir,'outcome.json'),'utf8')),{status:'passed',exitCode:0})
   assert.equal(fs.readFileSync(path.join(dir,'gallery','frame.png'),'utf8'),label)
   assert.ok(results.some(r=>r.stdout.includes(dir)))
   return label
 })
 assert.deepEqual(labels.sort(),['one','two'])
 assert.deepEqual(fs.readdirSync(reports),['result.json'])
 assert.equal(fs.readFileSync(path.join(reports,'result.json'),'utf8'),'reference')
})

test('a saved report cannot imply success on exceptions, failed exits or abrupt termination',async t=>{
 const {root,run}=checkout(t)
 const runs=path.join(root,'.work','test-runs')
 for(const label of ['throw','nonzero','killed'])await assert.rejects(run(label))
 const dirs=fs.readdirSync(runs)
 assert.equal(dirs.length,3)
 for(const name of dirs){
   const dir=path.join(runs,name)
   const label=fs.readFileSync(path.join(dir,'result.json'),'utf8')
   const marker=path.join(dir,'outcome.json')
   if(label==='killed')assert.ok(!fs.existsSync(marker))
   else assert.deepEqual(JSON.parse(fs.readFileSync(marker,'utf8')),{status:'failed',exitCode:label==='throw'?1:9})
 }
})

test('the private runner alone finishes its reserved directory',async t=>{
 const {root,run}=checkout(t)
 const name='wrapper-abc123'
 const dir=path.join(root,'.work','test-runs',name)
 fs.mkdirSync(dir,{recursive:true})
 await run('managed',null,name)
 assert.ok(!fs.existsSync(path.join(dir,'outcome.json')))
 await assert.rejects(run('again',null,name),/Expected a fresh test directory/)
 await assert.rejects(run('wrong',null,'../reports'),/Invalid reserved test directory/)
 assert.equal(fs.readFileSync(path.join(dir,'result.json'),'utf8'),'managed')
})

test('a redirected work or test-runs folder cannot receive test output',async t=>{
 for(const nested of [false,true]){
   const {root,reports,run}=checkout(t)
   const work=path.join(root,'.work')
   if(nested)fs.mkdirSync(work)
   try{
     fs.symlinkSync(reports,nested?path.join(work,'test-runs'):work,'junction')
   }catch(e){
     if(['EPERM','EACCES','ENOTSUP'].includes(e.code))return t.skip('Cannot create a directory link here: '+e.code)
     throw e
   }
   await assert.rejects(run('local'),/Refusing redirected test directory/)
   assert.deepEqual(fs.readdirSync(reports),['result.json'])
 }
})

test('output names are individual path components',()=>{
 for(const name of ['', '.', '..', '../reports', '..\\reports', '/tmp', 'C:output']){
   assert.throws(()=>artifact('gallery',name),/Invalid test output name/)
 }
 for(const name of ['run.json','OUTCOME.json','Run.json.']){
   assert.throws(()=>artifact(name),/Reserved test output name/)
 }
})
