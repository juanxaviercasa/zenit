import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import vm from 'node:vm';
test('sending remains usable if an optional sidebar action is absent',async()=>{
 const html=await readFile(new URL('./index.html',import.meta.url),'utf8');
 const source=html.match(/^function setBusy\(value\)\{[^\n]+/m)?.[0];assert.ok(source);
 const model={},stop={style:{}},newChat={};const nodes={'#model':model,'#stop':stop,'#new':newChat};
 const context={busy:false,ready:true,activeProfile:'chat',syncVoiceAvailability(){},syncTools(){},renderHistory(){},$:selector=>nodes[selector]||null};
 vm.runInNewContext(source+';setBusy(true);',context);assert.equal(context.busy,true);assert.equal(newChat.disabled,true);assert.equal(stop.style.display,'inline-block');
 vm.runInNewContext('setBusy(false);',context);assert.equal(newChat.disabled,false);assert.equal(model.disabled,false);
});
test('conversation profile restoration keeps media and code separate, including legacy history',async()=>{
 const html=await readFile(new URL('./index.html',import.meta.url),'utf8');const source=html.match(/^function conversationProfile\(c\)\{[^\n]+/m)?.[0];assert.ok(source);
 const cases=[[{profile:'coding'},'coding'],[{messages:[{model:'wan22-ti2v-5b',media:{}}]},'video'],[{messages:[{media:{kind:'image'}}]},'image'],[{profile:'constructor',messages:[]},'chat'],[null,'chat']];
 for(const [conversation,expected]of cases)assert.equal(vm.runInNewContext(source+';conversationProfile(input)',{input:conversation}),expected);
});

test('opening a different video profile updates both the task and engine selectors',async()=>{
 const html=await readFile(new URL('./index.html',import.meta.url),'utf8');
 const line=html.split('\n').find(line=>line.trim().startsWith('selectProfile:profile=>'));
 const source=line.trim().replace(/^selectProfile:/,'').replace(/,$/,'');
 const nodes={'#mode':{value:'video_ltx'},'#videoEngine':{value:'video_ltx'}};
 const ctx=vm.createContext({busy:false,chats:[],current:null,$:key=>nodes[key],selectedProfile:()=>nodes['#mode'].value==='video'?nodes['#videoEngine'].value:nodes['#mode'].value,cancelDictation(){},clearAttachments(){},render(){},renderHistory(){},syncTools(){},document:{dispatchEvent(){}},CustomEvent:class{constructor(type,options){this.detail=options.detail;}}});
 vm.runInContext('const choose='+source+';choose("video")',ctx);assert.equal(nodes['#mode'].value,'video');assert.equal(nodes['#videoEngine'].value,'video');
 vm.runInContext('choose("video_ltx")',ctx);assert.equal(nodes['#videoEngine'].value,'video_ltx');
});
