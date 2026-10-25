const {test}=require('node:test'),assert=require('node:assert/strict');
const {describe,attach}=require('./connection-ui.js');
test('connection state distinguishes sign-in from engine availability',()=>{
 assert.equal(describe({authenticated:false}).login,true);
 assert.match(describe({authenticated:true,phase:'ready',profile:'image'}).text,/multimedia/);
 for(const profile of ['coding','coding_eval','coding_eval_27b'])assert.match(describe({authenticated:true,phase:'ready',profile}).text,/IA conectada/);
 assert.match(describe({authenticated:true,phase:'off'}).text,/Sesión iniciada/);
});
test('focus checks are bounded and explicit refresh can detect completed login',async()=>{
 const elements=Object.fromEntries(['aiConnection','aiLogin','aiStatus'].map(id=>['#'+id,{}]));let calls=0,clock=0;const events={};
 const controller=attach({api:{aiStatus:async()=>{calls++;return {authenticated:calls>1,phase:'off'}},web:async()=>{}},document:{querySelector:s=>elements[s]},window:{addEventListener:(name,fn)=>events[name]=fn},now:()=>clock});
 await controller.check();assert.equal(calls,1);assert.equal(elements['#aiLogin'].hidden,false);
 await events.focus();assert.equal(calls,1);
 clock=31000;await events.focus();assert.equal(calls,2);assert.equal(elements['#aiLogin'].hidden,true);
});
