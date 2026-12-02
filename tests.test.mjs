import test from 'node:test';
import assert from 'node:assert/strict';
import {equal,issueSession,validSession,tunnelOrigin,publicState} from './security.js';
import worker,{KaggleEngine} from './worker.js';
import {profiles} from './catalog.js';

test('document extraction uses authenticated Oracle without requiring a GPU session',async()=>{
 const {e,data}=engine(),original=globalThis.fetch;
 e.env.AGENT_BRIDGE_URL='https://oracle.example';e.env.AGENT_BRIDGE_TOKEN='bridge-private';
 const request=(type='application/pdf',body='%PDF-test')=>new Request('https://jarvis.example.com/api/documents/extract',{method:'POST',headers:{'Content-Type':type},body});
 assert.equal((await e.fetch(request('application/pdf','x'.repeat(8000001)))).status,413);
 try{globalThis.fetch=async(url,options)=>{assert.equal(url,'https://oracle.example/v1/documents/extract');assert.equal(options.headers.Authorization,'Bearer bridge-private');assert.equal(options.redirect,'manual');return Response.json({text:'document text',truncated:false})};
 const response=await e.fetch(request());assert.equal(response.status,200);assert.equal((await response.json()).text,'document text');
 }finally{globalThis.fetch=original}
});

test('starting a media profile binds only its allowlisted dataset and server template',async()=>{
 const {e,data}=engine();let launch;
 e.kaggle=async(_,body)=>{launch=body;return {versionNumber:2}};
 await e.start({profile:'image'});
 assert.deepEqual(launch.datasetDataSources,profiles.image.datasets);
 assert.equal(data.get('session').profile,'image');assert.ok(launch.text.includes('MEDIA_SOURCE='));
 await assert.rejects(engine().e.start({profile:'constructor'}));
});

test('media routes require login and restrict profiles and executable templates',async()=>{
 const {env}=engine();let forwarded;
 env.ENGINE={idFromName:()=>1,get:()=>({fetch:async r=>{if(r.method==='GET')return Response.json({phase:'off'});forwarded=await r.json();return Response.json({ok:true})}})};
 const cookie='jarvis_session='+await issueSession(env.SESSION_SECRET);
 const request=body=>new Request(env.APP_ORIGIN+'/api/start',{method:'POST',headers:{Origin:env.APP_ORIGIN,Cookie:cookie,'Content-Type':'application/json'},body:JSON.stringify(body)});
 assert.equal((await worker.fetch(request({profile:'image',media:'MALICIOUS_CLIENT_SOURCE'}),env)).status,200);
 assert.equal(forwarded.profile,'image');assert.ok(!forwarded.media.includes('MALICIOUS_CLIENT_SOURCE'));
 assert.equal((await worker.fetch(request({profile:'constructor'}),env)).status,400);
 assert.equal((await worker.fetch(new Request(env.APP_ORIGIN+'/api/media/jobs'),env)).status,401);
});

test('media result stays authenticated and streams only expected output types',async()=>{
 const {e,data}=engine(),original=globalThis.fetch;
 data.set('session',{phase:'ready',profile:'image',lastSeen:Date.now(),origin:'https://a.trycloudflare.com',key:'private'});
 const url='https://jarvis.example.com/api/media/jobs/'+'a'.repeat(32)+'/result';
 try{
  globalThis.fetch=async(url,options)=>{assert.equal(options.headers.Authorization,'Bearer private');assert.equal(options.redirect,'manual');return new Response(new Uint8Array([1,2,3]),{headers:{'Content-Type':'image/png'}})};
  const result=await e.fetch(new Request(url));assert.equal(result.status,200);assert.equal(result.headers.get('Cache-Control'),'no-store');assert.equal((await result.arrayBuffer()).byteLength,3);
  globalThis.fetch=async()=>new Response('unsafe',{headers:{'Content-Type':'text/html'}});
  assert.equal((await e.fetch(new Request(url))).status,502);
  globalThis.fetch=async()=>new Response(null,{status:302,headers:{Location:'https://evil.example'}});
  assert.equal((await e.fetch(new Request(url))).status,502);
 }finally{globalThis.fetch=original}
});

test('media rejects oversized prompts and chat session does not route generation',async()=>{
 const {e,data}=engine();data.set('session',{phase:'ready',profile:'image',lastSeen:Date.now()});
 const request=()=>new Request('https://jarvis.example.com/api/media/jobs',{method:'POST',body:'x'.repeat(20001)});
 assert.equal((await e.fetch(request())).status,413);
 data.set('session',{phase:'ready',profile:'chat',lastSeen:Date.now()});assert.equal((await e.fetch(request())).status,409);
});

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
 assert.deepEqual(Object.keys(s).sort(),['activity','compute','message','models','phase','profile','startedAt']);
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
 const {env}=engine();let captured;env.ENGINE={idFromName:()=>1,get:()=>({fetch:async req=>{if(req.method==='GET')return Response.json({phase:'off'});captured=await req.json();return Response.json({phase:'starting'})}})};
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

test('specialists bind separate dataset groups and require complete team credentials',async()=>{
 assert.equal(profiles.chat.datasets.length,1);assert.ok(!profiles.chat.datasets[0].includes('coder'));
 assert.ok(profiles.coding.datasets.every(x=>x.includes('coder')));
 assert.ok(profiles.browser.datasets.every(x=>x.includes('hermes')));
 const {e}=engine();e.env.KAGGLE_API_TOKEN_CODING='team-secret';
 await assert.rejects(e.start({profile:'coding'}),/token y notebook/);
 const {e:complete,data}=engine();complete.env.KAGGLE_API_TOKEN_CODING='team-secret';complete.env.KAGGLE_KERNEL_CODING='team-owner/private-coder';let launch;
 complete.kaggle=async(_,body)=>{launch=body;return {versionNumber:1}};
 await complete.start({profile:'coding'});assert.equal(launch.slug,'team-owner/private-coder');assert.deepEqual(launch.datasetDataSources,profiles.coding.datasets);assert.equal(data.get('session').pool,'CODING');assert.ok(!launch.text.includes('team-secret'));
});

test('idle shutdown ignores status polling, preserves busy work and waits for off acknowledgement',async()=>{
 const {e,data}=engine();const now=Date.now();data.set('session',{runId:'idle-test',key:'idle-key',phase:'ready',profile:'chat',origin:'https://a.trycloudflare.com',lastSeen:now,startedAt:now-1000000,lastActivity:now-901000,idleSeconds:900,models:['coder']});
 const beat=busy=>new Request('https://jarvis.example.com/api/internal/heartbeat',{method:'POST',headers:{Authorization:'Bearer idle-key','Content-Type':'application/json'},body:JSON.stringify({runId:'idle-test',phase:'ready',origin:'https://a.trycloudflare.com',models:['coder'],busy})});
 await e.status();assert.equal(data.get('session').lastActivity,now-901000);
 assert.equal((await(await e.heartbeat(beat(true))).json()).stop,false);assert.ok(data.get('session').lastActivity>=now);
 const s=data.get('session');s.lastActivity=Date.now()-901000;data.set('session',s);
 assert.equal((await(await e.heartbeat(beat(false))).json()).stop,true);assert.equal(data.get('session').phase,'stopping');
 const request=beat(false);const off=new Request(request.url,{method:'POST',headers:request.headers,body:JSON.stringify({runId:'idle-test',phase:'off'})});await e.heartbeat(off);assert.equal(data.get('session').phase,'off');
});
test('quota refresh caches the result per account and never returns API credentials',async()=>{
 const {e,data}=engine();data.set('session',{pool:null,kernel:'owner/private-engine'});let count=0;e.kaggle=async method=>{assert.equal(method,'GetAcceleratorQuotaStatistics');count++;return {gpuQuota:{timeUsed:'3600s',totalTimeAllowed:'108000s'},quotaRefreshTime:'2026-10-30T00:00:00Z'}};
 const req=()=>new Request('https://jarvis.example.com/api/quota');const first=await(await e.fetch(req())).json();await e.fetch(req());assert.equal(count,1);assert.equal(first.account,'owner');assert.equal(first.gpu.timeUsed,'3600s');assert.ok(!JSON.stringify(first).includes('TOKEN'));
});

test('engine diagnostics fix the notebook, cache per run and never expose raw logs',async()=>{
 const {e,data}=engine();data.set('session',{kernel:'juxacasa/jarvis-image-engine',version:12,runId:'run-one'});let calls=0;
 e.kaggle=async(method,body)=>{calls++;if(method==='GetKernelSessionStatus'){assert.deepEqual(body,{userName:'juxacasa',kernelSlug:'jarvis-image-engine',versionLabel:'v12'});return {status:'COMPLETE'}}assert.equal(method,'ListKernelSessionOutput');assert.deepEqual(body,{userName:'juxacasa',kernelSlug:'jarvis-image-engine'});return {log:'Preparando T5: 10/50 tensores\nKGAT_private_credentials'};};
 const request=()=>new Request('https://jarvis.example.com/api/engine-diagnostics');
 const first=await(await e.fetch(request())).json();assert.equal(first.completed,10);assert.equal(first.executionStatus,'COMPLETE');assert.ok(!JSON.stringify(first).includes('private_credentials'));
 await e.fetch(request());assert.equal(calls,2);
 data.set('session',{kernel:'juxacasa/jarvis-image-engine',version:12,runId:'run-two'});await e.fetch(request());assert.equal(calls,4);
});
test('Kaggle execution status remains available when output logs are unavailable',async()=>{
 const {e,data}=engine();data.set('session',{kernel:'owner/private-engine',version:2,runId:'closed'});
 e.kaggle=async method=>{if(method==='ListKernelSessionOutput')throw Error('not published');return {status:'COMPLETE'}};
 const response=await e.fetch(new Request('https://jarvis.example.com/api/engine-diagnostics'));assert.equal(response.status,200);const value=await response.json();assert.equal(value.executionStatus,'COMPLETE');assert.equal(value.available,false);
});

test('LTX uses the primary account dedicated notebook and owned datasets',async()=>{
 const {e,data}=engine();let launch;
 e.env.KAGGLE_KERNEL_VIDEO_LTX='primary/jarvis-ltx25-audio-video';
 e.env.KAGGLE_API_TOKEN_VIDEO='other-account-token';
 e.kaggle=async(method,body)=>{launch=body;return {versionNumber:4}};
 await e.start({profile:'video_ltx'});
 assert.equal(launch.slug,'primary/jarvis-ltx25-audio-video');
 assert.deepEqual(launch.datasetDataSources,['juanxaviercasa/ltx25-video-audio-core','juanxaviercasa/ltx25-gemma4-int8']);
 assert.equal(data.get('session').pool,null);
 assert.match(launch.text,/def prepare_ltx/);
 assert.equal(launch.isPrivate,true);
});

test('cybersecurity pins the existing 27B checkpoint without changing Coder',async()=>{
 const {e,data}=engine();let launch;e.kaggle=async(method,body)=>{launch=body;return {versionNumber:1}};
 await e.start({profile:'cyber'});
 assert.deepEqual(launch.datasetDataSources,['juanxaviercasa/qwen3-8-uncensored-pentesting-gguf']);
 const encoded=launch.text.match(/base64.b64decode\('([^']+)'\)/)[1];const config=JSON.parse(atob(encoded));
 assert.equal(config.checkpoint.filename,'Qwen3.8-27B-Uncensored-Q4_K_M.gguf');assert.equal(config.checkpoint.bytes,16810714528);
 assert.equal(profiles.coding.checkpoint.bytes,8988111200);assert.equal(data.get('session').profile,'cyber');
});

test('coding candidate pins the existing 9B file without replacing the stable coder',async()=>{
 const {e,data}=engine();let launch;e.kaggle=async(method,body)=>{launch=body;return {versionNumber:1}};
 await e.start({profile:'coding_eval'});
 assert.deepEqual(launch.datasetDataSources,['juanxaviercasa/qwen3-8-uncensored-pentesting-gguf']);
 const config=JSON.parse(atob(launch.text.match(/base64.b64decode\('([^']+)'\)/)[1]));
 assert.equal(config.checkpoint.filename,'Qwen3.8-9B-Distill-uncensored-heretic.Q4_K_M.gguf');
 assert.equal(config.checkpoint.bytes,5780091232);assert.equal(profiles.coding.checkpoint.bytes,8988111200);assert.deepEqual(profiles.coding_eval_14b.checkpoint,profiles.coding.checkpoint);
 assert.equal(data.get('session').profile,'coding_eval');
});

test('27B evaluation pins only the existing large checkpoint',async()=>{
 const {e,data}=engine();let launch;e.kaggle=async(method,body)=>{launch=body;return {versionNumber:1}};
 await e.start({profile:'coding_eval_27b'});
 const config=JSON.parse(atob(launch.text.match(/base64.b64decode\('([^']+)'\)/)[1]));
 assert.equal(config.checkpoint.filename,'Qwen3.8-27B-Uncensored-Q4_K_M.gguf');
 assert.equal(config.checkpoint.bytes,16810714528);
 assert.deepEqual(launch.datasetDataSources,profiles.coding_eval.datasets);
 assert.equal(profiles.coding.checkpoint.bytes,8988111200);assert.equal(data.get('session').profile,'coding_eval_27b');
});

test('coding task gate pairs heavy models with their exact running profile',async()=>{
 const {env}=engine();let active='coding_eval_27b',delivered=0;
 env.ENGINE={idFromName:name=>name,get:name=>({fetch:async r=>{
  if(name==='personal-workspace-v1'){delivered++;return Response.json({accepted:true})}
  return Response.json(new URL(r.url).pathname==='/api/status'?{phase:'ready',profile:active}:{});
 }})};
 const cookie='jarvis_session='+await issueSession(env.SESSION_SECRET);
 const request=model=>new Request(env.APP_ORIGIN+'/api/tasks',{method:'POST',headers:{Origin:env.APP_ORIGIN,Cookie:cookie,'Content-Type':'application/json'},body:JSON.stringify({kind:'coding',model,prompt:'test project',confirmed:true})});
 assert.equal((await worker.fetch(request('qwen-coder-eval-27b:latest'),env)).status,200);
 assert.equal(delivered,1);
 assert.equal((await worker.fetch(request('qwen-coder:latest'),env)).status,409);
 assert.equal((await worker.fetch(request('unknown'),env)).status,400);
 assert.equal(delivered,1);
});

test('27B chat routes through short asynchronous inference requests',async()=>{
 const {e,data}=engine(),original=globalThis.fetch;
 data.set('session',{phase:'ready',profile:'coding_eval_27b',lastSeen:Date.now(),origin:'https://a.trycloudflare.com',key:'private',models:['qwen-coder-eval-27b:latest']});
 try{globalThis.fetch=async(url,o)=>{assert.match(url,/\/v1\/chat\/jobs\/[a-f0-9]{32}$/);assert.equal(o.method,'POST');assert.equal(o.headers.Authorization,'Bearer private');return Response.json({id:url.split('/').at(-1),status:'complete',result:{choices:[{message:{content:'done'}}]}})};
 const r=await e.fetch(new Request('https://jarvis.example.com/api/chat/completions',{method:'POST',body:JSON.stringify({messages:[{role:'user',content:'repair'}]})}));assert.equal(r.status,200);assert.equal((await r.json()).choices[0].message.content,'done');assert.equal(e.generating,false);
 }finally{globalThis.fetch=original}
});

test('agent heartbeat maintains a short lease only while tasks are active',async()=>{
 const {e,data,env}=engine();let activity;
 env.AGENT_BRIDGE_TOKEN='bridge';env.ENGINE={idFromName:()=>1,get:()=>({fetch:async r=>{if(new URL(r.url).pathname==='/api/activity')activity=await r.json();return Response.json({ok:true})}})};
 for(const busy of [true,false]){const r=await worker.fetch(new Request(env.APP_ORIGIN+'/api/internal/agents/heartbeat',{method:'POST',headers:{Authorization:'Bearer bridge'},body:JSON.stringify({origin:'https://oracle.trycloudflare.com',busy})}),env);assert.equal(r.status,200);assert.deepEqual(activity,busy?{leaseSeconds:60}:{releaseLease:true})}
 data.set('session',{phase:'ready',lastActivity:123,busyUntil:9999});await e.fetch(new Request(env.APP_ORIGIN+'/api/activity',{method:'POST',body:JSON.stringify({releaseLease:true})}));assert.equal(data.get('session').lastActivity,123);assert.equal(data.get('session').busyUntil,null);
});

test('explicit closure reconciliation refuses active or recent ambiguous sessions',async()=>{
 const {e,data}=engine();const req=()=>new Request('https://jarvis.example.com/api/reconcile',{method:'POST'});
 data.set('session',{runId:'a',phase:'unknown',kernel:'owner/engine',startedAt:Date.now()});let calls=0;
 e.kaggle=async()=>{calls++;return {status:'RUNNING'}};
 assert.equal((await e.fetch(req())).status,409);assert.equal(calls,0);
 data.get('session').startedAt=Date.now()-180000;
 assert.equal((await e.fetch(req())).status,409);assert.equal(data.get('session').phase,'unknown');
});
test('explicit reconciliation clears a terminal latest session without submitting work',async()=>{
 const {e,data}=engine();data.set('session',{runId:'a',phase:'unknown',kernel:'owner/engine',startedAt:Date.now()-180000,key:'private',origin:'https://a.trycloudflare.com'});
 e.kaggle=async(method,body)=>{assert.equal(method,'GetKernelSessionStatus');assert.deepEqual(body,{userName:'owner',kernelSlug:'engine'});return {status:'COMPLETE'}};
 const response=await e.fetch(new Request('https://jarvis.example.com/api/reconcile',{method:'POST'}));
 assert.equal(response.status,200);assert.equal(data.get('session').phase,'off');assert.equal(data.get('session').key,undefined);
});
test('reconciliation does not overwrite a concurrent ready callback',async()=>{
 const {e,data}=engine();data.set('session',{runId:'a',phase:'unknown',kernel:'owner/engine',startedAt:Date.now()-180000});
 e.kaggle=async()=>{data.set('session',{runId:'a',phase:'ready'});return {status:'COMPLETE'}};
 assert.equal((await e.fetch(new Request('https://jarvis.example.com/api/reconcile',{method:'POST'}))).status,409);assert.equal(data.get('session').phase,'ready');
});
test('launch rejection reports an allowlisted reason without exposing provider response',async()=>{
 const {e,data}=engine(),original=globalThis.fetch;
 try{globalThis.fetch=async()=>new Response('GPU quota exhausted. private-secret-value',{status:400});
 await e.start({profile:'coding_eval_27b'});
 assert.match(data.get('session').message,/HTTP 400/);assert.match(data.get('session').message,/cuota/);
 assert.ok(!data.get('session').message.includes('private-secret-value'));assert.equal(data.get('session').phase,'unknown');
 }finally{globalThis.fetch=original}
});

test('cyber uses an explicitly assigned notebook and existing team credential pool',async()=>{const {e,data}=engine();e.env.KAGGLE_API_TOKEN_CODING='existing-team-credential';e.env.KAGGLE_TOKEN_POOL_CYBER='CODING';e.env.KAGGLE_KERNEL_CYBER='team-owner/private-cyber';let launch;const original=globalThis.fetch;globalThis.fetch=async(url,options)=>{launch={url,headers:options.headers,body:JSON.parse(options.body)};return Response.json({versionNumber:1})};try{await e.start({profile:'cyber'});assert.equal(launch.headers.Authorization,'Bearer existing-team-credential');assert.equal(launch.body.slug,'team-owner/private-cyber');assert.equal(data.get('session').pool,'CODING');assert.equal(data.get('session').profile,'cyber')}finally{globalThis.fetch=original}});

test('public quota endpoint uses the assigned credential pool for cyber',async()=>{
 const cookie='jarvis_session='+await issueSession('test-session-secret'.repeat(3));
 const env={APP_ORIGIN:'https://jarvis.example.com',SESSION_SECRET:'test-session-secret'.repeat(3),ADMIN_PASSWORD:'test-password'.repeat(3),KAGGLE_API_TOKEN:'main-test-token',KAGGLE_KERNEL:'main/private',KAGGLE_KERNEL_CYBER:'quota-team/private-cyber',KAGGLE_TOKEN_POOL_CYBER:'VIDEO',KAGGLE_API_TOKEN_VIDEO:'existing-video-token',ENGINE:{idFromName:()=>0,get:()=>({fetch:async()=>Response.json({profile:'cyber',compute:{account:'quota-team'}})})}};
 const original=globalThis.fetch;let called=false,observed;
 globalThis.fetch=async(url,options)=>{called=true;observed={url,authorization:options.headers.Authorization};return Response.json({gpuQuota:{timeUsed:'0s',totalTimeAllowed:'108000s'}})};
 try{const response=await worker.fetch(new Request(env.APP_ORIGIN+'/api/quota',{headers:{Cookie:cookie}}),env);assert.equal(response.status,200,JSON.stringify({called,observed,body:await response.clone().text()}));assert.equal((await response.json()).account,'quota-team');assert.equal(called,true);assert.equal(observed.authorization,'Bearer existing-video-token');assert.match(String(observed.url),/GetAcceleratorQuotaStatistics$/)}finally{globalThis.fetch=original}
});

test('team quota uses only registered accounts and does not launch compute',async()=>{
 const {env}=engine();env.ENGINE={idFromName:()=>0,get:()=>({fetch:async()=>Response.json({profile:'chat'})})};env.KAGGLE_TEAM_REGISTRY=JSON.stringify([{id:'cuenta_3',username:'registered-team-three'}]);env.KAGGLE_TEAM_3_API_TOKEN='team-three-existing';const cookie='jarvis_session='+await issueSession(env.SESSION_SECRET);let called=0;const original=globalThis.fetch;
 globalThis.fetch=async(url,options)=>{called++;assert.match(String(url),/GetAcceleratorQuotaStatistics$/);assert.equal(options.headers.Authorization,'Bearer team-three-existing');return Response.json({gpuQuota:{timeUsed:'0s',totalTimeAllowed:'108000s'}})};
 try{const request=id=>new Request(env.APP_ORIGIN+'/api/quota?account='+encodeURIComponent(id),{headers:{Cookie:cookie}});const response=await worker.fetch(request('cuenta_3'),env);assert.equal(response.status,200);const body=await response.json();assert.equal(body.account,'registered-team-three');assert.ok(!JSON.stringify(body).includes('team-three-existing'));assert.equal((await worker.fetch(request('cuenta_99'),env)).status,400);assert.equal((await worker.fetch(request('cuenta_6'),env)).status,404);assert.equal(called,1)}finally{globalThis.fetch=original}
});
test('new account 8 quota uses its own credential without starting GPU',async()=>{
 const {env}=engine();env.ENGINE={idFromName:()=>0,get:()=>({fetch:async()=>Response.json({profile:'chat'})})};env.KAGGLE_TEAM_REGISTRY=JSON.stringify([{id:'cuenta_8',username:'registered-team-eight'}]);env.KAGGLE_TEAM_8_API_TOKEN='team-eight-existing';const cookie='jarvis_session='+await issueSession(env.SESSION_SECRET);let called=0;const original=globalThis.fetch;
 globalThis.fetch=async(url,options)=>{called++;assert.match(String(url),/GetAcceleratorQuotaStatistics$/);assert.equal(options.headers.Authorization,'Bearer team-eight-existing');return Response.json({gpuQuota:{timeUsed:'0s',totalTimeAllowed:'108000s'}})};
 try{const request=id=>new Request(env.APP_ORIGIN+'/api/quota?account='+encodeURIComponent(id),{headers:{Cookie:cookie}});const response=await worker.fetch(request('cuenta_8'),env);assert.equal(response.status,200);const body=await response.json();assert.equal(body.account,'registered-team-eight');assert.ok(!JSON.stringify(body).includes('team-eight-existing'));assert.equal((await worker.fetch(request('cuenta_99'),env)).status,400);assert.equal((await worker.fetch(request('cuenta_6'),env)).status,404);assert.equal(called,1)}finally{globalThis.fetch=original}
});

test('quota rejection without an accepted version can reconcile a confirmed missing notebook',async()=>{
 const {e,data}=engine();data.set('session',{runId:'rejected',phase:'unknown',kernel:'owner/new-engine',startedAt:Date.now()-180000,lastSeen:0,launchRejection:'quota',key:'runtime-private'});e.kaggle=async()=>{const error=Error('missing');error.kaggleStatus=404;throw error};const response=await e.fetch(new Request('https://jarvis.example.com/api/reconcile',{method:'POST'}));assert.equal(response.status,200);assert.equal(data.get('session').phase,'off');assert.equal(data.get('session').key,undefined);
});

test('missing notebook never clears accepted, contacted or ambiguous launches',async()=>{
 for(const extra of [{version:1},{lastSeen:Date.now()},{launchRejection:undefined}]){const {e,data}=engine();data.set('session',{runId:'ambiguous',phase:'unknown',kernel:'owner/new-engine',startedAt:Date.now()-180000,lastSeen:0,launchRejection:'quota',...extra});e.kaggle=async()=>{const error=Error('missing');error.kaggleStatus=404;throw error};const response=await e.fetch(new Request('https://jarvis.example.com/api/reconcile',{method:'POST'}));assert.equal(response.status,503);assert.equal(data.get('session').phase,'unknown')}
});

test('web search requires login, validates query and uses workspace without GPU',async()=>{
 const {env}=engine();let forwards=0;env.ENGINE={idFromName:()=>0,get:()=>({fetch:async request=>{forwards++;assert.equal(new URL(request.url).pathname,'/api/research/search');assert.deepEqual(await request.json(),{query:'Python docs'});return Response.json({sources:[]})}})};const cookie='jarvis_session='+await issueSession(env.SESSION_SECRET);
 const request=(body,authenticated=true)=>new Request(env.APP_ORIGIN+'/api/research/search',{method:'POST',headers:{Origin:env.APP_ORIGIN,'Content-Type':'application/json',...(authenticated?{Cookie:cookie}:{})},body:JSON.stringify(body)});
 assert.equal((await worker.fetch(request({query:'Python docs'},false),env)).status,401);
 assert.equal((await worker.fetch(request({query:'x'}),env)).status,400);
 assert.equal((await worker.fetch(request({query:'private\nquery'}),env)).status,400);
 assert.equal((await worker.fetch(request({query:' Python docs '}),env)).status,200);assert.equal(forwards,1);
});
