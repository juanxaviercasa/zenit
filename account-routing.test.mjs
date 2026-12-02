import test from 'node:test';import assert from 'node:assert/strict';import{accountRoutes,chooseAccount}from'./account-routing.js';
const routes=[{id:'cuenta_7'},{id:'cuenta_8'}],good={totalTimeAllowed:'108000s',timeUsed:'0s',timeReserved:'0s'};
test('automatic skips depleted or occupied accounts without starting compute',async()=>{const observed=[];const result=await chooseAccount({routes,quota:async r=>r.id==='cuenta_7'?{...good,timeUsed:'108000s'}:good,reserve:async r=>{observed.push(r.id);return true}});assert.equal(result.route.id,'cuenta_8');assert.deepEqual(observed,['cuenta_8']);const occupied=await chooseAccount({routes,quota:async()=>good,reserve:async r=>r.id==='cuenta_8'});assert.equal(occupied.route.id,'cuenta_8')});
test('manual never changes account and unknown quotas fail closed',async()=>{const r=await chooseAccount({routes,selection:'cuenta_7',quota:async()=>({...good,timeReserved:'108000s'}),reserve:async()=>{throw Error('must not reserve')}});assert.equal(r.status,409);assert.equal((await chooseAccount({routes,selection:'cuenta_9'})).status,400);assert.equal((await chooseAccount({routes,quota:async()=>({}),reserve:async()=>true})).status,409)});
test('only server configured routes with credentials and registered owners are selectable',()=>{const env={KAGGLE_KERNEL:'alice/main',KAGGLE_API_TOKEN:'secret',KAGGLE_TEAM_REGISTRY:JSON.stringify([{id:'cuenta_7',username:'alice'}]),KAGGLE_ACCOUNT_ROUTES:JSON.stringify({coding:[{kernel:'evil/new',pool:'MAIN'},{kernel:'alice/main',pool:'MAIN'}]})};assert.deepEqual(accountRoutes(env,'coding').map(r=>r.id),['cuenta_7'])});

test('CPU music route reserves its account without asking for GPU hours',async()=>{
 let queried=false,reserved=false;const route={id:'cuenta_1',kernel:'owner/music'};
 const result=await chooseAccount({routes:[route],accelerator:'cpu',quota:async()=>{queried=true;throw Error('unused')},reserve:async()=>{reserved=true;return true}});
 assert.equal(queried,false);assert.equal(reserved,true);assert.equal(result.route,route);
 const busy=await chooseAccount({routes:[route],accelerator:'cpu',quota:async()=>{throw Error('unused')},reserve:async()=>false});assert.equal(busy.status,409);
});
