import {test} from 'node:test';
import assert from 'node:assert/strict';
import {runInferenceJob} from './inference-jobs.js';
const id='a'.repeat(32),origin='https://x.trycloudflare.com';
test('long inference uses short authenticated requests and preserves a lost POST receipt',async()=>{
 let time=0,calls=0,posts=0;
 const result=await runInferenceJob(origin,'private',{messages:[{role:'user',content:'repair'}]},{id,now:()=>time,wait:async ms=>{time+=ms},fetcher:async(url,o)=>{
  calls++;assert.equal(url,origin+'/v1/chat/jobs/'+id);assert.equal(o.headers.Authorization,'Bearer private');assert.equal(o.redirect,'manual');
  if(o.method==='POST'){posts++;assert.equal(JSON.parse(o.body).stream,false);if(posts===1)throw Error('lost receipt');return Response.json({id,status:'running'},{status:202})}
  if(time<120000)return Response.json({id,status:'running'});
  return Response.json({id,status:'complete',result:{choices:[{message:{content:'done'}}]}});
 }});
 assert.equal(result.status,200);assert.equal((await result.json()).choices[0].message.content,'done');assert.equal(posts,2);assert.ok(calls>10&&calls<=45);assert.ok(time>=120000);
});
test('transient poll failure resumes same job without resubmission',async()=>{
 let n=0,posts=0;
 const r=await runInferenceJob(origin,'key',{}, {id,wait:async()=>{},fetcher:async(_,o)=>{if(o.method==='POST'){posts++;return Response.json({id,status:'running'},{status:202})}if(++n===1)return new Response('bad gateway',{status:502});return Response.json({id,status:'complete',result:{ok:true}})}});
 assert.equal(posts,1);assert.deepEqual(await r.json(),{ok:true});
});
test('bounded polling reports model errors, expiry, mismatched identity and deadline',async()=>{
 for(const [response,status] of [[Response.json({id,status:'error',code:400,detail:'context'},{}),400],[Response.json({detail:'expired'},{status:404}),404],[Response.json({id:'b',status:'running'}),502]]){
  const r=await runInferenceJob(origin,'key',{}, {id,fetcher:async()=>response,wait:async()=>{}});assert.equal(r.status,status);
 }
 let t=0;const r=await runInferenceJob(origin,'key',{}, {id,now:()=>t,timeoutMs:4000,wait:async ms=>{t+=ms},fetcher:async()=>Response.json({id,status:'running'})});assert.equal(r.status,504);
});

test('poll budget stays below free Worker external subrequest limit',async()=>{
 let calls=0;const r=await runInferenceJob(origin,'key',{}, {id,now:()=>0,wait:async()=>{},fetcher:async()=>{calls++;return Response.json({id,status:'running'})}});assert.equal(calls,45);assert.equal(r.status,504);
});

test('completed POST receipt is recovered by GET on the same identifier',async()=>{
 let methods=[];const r=await runInferenceJob(origin,'key',{}, {id,wait:async()=>{},fetcher:async(_,o)=>{methods.push(o.method);return Response.json(o.method==='POST'?{id,status:'complete'}:{id,status:'complete',result:{ok:true}})}});assert.deepEqual(methods,['POST','GET']);assert.deepEqual(await r.json(),{ok:true});
});
