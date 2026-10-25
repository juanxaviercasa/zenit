import {test} from 'node:test';
import assert from 'node:assert/strict';
import {summarizeEngineLog} from './engine-diagnostics.js';
test('diagnostics return fixed stages and counts, never raw credentials or prompts',()=>{
 const secret='KGAT_do_not_return_private_values';
 for(const log of ['',secret,'Traceback (most recent call last)\n'+secret,'CUDA out of memory '+secret,'Preparando T5: 12/100 tensores\n'+secret])assert.ok(!JSON.stringify(summarizeEngineLog(log)).includes(secret));
 assert.deepEqual(summarizeEngineLog('Preparando T5: 12/100 tensores'),{available:true,stage:'Conversión del codificador T5',completed:12,total:100});
 assert.equal(summarizeEngineLog('').available,false);
});
test('exception summaries redact configured keys, credential patterns and URLs',()=>{
 const result=summarizeEngineLog('Traceback (most recent call last)\nRuntimeError: failed private-key-value KGAT_abcdef https://signed.example/token',['private-key-value']);
 assert.match(result.error,/RuntimeError/);assert.ok(!result.error.includes('private-key-value'));assert.ok(!result.error.includes('KGAT_'));assert.ok(!result.error.includes('https://'));
});
test('diagnostic file retrieval rejects redirects, unknown hosts and unbounded logs',async()=>{
 const {readEngineDiagnosticFile}=await import('./engine-diagnostics.js');let calls=0;
 const fetcher=async(url,options)=>{calls++;assert.equal(options.redirect,'manual');assert.equal(options.headers,undefined);return new Response('ModuleNotFoundError: missing_dependency');};
 assert.equal(await readEngineDiagnosticFile([{fileName:'comfy.log',url:'http://127.0.0.1/private'}],'image',fetcher),null);
 assert.equal(await readEngineDiagnosticFile([{fileName:'other.txt',url:'https://storage.googleapis.com/other'}],'image',fetcher),null);
 assert.equal(calls,0);
 const files=[{fileName:'comfy.log',url:'https://storage.googleapis.com/log'}];
 assert.equal((await readEngineDiagnosticFile(files,'image',fetcher)).name,'comfy.log');
 assert.equal(await readEngineDiagnosticFile(files,'image',async()=>new Response('x'.repeat(64001))),null);
 assert.equal(await readEngineDiagnosticFile(files,'image',async()=>new Response('',{status:302})),null);
});
test('Kaggle structured log entries are decoded before extracting root exception',()=>{
 const log=JSON.stringify([{stream_name:'stderr',data:'Traceback (most recent call last)\nModuleNotFoundError: missing_dependency\n'},{stream_name:'stderr',data:'RuntimeError: ComfyUI no pudo iniciar. Consulta comfy.log\n'}]);
 assert.equal(summarizeEngineLog(log).error,'ModuleNotFoundError: missing_dependency');
 assert.equal(summarizeEngineLog('[]').available,false);
});
