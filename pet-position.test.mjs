import {test} from 'node:test';
import assert from 'node:assert/strict';
import {clampPetPosition} from './pet-position.js';
test('pet stays inside resized viewport and tolerates invalid saved coordinates',()=>{
 assert.deepEqual(clampPetPosition({x:900,y:-20},{width:500,height:400}),{x:410,y:8});
 assert.deepEqual(clampPetPosition({x:NaN,y:Infinity},{width:500,height:400}),{x:410,y:184});
 assert.deepEqual(clampPetPosition({x:0,y:0},{width:40,height:40}),{x:8,y:8});
 const saved={x:40,y:70};assert.deepEqual(clampPetPosition(saved,{width:500,height:400}),saved);assert.deepEqual(saved,{x:40,y:70});
});
