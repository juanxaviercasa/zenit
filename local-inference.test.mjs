import test from 'node:test';import assert from 'node:assert/strict';import {localPlatform} from './local-platform.js';
test('local text inference is opt-in, isolated from commands and revocable',async()=>{
 const data=new Map(),ctx={storage:{get:async k=>data.get(k),put:async(k,v)=>data.set(k,structuredClone(v)),delete:async k=>data.delete(k)},blockConcurrencyWhile:f=>f()};
 const call=(route,method='GET',body,token,enabled=false)=>localPlatform(new Request('https://j.test/api/local/'+route,{method,headers:{...(token?{Authorization:'Bearer '+token}:{}),...(enabled?{'X-Jarvis-Local-Model':'enabled'}:{})},...(body?{body:JSON.stringify(body)}:{})}),ctx);
 const {token}=await(await call('pair','POST',{name:'PC'})).json();const messages=[{role:'user',content:'Hola'}];assert.equal((await call('inference','POST',{messages})).status,409);
 await call('agent/poll','GET',null,token,true);const created=await call('inference','POST',{messages});assert.equal(created.status,202);const {id}=await created.json();assert.equal(data.get('local:jobs'),undefined);
 assert.equal((await call('agent/inference/poll')).status,401);let polled=await(await call('agent/inference/poll','GET',null,token,true)).json();assert.equal(polled.job.id,id);assert.deepEqual(polled.job.messages,messages);
 assert.equal((await(await call('agent/inference/poll','GET',null,token,true)).json()).job,null);
 assert.equal((await call('agent/inference/result','POST',{id,status:'completed',content:'Hola!',model:'local'},token,true)).status,200);assert.equal((await(await call('inference/'+id)).json()).content,'Hola!');assert.equal(data.get('local:inference')[0].messages,undefined);
 assert.equal((await call('inference','POST',{messages:[{role:'tool',content:'execute'}]})).status,400);await call('revoke','POST',{});assert.equal((await call('agent/inference/poll','GET',null,token,true)).status,401);
});
