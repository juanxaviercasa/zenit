import {test} from 'node:test';import assert from 'node:assert/strict';
import {normalizeMediaEntry,collectMediaEntries,mergeMediaEntries,filterMediaEntries,driveMediaUrl,mediaLibraryApi} from './media-library.js';
const id='a'.repeat(32),driveId='drive-file-id-123';
const video={id,kind:'video',title:'Campana',model:'LTX-2.5',createdAt:100,driveId,width:640,height:384,frames:97,fps:24,audio:true};
function setup(){const data=new Map();const ctx={blockConcurrencyWhile:fn=>fn(),storage:{list:async({prefix})=>new Map([...data].filter(([key])=>key.startsWith(prefix))),put:async entries=>{for(const [key,value] of Object.entries(entries))data.set(key,structuredClone(value));}}};const call=(method='GET',body)=>mediaLibraryApi(new Request('https://jarvis.example/api/workspace/media',{method,...(body===undefined?{}:{body:JSON.stringify(body)})}),ctx);return {call,data,ctx};}
test('library indexes completed results only, deduplicates and strips credentials and prompts',()=>{
 const media={...video,status:'completed',driveSaved:{id:driveId},prompt:'private prompt',key:'secret',origin:'https://unexpected.test'};
 const entries=collectMediaEntries([{id:'chat-1',title:'Campana',messages:[{model:'LTX-2.5',media},{media},{media:{...media,id:'b'.repeat(32),status:'running'}}]}]);assert.equal(entries.length,1);assert.equal(entries[0].conversationId,'chat-1');assert.equal(entries[0].driveId,driveId);assert.doesNotMatch(JSON.stringify(entries),/private prompt|secret|unexpected/);
});
test('remote-only saved media survives merging and supports kind, text and saved filters',()=>{
 const entries=mergeMediaEntries([],[video,{...video,id:'b'.repeat(32),title:'Bosque',kind:'image',driveId:null,createdAt:200}]);assert.equal(entries.length,2);assert.equal(filterMediaEntries(entries,{kind:'video',query:'ltx',saved:true}).length,1);assert.equal(filterMediaEntries(entries,{query:'ninguno'}).length,0);
 assert.equal(mergeMediaEntries([{...video,driveId:null}],[video])[0].driveId,driveId);
});
test('Drive links are fixed-origin and invalid records cannot store executable URLs',()=>{
 assert.equal(driveMediaUrl('https://evil.test'),null);assert.match(driveMediaUrl(driveId),/^https:\/\/drive.google.com\/file\/d\//);
 for(const bad of [null,{}, {...video,id:{}},{...video,kind:'html'},{...video,driveId:'javascript:alert(1)'}])assert.equal(normalizeMediaEntry(bad,{requireDrive:true}),null);
});
test('cloud metadata upserts persist without a GPU and do not contain media bytes',async()=>{
 const {call,data}=setup();assert.equal((await call('POST',{items:[video]})).status,200);assert.equal((await call('POST',{items:[{...video,title:'Campana actualizada'}]})).status,200);const saved=(await(await call()).json()).items;assert.equal(saved.length,1);assert.equal(saved[0].title,'Campana actualizada');assert.equal(data.size,1);assert.equal((await call('DELETE')).status,405);
});
test('cloud index rejects malformed, oversized, unsaved and excessive entries atomically',async()=>{
 const {call,data}=setup();assert.equal((await call('POST',null)).status,400);assert.equal((await call('POST',{items:[{...video,driveId:null}]})).status,400);assert.equal((await call('POST',{items:Array(51).fill(video)})).status,400);assert.equal(data.size,0);
 for(let i=0;i<500;i++)data.set('media-library:'+i,video);assert.equal((await call('POST',{items:[video]})).status,409);assert.equal(data.size,500);
});

test('music keeps audio metadata and can be filtered without becoming video',()=>{
 const entry=normalizeMediaEntry({...video,kind:'music',duration:2.94,sampleRate:32000});
 assert.equal(entry.kind,'music');assert.equal(entry.duration,2.94);assert.equal(entry.sampleRate,32000);assert.equal(filterMediaEntries([entry],{kind:'music'}).length,1);assert.equal(filterMediaEntries([entry],{kind:'video'}).length,0);
});
