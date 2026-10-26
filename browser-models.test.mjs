import {test} from 'node:test';import assert from 'node:assert/strict';
import {resolveBrowserModel} from './browser-models.js';
test('browser selection pins the runtime and rejects arbitrary aliases',()=>{
 assert.equal(resolveBrowserModel().profile,'coding_eval_27b');assert.equal(resolveBrowserModel().model,'qwen-coder-eval-27b:latest');
 assert.equal(resolveBrowserModel('hermes-agent:latest').profile,'browser');
 assert.throws(()=>resolveBrowserModel('untrusted'));assert.throws(()=>resolveBrowserModel('qwen-coder:latest'));
});
