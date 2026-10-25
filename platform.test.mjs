import test from 'node:test';
import assert from 'node:assert/strict';
import {platform,seal,unseal,bridgeOrigin} from './platform.js';
import worker from './worker.js';
import {issueSession} from './security.js';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

function setup(){
 const data=new Map(),ctx={storage:{get:async k=>structuredClone(data.get(k)),put:async(k,v)=>data.set(k,structuredClone(v)),delete:async k=>data.delete(k)},blockConcurrencyWhile:fn=>fn()};
 const env={APP_ORIGIN:'https://jarvis.example',SESSION_SECRET:'s'.repeat(40),ADMIN_PASSWORD:'long-password-for-tests',KAGGLE_API_TOKEN:'unused',KAGGLE_KERNEL:'owner/engine'};
 const call=(path,method='GET',body)=>platform(new Request(env.APP_ORIGIN+path,{method,body:body===undefined?undefined:JSON.stringify(body)}),ctx,env);
 return {data,ctx,env,call};
}
test('workspace and memories work with Kaggle off, without leaking secrets',async()=>{
 const {call,env,data}=setup();env.GITHUB_CLIENT_SECRET='private-client';
 const item=await(await call('/api/memory','POST',{text:'Prefiero Python'})).json();
 assert.equal((await(await call('/api/memory')).json()).memories[0].text,'Prefiero Python');
 assert.equal((await call('/api/memory','POST',{text:'x'.repeat(2001)})).status,400);
 await call('/api/memory/'+item.id,'DELETE');assert.equal(data.get('memories').length,0);
 const state=await(await call('/api/workspace')).text();assert.ok(!state.includes('private-client'));
});
test('projects persist bounded plain-text histories and reject missing projects',async()=>{
 const {call}=setup();const project=await(await call('/api/projects','POST',{name:'JARVIS'})).json();
 const path='/api/projects/'+project.id+'/conversations';
 const conversations=[{id:'chat1',title:'Prueba',messages:[{role:'user',content:'hola'}]}];
 assert.equal((await call(path,'PUT',{conversations})).status,200);
 assert.deepEqual((await(await call(path)).json()).conversations,conversations);
 assert.equal((await call(path,'PUT',{conversations:[{...conversations[0],messages:[{role:'system',content:'injected'}]}]})).status,400);
 assert.equal((await call('/api/projects/'+crypto.randomUUID()+'/conversations')).status,404);
});
test('connector tokens are authenticated ciphertext; status never exposes them',async()=>{
 const {call,data,env}=setup();const sealed=await seal({access_token:'very-private'},env.SESSION_SECRET);
 assert.ok(!JSON.stringify(sealed).includes('very-private'));assert.equal((await unseal(sealed,env.SESSION_SECRET)).access_token,'very-private');
 await assert.rejects(unseal(sealed,'wrong-secret'));
 data.set('connector:github',sealed);assert.ok(!(await(await call('/api/workspace')).text()).includes('very-private'));
 await call('/api/connectors/github/disconnect','POST',{});assert.equal(data.has('connector:github'),false);
});
test('OAuth uses PKCE, one-use expiring state and fixed callback, and encrypts credentials',async()=>{
 const {call,data,env}=setup();Object.assign(env,{GITHUB_CLIENT_ID:'id',GITHUB_CLIENT_SECRET:'private'});
 const start=await(await call('/api/connectors/github/authorize','POST',{})).json();const url=new URL(start.url);
 assert.equal(url.hostname,'github.com');assert.equal(url.searchParams.get('redirect_uri'),env.APP_ORIGIN+'/api/connectors/github/callback');
 assert.equal(url.searchParams.get('code_challenge_method'),'S256');assert.equal(url.searchParams.get('scope'),'read:user');
 assert.equal((await call('/api/connectors/github/callback?state=wrong&code=code')).status,400);
 const original=globalThis.fetch;let exchanges=0;
 try{globalThis.fetch=async(target,options)=>{exchanges++;assert.equal(target,'https://github.com/login/oauth/access_token');assert.equal(options.redirect,'manual');assert.ok(options.body.get('code_verifier'));return Response.json({access_token:'only-server-side'})};
  const callback='/api/connectors/github/callback?state='+url.searchParams.get('state')+'&code=code';
  assert.equal((await call(callback)).status,303);assert.equal((await call(callback)).status,400);assert.equal(exchanges,1);
  assert.ok(!JSON.stringify(data.get('connector:github')).includes('only-server-side'));
 }finally{globalThis.fetch=original}
});
test('Oracle bridge fails closed, uses fixed HTTPS origin and never follows redirects',async()=>{
 const {call,env}=setup();assert.equal((await call('/api/tasks')).status,503);
 for(const value of ['http://localhost','https://user:pass@example.com','https://example.com/path','https://example.com/?token=secret'])assert.throws(()=>bridgeOrigin({AGENT_BRIDGE_URL:value}));
 Object.assign(env,{AGENT_BRIDGE_URL:'https://agents.example.com',AGENT_BRIDGE_TOKEN:'bridge-secret'});const original=globalThis.fetch;
 try{globalThis.fetch=async(url,options)=>{assert.equal(url,'https://agents.example.com/v1/tasks');assert.equal(options.headers.Authorization,'Bearer bridge-secret');assert.equal(options.redirect,'manual');return new Response(null,{status:302})};assert.equal((await call('/api/tasks')).status,502)}finally{globalThis.fetch=original}
});
test('all new private routes require login; mutations also require same-origin',async()=>{
 const {env}=setup();env.ENGINE={idFromName:()=>1,get:()=>({fetch:async()=>Response.json({ok:true})})};
 for(const path of ['/api/workspace','/api/projects','/api/memory','/api/tasks','/api/agents/health'])assert.equal((await worker.fetch(new Request(env.APP_ORIGIN+path),env)).status,401);
 const cookie='jarvis_session='+await issueSession(env.SESSION_SECRET);
 assert.equal((await worker.fetch(new Request(env.APP_ORIGIN+'/api/memory',{method:'POST',headers:{Cookie:cookie,Origin:'https://evil.example'},body:'{}'}),env)).status,403);
 assert.equal((await worker.fetch(new Request(env.APP_ORIGIN+'/api/workspace',{headers:{Cookie:cookie}}),env)).status,200);
 assert.equal((await worker.fetch(new Request(env.APP_ORIGIN+'/api/internal/llm/chat/completions',{method:'POST',body:'{}'}),env)).status,401);
});

test('inference credential cannot register agents and bridge credential cannot request inference',async()=>{
 const {env}=setup();Object.assign(env,{AGENT_BRIDGE_TOKEN:'bridge-only',AGENT_LLM_TOKEN:'model-only'});
 env.ENGINE={idFromName:()=>1,get:()=>({fetch:async()=>Response.json({ok:true})})};
 const req=(path,token)=>new Request(env.APP_ORIGIN+path,{method:'POST',headers:{Authorization:'Bearer '+token},body:'{}'});
 assert.equal((await worker.fetch(req('/api/internal/agents/heartbeat','model-only'),env)).status,401);
 assert.equal((await worker.fetch(req('/api/internal/llm/chat/completions','bridge-only'),env)).status,401);
 assert.equal((await worker.fetch(req('/api/internal/agents/heartbeat','bridge-only'),env)).status,200);
 assert.equal((await worker.fetch(req('/api/internal/llm/chat/completions','model-only'),env)).status,200);
});

test('voice WebSocket preserves upgrade and authenticates only to configured Oracle origin',async()=>{
 const {ctx,env}=setup();Object.assign(env,{AGENT_BRIDGE_URL:'https://agents.example.com',AGENT_BRIDGE_TOKEN:'private-bridge'});
 const original=globalThis.fetch;
 try{globalThis.fetch=async(url,options)=>{assert.equal(url,'https://agents.example.com/v1/voice/ws');assert.equal(options.headers.Upgrade,'websocket');assert.equal(options.headers.Authorization,'Bearer private-bridge');return new Response('upgraded')};
 const req=new Request(env.APP_ORIGIN+'/api/voice/ws',{headers:{Upgrade:'websocket'}});
 assert.equal(await(await platform(req,ctx,env)).text(),'upgraded');
 assert.equal((await platform(new Request(req.url),ctx,env)).status,426);
 }finally{globalThis.fetch=original}
});

test('microphone worklet resamples and clips PCM without emitting speaker audio',()=>{
 let Processor;const packets=[];
 const context=vm.createContext({sampleRate:48000,AudioWorkletProcessor:class{constructor(){this.port={postMessage:buffer=>packets.push(buffer)}}},registerProcessor:(name,type)=>{assert.equal(name,'jarvis-pcm');Processor=type}});
 vm.runInContext(readFileSync(new URL('./voice-capture.js',import.meta.url),'utf8'),context);
 const capture=new Processor();capture.process([[new Float32Array(960).fill(2)]]);
 assert.equal(packets.length,1);assert.equal(new Int16Array(packets[0]).length,320);assert.ok([...new Int16Array(packets[0])].every(x=>x===32767));
});

test('project editor forwards query and mutations only through authenticated Oracle bridge',async()=>{
 const {ctx,env}=setup();Object.assign(env,{AGENT_BRIDGE_URL:'https://agents.example',AGENT_BRIDGE_TOKEN:'private'});const original=globalThis.fetch,id=crypto.randomUUID();
 try{globalThis.fetch=async(url,options)=>{assert.equal(url,'https://agents.example/v1/tasks/'+id+'/file?path=src%2Fmain.py');assert.equal(options.headers.Authorization,'Bearer private');return Response.json({text:'print(1)'})};
 const response=await platform(new Request(env.APP_ORIGIN+'/api/tasks/'+id+'/file?path=src%2Fmain.py'),ctx,env);assert.equal((await response.json()).text,'print(1)');
 }finally{globalThis.fetch=original}
});
test('browser screenshots are served as private images rather than JSON',async()=>{
 const {ctx,env}=setup();Object.assign(env,{AGENT_BRIDGE_URL:'https://agents.example',AGENT_BRIDGE_TOKEN:'private'});const original=globalThis.fetch;
 try{globalThis.fetch=async()=>new Response('jpeg',{headers:{'Content-Type':'image/jpeg'}});const response=await platform(new Request(env.APP_ORIGIN+'/api/tasks/'+crypto.randomUUID()+'/screen'),ctx,env);assert.equal(response.headers.get('Content-Type'),'image/jpeg');assert.equal(response.headers.get('Cache-Control'),'no-store');assert.equal(await response.text(),'jpeg');
 }finally{globalThis.fetch=original}
});

test('team registry exposes setup status without exposing stored API tokens',async()=>{
 const {call,env}=setup();env.KAGGLE_TEAM_REGISTRY=JSON.stringify([{id:'cuenta_2',username:'team-user',credentialVerified:true,gpuVerified:false}]);env.KAGGLE_TEAM_2_API_TOKEN='never-expose-this-token';
 const response=await(await call('/api/workspace')).text();assert.ok(!response.includes('never-expose-this-token'));const data=JSON.parse(response);assert.equal(data.team[0].configured,true);assert.equal(data.team[0].gpuVerified,false);
});

test('Drive media saves bounded binary content privately without leaking credentials',async()=>{
 const {ctx,env,data}=setup(),original=globalThis.fetch;
 data.set('connector:drive',await seal({access_token:'private-drive-token',expiresAt:Date.now()+3600000},env.SESSION_SECRET));
 const bytes=new Uint8Array([137,80,78,71,13,10,26,10,1,2,3]);let calls=0;
 try{globalThis.fetch=async(url,options)=>{calls++;assert.match(url,/googleapis.com\/upload\/drive/);assert.equal(options.headers.Authorization,'Bearer private-drive-token');assert.equal(options.redirect,'manual');const body=new Uint8Array(await options.body.arrayBuffer());assert.ok(body.length>bytes.length);assert.ok(new TextDecoder().decode(body).includes('"mimeType":"image/png"'));return Response.json({id:'saved-file',name:'image.png',webViewLink:'https://drive.google.com/file/d/saved-file/view'})};
 const request=(body=bytes,type='image/png',length)=>new Request(env.APP_ORIGIN+'/api/connectors/drive/media',{method:'POST',headers:{'Content-Type':type,...(length?{'Content-Length':String(length)}:{})},body});
 const result=await platform(request(),ctx,env);assert.equal(result.status,201);assert.equal((await result.json()).id,'saved-file');
 assert.equal((await platform(request('invalid'),ctx,env)).status,400);
 assert.equal((await platform(request(bytes,'text/html'),ctx,env)).status,415);
 assert.equal((await platform(request(bytes,'image/png',20000001),ctx,env)).status,413);
 assert.equal(calls,1);
 data.delete('connector:drive');assert.equal((await platform(request(),ctx,env)).status,409);
 }finally{globalThis.fetch=original}
});

test('media library routing requires a signed session and checks write origin',async()=>{
 const {env}=setup();const forwarded=[];env.ENGINE={idFromName:name=>name,get:name=>({fetch:async request=>{forwarded.push(name);return Response.json({items:[]})}})};
 const cookie='jarvis_session='+await issueSession(env.SESSION_SECRET),url=env.APP_ORIGIN+'/api/workspace/media';
 assert.equal((await worker.fetch(new Request(url),env)).status,401);
 assert.equal((await worker.fetch(new Request(url,{method:'POST',headers:{Cookie:cookie,Origin:'https://evil.example'},body:'{}'}),env)).status,403);
 assert.equal(forwarded.length,0);
 assert.equal((await worker.fetch(new Request(url,{headers:{Cookie:cookie}}),env)).status,200);assert.deepEqual(forwarded,['personal-workspace-v1']);
});
