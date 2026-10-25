import {test} from 'node:test';import assert from 'node:assert/strict';
import {readMediaState,waitMediaRetry,videoResultSummary,mediaProgressLabel} from './media-recovery.js';
test('temporary status failures retry the same read without creating another job',async()=>{
 let reads=0;const waits=[],stages=[];const job={id:'same',status:'running'};
 const result=await readMediaState(async()=>{reads++;if(reads<3)throw Object.assign(new Error('gateway'),{status:502});return job;},{wait:async n=>waits.push(n),onRetry:x=>stages.push(x.attempt)});
 assert.equal(result,job);assert.equal(reads,3);assert.deepEqual(waits,[4000,8000]);assert.deepEqual(stages,[1,2]);
});
test('authentication and missing jobs do not retry; exhausted reads remain bounded',async()=>{
 for(const status of [401,403,404]){let calls=0;await assert.rejects(readMediaState(async()=>{calls++;throw Object.assign(new Error('terminal'),{status});},{wait:async()=>assert.fail()}));assert.equal(calls,1);}
 let calls=0;await assert.rejects(readMediaState(async()=>{calls++;throw new TypeError('network');},{wait:async()=>{},retries:2}));assert.equal(calls,3);
});
test('stop interrupts retry waiting and does not leave a timer or request running',async()=>{
 const controller=new AbortController();const waiting=waitMediaRetry(10000,controller.signal);controller.abort();await assert.rejects(waiting,{name:'AbortError'});
 let calls=0;await assert.rejects(readMediaState(async()=>{calls++;},{signal:controller.signal}),{name:'AbortError'});assert.equal(calls,0);
});
test('video details distinguish audio and unknown legacy metadata',()=>{
 assert.match(videoResultSummary({width:640,height:384,frames:97,fps:24,audio:true}),/640 × 384.*4,04 s.*24 fps.*Con audio/);
 assert.match(videoResultSummary({audio:false}),/Sin audio/);assert.doesNotMatch(videoResultSummary({}),/Sin audio|Con audio/);
});

test('video progress never labels the LTX flow model as FLUX',()=>{assert.equal(mediaProgressLabel({kind:'video',audio:true,stage:'Cargando el modelo FLUX en GPU'}),'Cargando el modelo LTX-2.5 en GPU');});
