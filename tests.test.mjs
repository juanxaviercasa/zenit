import test from 'node:test';
import assert from 'node:assert/strict';
import {equal,issueSession,validSession,tunnelOrigin,publicState} from './security.js';
import worker,{KaggleEngine} from './worker.js';

function engine(){
 const data=new Map();
 const ctx={storage:{get:async k=>structuredClone(data.get(k)),put:async(k,v)=>{data.set(k,structuredClone(v))}},blockConcurrencyWhile:fn=>fn()};
 const env={ADMIN_PASSWORD:'a-long-password-for-tests',SESSION_SECRET:'a'.repeat(40),KAGGLE_API_TOKEN:'test-only',KAGGLE_KERNEL:'owner/jarvis-test',APP_ORIGIN:'https://jarvis.example.com'};
 return {e:new KaggleEngine(ctx,env),data,env};
}
test('signed login sessions expire and reject altered cookies',async()=>{
 const key='s'.repeat(40),token=await issueSession(key,1000);
 assert.equal(await validSession('jarvis_session='+token,key,1001),true);
 assert.equal(await validSession('jarvis_session='+token+'1',key,1001),false);
 assert.equal(await validSession('jarvis_session='+token,key,1000+12*3600000),false);
 assert.equal(await validSession('jarvis_session='+token,'other'.repeat(10),1001),false);
 assert.equal(await equal('abc','abc'),true);assert.equal(await equal('abc','abd'),false);
});
test('tunnel callback refuses credentials, redirects, IPs and arbitrary hosts',()=>{
 assert.equal(tunnelOrigin('https://test-tunnel.trycloudflare.com'),'https://test-tunnel.trycloudflare.com');
 for(const url of ['http://a.trycloudflare.com','https://example.com','https://a.trycloudflare.com.evil.com','https://127.0.0.1','https://a.trycloudflare.com:8080','https://user@a.trycloudflare.com','https://a.trycloudflare.com/path'])assert.throws(()=>tunnelOrigin(url));
});
test('status never leaks tunnel or session keys',()=>{
 const s=publicState({phase:'ready',key:'secret',origin:'hidden',runId:'private',models:['coder']});
 assert.deepEqual(Object.keys(s).sort(),['message','models','phase','startedAt']);
});
test('front end is available while engine routes require login and same-origin writes',async()=>{
 const {env}=engine();env.ASSETS={fetch:async()=>new Response('frontend')};
 env.ENGINE={idFromName:()=>1,get:()=>({fetch:async()=>new Response('engine')})};
 assert.equal(await (await worker.fetch(new Request('https://jarvis.example.com/'),env)).text(),'frontend');
 assert.equal((await worker.fetch(new Request('https://jarvis.example.com/api/start',{method:'POST',headers:{Origin:'https://evil.example'}}),env)).status,403);
 assert.equal((await worker.fetch(new Request('https://jarvis.example.com/api/start',{method:'POST',headers:{Origin:'https://jarvis.example.com'}}),env)).status,401);
});
test('simultaneous starts submit only one private GPU job',async()=>{
 const {e,data}=engine();let count=0;
 e.kaggle=async(method,body)=>{count++;assert.equal(method,'SaveKernel');assert.equal(body.isPrivate,true);assert.equal(body.kernelExecutionType,'SAVE_AND_RUN_ALL');assert.ok(body.text.includes('RUN_CONFIG'));await new Promise(r=>setTimeout(r,10));return {}};
 const request=()=>new Request('https://jarvis.example.com/api/start',{method:'POST'});
 await Promise.all([e.fetch(request()),e.fetch(request())]);assert.equal(count,1);
 assert.equal(data.get('session').phase,'starting');
 await e.fetch(request());assert.equal(count,1);
});
test('ambiguous launch errors do not silently submit duplicate GPU jobs',async()=>{
 const {e,data}=engine();let count=0;e.kaggle=async()=>{count++;throw Error('network')};
 const req=()=>new Request('https://jarvis.example.com/api/start',{method:'POST'});
 await e.fetch(req());await e.fetch(req());assert.equal(count,1);assert.equal(data.get('session').phase,'unknown');
});
test('expired callbacks cannot overwrite a new run; valid callback requires reachable health',async()=>{
 const {e,data}=engine();data.set('session',{runId:'new',key:'key',phase:'starting'});
 const request=b=>new Request('https://jarvis.example.com/api/internal/heartbeat',{method:'POST',headers:{Authorization:'Bearer key','Content-Type':'application/json'},body:JSON.stringify(b)});
 assert.equal((await e.fetch(request({runId:'old',phase:'ready'}))).status,409);
 const original=globalThis.fetch;
 try{globalThis.fetch=async()=>new Response('{}');
 const result=await e.fetch(request({runId:'new',phase:'ready',origin:'https://a.trycloudflare.com',models:['qwen-coder']}));
 assert.equal(result.status,200);assert.equal(data.get('session').phase,'ready');
 }finally{globalThis.fetch=original}
});
test('shutdown is delivered to the Kaggle process and acknowledged',async()=>{
 const {e,data}=engine();data.set('session',{runId:'run',key:'key',phase:'ready'});
 await e.fetch(new Request('https://jarvis.example.com/api/disconnect',{method:'POST'}));
 const call=phase=>new Request('https://jarvis.example.com/api/internal/heartbeat',{method:'POST',headers:{Authorization:'Bearer key'},body:JSON.stringify({runId:'run',phase})});
 assert.equal((await (await e.fetch(call('ready'))).json()).stop,true);
 await e.fetch(call('off'));assert.equal(data.get('session').phase,'off');assert.equal(data.get('session').key,undefined);
});
test('late status response cannot overwrite a ready callback',async()=>{
 const {e,data}=engine();data.set('session',{runId:'run',key:'key',phase:'starting',version:2,lastPoll:0});
 e.kaggle=async()=>{data.set('session',{runId:'run',key:'key',phase:'ready',models:['coder'],lastSeen:Date.now()});return {status:'RUNNING'}};
 const response=await e.status();assert.equal((await response.json()).phase,'ready');assert.equal(data.get('session').phase,'ready');
});
test('model/chat calls stay unavailable while Kaggle is off',async()=>{
 const {e}=engine();assert.equal((await e.fetch(new Request('https://jarvis.example.com/api/models'))).status,503);
});

 test('Kaggle status queries use v-prefixed version labels',async()=>{
 const {e,data}=engine();data.set('session',{runId:'run',phase:'starting',version:2,lastPoll:0});
 e.kaggle=async(method,body)=>{assert.equal(method,'GetKernelSessionStatus');assert.equal(body.versionLabel,'v2');return {status:'RUNNING'}};
 await e.status();
 });

test('an unconfirmed start never polls the previous Kaggle execution',async()=>{
 const {e,data}=engine();data.set('session',{runId:'new',phase:'starting',lastPoll:0});
 let calls=0;e.kaggle=async()=>{calls++;return {status:'ERROR'}};
 const result=await (await e.status()).json();
 assert.equal(calls,0);assert.equal(result.phase,'starting');
});

test('temporary tunnel lookup errors preserve startup and request retry',async()=>{
 const {e,data}=engine();data.set('session',{runId:'run',key:'key',phase:'starting'});
 const original=globalThis.fetch;try{globalThis.fetch=async()=>{throw TypeError('DNS pending')};
 const r=await e.fetch(new Request('https://jarvis.example.com/api/internal/heartbeat',{method:'POST',headers:{Authorization:'Bearer key'},body:JSON.stringify({runId:'run',phase:'ready',origin:'https://a.trycloudflare.com',models:['coder']})}));
 assert.equal(r.status,503);assert.equal(data.get('session').phase,'starting');
 }finally{globalThis.fetch=original}
});

test('the public start route supplies the deployed template and ignores client code',async()=>{
 const {env}=engine();let captured;env.ENGINE={idFromName:()=>1,get:()=>({fetch:async req=>{captured=await req.json();return Response.json({phase:'starting'})}})};
 const cookie='jarvis_session='+await issueSession(env.SESSION_SECRET);
 const r=await worker.fetch(new Request('https://jarvis.example.com/api/start',{method:'POST',headers:{Cookie:cookie,Origin:'https://jarvis.example.com','Content-Type':'application/json'},body:JSON.stringify({runner:'untrusted-client-code'})}),env);
 assert.equal(r.status,200);assert.ok(captured.runner.includes('registration_deadline'));assert.ok(!captured.runner.includes('untrusted-client-code'));
});

test('Cloudflare probes and chat use manual redirect mode and reject redirects',async()=>{
 const {e,data}=engine();data.set('session',{runId:'run',key:'key',phase:'starting'});
 const original=globalThis.fetch;try{globalThis.fetch=async(url,options)=>{assert.equal(options.redirect,'manual');return new Response('',{status:302,headers:{Location:'https://example.com'}})};
 const r=await e.fetch(new Request('https://jarvis.example.com/api/internal/heartbeat',{method:'POST',headers:{Authorization:'Bearer key'},body:JSON.stringify({runId:'run',phase:'ready',origin:'https://a.trycloudflare.com',models:['coder']})}));
 assert.equal(r.status,503);assert.equal(data.get('session').phase,'starting');
 data.set('session',{runId:'run',key:'key',phase:'ready',lastSeen:Date.now(),origin:'https://a.trycloudflare.com'});
 const chat=await e.fetch(new Request('https://jarvis.example.com/api/chat/completions',{method:'POST',body:JSON.stringify({messages:[{role:'user',content:'Hola'}]})}));
 assert.equal(chat.status,502);
 }finally{globalThis.fetch=original}
});

test('audio transcription accepts bounded audio and protects the tunnel request',async()=>{
 const {e,data}=engine();data.set('session',{runId:'run',key:'key',phase:'ready',lastSeen:Date.now(),origin:'https://a.trycloudflare.com'});
 const original=globalThis.fetch;
 try{
  globalThis.fetch=async(url,options)=>{
   assert.equal(url,'https://a.trycloudflare.com/v1/audio/transcriptions');
   assert.equal(options.redirect,'manual');assert.equal(options.headers.Authorization,'Bearer key');
   assert.equal(options.headers['Content-Type'],'audio/webm');assert.equal(options.body.byteLength,5);
   return Response.json({text:'hola mundo'});
  };
  const ok=await e.fetch(new Request('https://jarvis.example.com/api/audio/transcriptions',{method:'POST',headers:{'Content-Type':'audio/webm'},body:new Uint8Array([1,2,3,4,5])}));
  assert.equal(ok.status,200);assert.equal((await ok.json()).text,'hola mundo');
  const wrong=await e.fetch(new Request('https://jarvis.example.com/api/audio/transcriptions',{method:'POST',headers:{'Content-Type':'text/plain'},body:'audio'}));
  assert.equal(wrong.status,415);
 }finally{globalThis.fetch=original}
});
