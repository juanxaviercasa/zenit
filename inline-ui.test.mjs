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
