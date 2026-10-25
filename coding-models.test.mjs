import {test} from 'node:test';
import assert from 'node:assert/strict';
import {codingProfile} from './coding-models.js';
test('coding jobs require the exact specialist instead of falling back to 14B',()=>{
 assert.equal(codingProfile(),'coding');
 assert.equal(codingProfile('qwen-coder-eval:latest'),'coding_eval');
 assert.equal(codingProfile('qwen-coder-eval-27b:latest'),'coding_eval_27b');
 for(const model of ['unknown','hermes-agent:latest',null])assert.throws(()=>codingProfile(model));
});
