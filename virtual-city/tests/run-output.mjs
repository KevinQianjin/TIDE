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
 const run=fs.mkdtempSync(path.join(runs,name+'-'))
 console.log('Test output:',run)
 const info={script:path.basename(process.argv[1]??'node'),node:process.version}
 if(process.env.BBX_TEST_URL&&process.env.BBX_TEST_INFO){
   const {frontend,indexSha256,drainPolicy,sensorSeed}=JSON.parse(process.env.BBX_TEST_INFO)
   info.browser={frontend,indexSha256,drainPolicy,sensorSeed}
 }
 fs.writeFileSync(path.join(run,'run.json'),JSON.stringify(info,null,2)+'\n')
 return run
}

// Share one directory across imports (including operations-en and its driver).
// Allocate lazily so checks without saved output leave no empty run behind.
export function artifact(...parts){
 if(!parts.length||parts.some(p=>typeof p!=='string'||!/^[-\w][-.\w]*$/.test(p)))throw Error('Invalid test output name')
 directory??=newRun()
 const file=path.join(directory,...parts)
 if(parts.length>1)fs.mkdirSync(path.dirname(file),{recursive:true})
 return file
}
