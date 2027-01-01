import {test} from 'node:test'
import assert from 'node:assert/strict'
import {programComplete,deferredEngine} from '../frontend/src/components/liquid-glass/engine-startup.ts'

const turn=()=>new Promise(resolve=>setImmediate(resolve))
function gate(){let resolve;const promise=new Promise(done=>{resolve=done});return {promise,resolve}}
function backend(){
  const calls={added:[],removed:[],prepared:0,woken:0,stopped:0,driven:0,lit:0}
  return {calls,
    add:view=>calls.added.push(view),remove:view=>calls.removed.push(view),
    prepare:()=>calls.prepared++,wake:()=>calls.woken++,
    drive:()=>{calls.driven++;return ()=>calls.stopped++},
    light:()=>calls.lit++,lit:()=>true,resolveColor:()=>[1,0,0,1]}
}

test('completion polling never queries the blocking link status',async()=>{
  const original=globalThis.requestAnimationFrame,frames=[]
  globalThis.requestAnimationFrame=callback=>{frames.push(callback);return frames.length}
  try{
    let complete=false,queries=0
    const gl={isContextLost:()=>false,getProgramParameter:(_program,parameter)=>{
      assert.equal(parameter,0x91B1);queries++;return complete
    }}
    const result=programComplete(gl,{}, {COMPLETION_STATUS_KHR:0x91B1})
    assert.equal(queries,0)
    frames.shift()()
    assert.equal(queries,1)
    complete=true
    frames.shift()()
    assert.equal(await result,true)
    assert.equal(queries,2)
    assert.equal(frames.length,0)
  }finally{globalThis.requestAnimationFrame=original}
})

test('context loss terminates polling without querying or using the program',async()=>{
  const original=globalThis.requestAnimationFrame,frames=[]
  globalThis.requestAnimationFrame=callback=>{frames.push(callback);return frames.length}
  try{
    const gl={isContextLost:()=>true,getProgramParameter:()=>assert.fail('No query after context loss')}
    const result=programComplete(gl,{}, {COMPLETION_STATUS_KHR:0x91B1})
    frames.shift()()
    assert.equal(await result,false)
    assert.equal(frames.length,0)
  }finally{globalThis.requestAnimationFrame=original}
})

test('only still-mounted surfaces attach after compilation',async()=>{
  const start=gate(),ready=backend(),kept={lost:()=>{}},removed={lost:()=>{}}
  const proxy=deferredEngine(start.promise,()=>[0,1,0,1],()=>assert.fail('Successful initialization'))
  proxy.add(kept);proxy.add(kept);proxy.add(removed);proxy.remove(removed)
  proxy.prepare();proxy.wake()
  assert.deepEqual(ready.calls.added,[])
  assert.deepEqual(proxy.resolveColor('red'),[0,1,0,1])
  assert.equal(proxy.lit(kept),false)
  start.resolve(ready);await turn()
  assert.deepEqual(ready.calls.added,[kept])
  assert.equal(ready.calls.prepared,1)
  assert.deepEqual(proxy.resolveColor('red'),[1,0,0,1])
  assert.equal(proxy.lit(kept),true)
  proxy.remove(kept)
  assert.deepEqual(ready.calls.removed,[kept])
})

test('cancelled drivers stay cancelled and live drivers keep their disposer',async()=>{
  const start=gate(),ready=backend()
  const proxy=deferredEngine(start.promise,()=>[0,0,0,1],()=>{})
  proxy.drive(()=>true)()
  const stop=proxy.drive(()=>true)
  start.resolve(ready);await turn()
  assert.equal(ready.calls.driven,1)
  stop()
  assert.equal(ready.calls.stopped,1)
})

test('a failed program releases queued surfaces and remains in fallback',async()=>{
  const start=gate();let lost=0,failed=0
  const proxy=deferredEngine(start.promise,()=>[0,0,0,1],()=>failed++)
  const view={lost:()=>lost++}
  proxy.add(view);proxy.drive(()=>true)
  start.resolve(null);await turn()
  assert.equal(lost,1);assert.equal(failed,1)
  assert.equal(proxy.lit(view),false)
  assert.doesNotThrow(()=>proxy.drive(()=>true)())
  assert.deepEqual(proxy.resolveColor('black'),[0,0,0,1])
})

test('initialization rejection follows the same fallback path',async()=>{
  const original=console.warn;let warnings=0,failed=0,lost=0
  console.warn=()=>warnings++
  try{
    const proxy=deferredEngine(Promise.reject(new Error('compile failed')),()=>[0,0,0,1],()=>failed++)
    proxy.add({lost:()=>lost++})
    await turn()
    assert.equal(warnings,1);assert.equal(failed,1);assert.equal(lost,1)
  }finally{console.warn=original}
})
