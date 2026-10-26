import {test} from 'node:test';
import assert from 'node:assert/strict';
import {codingProfile} from './coding-models.js';
test('coding jobs require the exact specialist instead of falling back to 14B',()=>{
 assert.equal(codingProfile(),'coding');
 assert.equal(codingProfile('qwen-coder-eval:latest'),'coding_eval');
 assert.equal(codingProfile('qwen-coder-eval-27b:latest'),'coding_eval_27b');
 for(const model of ['unknown','hermes-agent:latest',null])assert.throws(()=>codingProfile(model));
});

test('automatic routing uses task scope and preserves explicit selection',async()=>{
 const {recommendCodingModel,resolveCodingModel}=await import('./coding-models.js');
 assert.equal(recommendCodingModel('Explica esta función').profile,'coding_eval');
 assert.equal(recommendCodingModel('Crea una aplicación de inventario con pruebas').profile,'coding');
 assert.equal(recommendCodingModel('Refactoriza este proyecto existente').profile,'coding_eval_27b');
 assert.equal(recommendCodingModel('Corrige a.py, b.py, c.py y d.py').profile,'coding_eval_27b');
 assert.equal(recommendCodingModel('Explica la arquitectura de este monorepo').profile,'coding_eval_27b');
 assert.equal(recommendCodingModel('').profile,'coding');
 assert.equal(resolveCodingModel('qwen-coder:latest','Refactoriza este proyecto existente').profile,'coding');
 assert.equal(recommendCodingModel('Corrige esta función: la prueba independiente falla con True').profile,'coding_eval_27b');
 assert.equal(recommendCodingModel('Repara esta regresión de validación').profile,'coding_eval_27b');
 assert.equal(resolveCodingModel('qwen-coder:latest','Corrige el bug reproducible').profile,'coding');
});
