import test from 'node:test';
import assert from 'node:assert/strict';
import {normalizeAgentTools} from './agent-tool-format.js';
const tools=[{function:{name:'file_editor'}}];
const fixture=content=>({choices:[{message:{role:'assistant',content},finish_reason:'stop'}]});
test('agent accepts complete declared JSON tool envelopes and preserves arguments',()=>{
 const r=normalizeAgentTools(fixture('```json\n{"name":"file_editor","arguments":{"file_text":"def sumar(a,b):\\n    return a+b"}}\n```'),tools);
 assert.equal(r.choices[0].finish_reason,'tool_calls');assert.equal(JSON.parse(r.choices[0].message.tool_calls[0].function.arguments).file_text,'def sumar(a,b):\n    return a+b');
});
test('prose, undeclared tools and malformed arguments never become actions',()=>{
 for(const text of ['Ejemplo:\n```json\n{"name":"file_editor","arguments":{}}\n```','```json\n{"name":"delete","arguments":{}}\n```','```json\n{"name":"file_editor","arguments":[]}\n```'])assert.equal(normalizeAgentTools(fixture(text),tools).choices[0].finish_reason,'stop');
});
test('pure JSON sequences preserve quoted braces and reject trailing prose',()=>{
 const text='{"name":"file_editor","arguments":{"file_text":"{ \\\"quoted\\\" }"}}\n{"name":"file_editor","arguments":{"path":"/workspace/test.py"}}';
 const r=normalizeAgentTools(fixture(text),tools);
 assert.equal(r.choices[0].message.tool_calls.length,2);
 assert.equal(JSON.parse(r.choices[0].message.tool_calls[0].function.arguments).file_text,'{ "quoted" }');
 for(const invalid of [text+' listo','{"name":"file_editor","arguments":{',text+'\n{"name":"undeclared","arguments":{}}'])assert.equal(normalizeAgentTools(fixture(invalid),tools).choices[0].finish_reason,'stop');
});

test('length-limited tool text is not upgraded to an executable tool call',()=>{
 const response={choices:[{finish_reason:'length',message:{content:'{"name":"execute","arguments":{"command":"partial"}}'}}]};
 const before=structuredClone(response);assert.deepEqual(normalizeAgentTools(response,[{function:{name:'execute'}}]),before);
});
