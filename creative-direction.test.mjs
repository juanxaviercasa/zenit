import {test} from 'node:test';
import assert from 'node:assert/strict';
import {buildCreativePrompt} from './creative-direction.js';
test('brief excludes motion for images and includes it for video',()=>{
 const brief={subject:'A bird',scene:'Forest',motion:'Slow pan',kind:'image'};
 assert.equal(buildCreativePrompt(brief),'A bird. Scene: Forest');
 assert.match(buildCreativePrompt({...brief,kind:'video'}),/Slow pan/);
});
test('brief handles empty fields, preserves user text and bounds input',()=>{
 assert.equal(buildCreativePrompt({subject:'  Un retrato  ',style:'acuarela'}),'Un retrato. Visual style: acuarela');
 assert.equal(buildCreativePrompt({subject:'x'.repeat(2000)}).length,1800);
 assert.equal(buildCreativePrompt({}),'');
});
