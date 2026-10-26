import {test} from 'node:test';
import assert from 'node:assert/strict';
import {petState,taskNotice} from './pet-state.js';
test('pet reflects actual engine and task state',()=>{
 assert.equal(petState({phase:'off'}),'sleeping');assert.equal(petState({phase:'starting'}),'starting');
 assert.equal(petState({phase:'ready'}),'ready');assert.equal(petState({phase:'ready',activity:{busyUntil:2000}},{},1000),'working');
 assert.equal(petState({phase:'ready',activity:{busyUntil:500}},{},1000),'ready');
 assert.equal(petState({phase:'off'},{active:true,checkedAt:1000},2000),'working');
 assert.equal(petState({phase:'off'},{active:true,checkedAt:1000},20000),'sleeping');assert.equal(petState({phase:'error'}),'error');
 assert.equal(petState({phase:'stopping'}),'waiting');
});
test('only a real active-to-final transition produces a task notice',()=>{
 assert.equal(taskNotice(null,{id:'a',status:'review'}),null);
 assert.equal(taskNotice({id:'a',status:'running'},{id:'b',status:'review'}),null);
 assert.equal(taskNotice({id:'a',status:'review'},{id:'a',status:'review'}),null);
 assert.equal(taskNotice({id:'a',status:'running'},{id:'a',status:'review'}),'review');
 assert.equal(taskNotice({id:'a',status:'running'},{id:'a',status:'error'}),'error');
 assert.equal(taskNotice({id:'a',status:'running'},{id:'a',status:'cancelled'}),null);
});
