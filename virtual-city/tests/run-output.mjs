/** Local evidence belongs to the invocation that produced it. */
import fs from 'node:fs'
import path from 'node:path'

let directory
function newRun(){
 const work=path.resolve(import.meta.dirname,'..','.work')
 const runs=path.join(work,'test-runs')
 for(const dir of [work,runs]){
   fs.mkdirSync(dir,{recursive:true})
   if(fs.lstatSync(dir).isSymbolicLink())throw Error('Refusing redirected test directory: '+dir)
 }
 const name=path.parse(process.argv[1]??'node').name.replace(/[^a-z0-9-]/gi,'-')
 // run_ui reserves a fresh directory and owns the outcome until its server
 // has stopped. Standalone scripts own their own process exit status.
 const reserved=process.env.BBX_TEST_RUN
 if(reserved&&(!reserved.startsWith(name+'-')||!/^[a-f0-9]{6}$/.test(reserved.slice(name.length+1)))){
   throw Error('Invalid reserved test directory')
 }
 const run=reserved?path.join(runs,reserved):fs.mkdtempSync(path.join(runs,name+'-'))
 if(!fs.lstatSync(run).isDirectory()||fs.readdirSync(run).length)throw Error('Expected a fresh test directory')
 console.log('Test output:',run)
 const info={script:path.basename(process.argv[1]??'node'),node:process.version}
 if(process.env.BBX_TEST_URL&&process.env.BBX_TEST_INFO){
   const {frontend,indexSha256,drainPolicy,sensorSeed}=JSON.parse(process.env.BBX_TEST_INFO)
   info.browser={frontend,indexSha256,drainPolicy,sensorSeed}
 }
 fs.writeFileSync(path.join(run,'run.json'),JSON.stringify(info,null,2)+'\n',{flag:'wx'})
 if(!reserved)process.once('exit',exitCode=>{
   const status=exitCode===0?'passed':'failed'
   fs.writeFileSync(path.join(run,'outcome.json'),JSON.stringify({status,exitCode})+'\n',{flag:'wx'})
 })
 return run
}

// Share one directory across imports (including operations-en and its driver).
// Allocate lazily so checks without saved output leave no empty run behind.
export function artifact(...parts){
 if(!parts.length||parts.some(p=>typeof p!=='string'||!/^[-\w][-.\w]*$/.test(p)))throw Error('Invalid test output name')
 if(/^(run|outcome)\.json\.*$/i.test(parts[0]))throw Error('Reserved test output name')
 directory??=newRun()
 const file=path.join(directory,...parts)
 if(parts.length>1)fs.mkdirSync(path.dirname(file),{recursive:true})
 return file
}
