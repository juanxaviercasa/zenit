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
 const ctx=vm.createContext({busy:false,chats:[],current:null,$:key=>nodes[key],selectedProfile:()=>nodes['#mode'].value==='video'?nodes['#videoEngine'].value:nodes['#mode'].value,cancelDictation(){},clearAttachments(){},render(){},renderHistory(){},rememberProfile(){},syncTools(){},document:{dispatchEvent(){}},CustomEvent:class{constructor(type,options){this.detail=options.detail;}}});
 vm.runInContext('const choose='+source+';choose("video")',ctx);assert.equal(nodes['#mode'].value,'video');assert.equal(nodes['#videoEngine'].value,'video');
 vm.runInContext('choose("video_ltx")',ctx);assert.equal(nodes['#videoEngine'].value,'video_ltx');
});

test('coding opens direct chat instead of restoring an old agent task',async()=>{
 const html=await readFile(new URL('./index.html',import.meta.url),'utf8');const nav=await readFile(new URL('./navigation.js',import.meta.url),'utf8');
 const submit=html.split('\n').find(s=>s.startsWith("$('#form').onsubmit"));
 assert.match(submit,/if\(selectedProfile\(\)==='browser'\)/);
 assert.match(submit,/\['chat','coding','research'/);
 assert.match(nav,/jarvis-preferred-coding-profile/);assert.match(nav,/select\(profile\)/);
});
test('coding chat submits an executable project task and retains its server task id',async()=>{const html=await readFile(new URL('./index.html',import.meta.url),'utf8');assert.match(html,/api\('\/api\/tasks',[\s\S]*?kind:'coding',model:selectedProfile\(\)==='coding_eval_27b'\?'qwen-coder-eval-27b:latest':'qwen-coder:latest'/);assert.match(html,/taskId:job.id/);assert.match(html,/jarvis-coding-project-started/);assert.match(html,/baseTask:previous.taskId/);const module=await readFile(new URL('./coding-chat.js',import.meta.url),'utf8');assert.match(module,/Actividad y terminal/);assert.match(module,/JarvisAppPreview.render/);assert.match(module,/panel.hidden=true/)});
test('rename and delete affect only the selected conversation and preserve other profiles',async()=>{
 const html=await readFile(new URL('./index.html',import.meta.url),'utf8');const rename=html.split('\n').find(x=>x.startsWith('function renameConversation'));const remove=html.split('\n').find(x=>x.startsWith('function deleteConversation'));
 const ctx=vm.createContext({busy:false,chats:[{id:'a',title:'Original',profile:'coding'},{id:'b',title:'Otro',profile:'coding'},{id:'c',title:'Chat',profile:'chat'}],current:{id:'a'},prompt:()=> ' Nuevo nombre ',confirm:()=>false,save(){},render(){},cancelDictation(){},clearAttachments(){},selectedProfile:()=> 'coding',conversationProfile:c=>c.profile,$:()=>({})});
 vm.runInContext(rename+';renameConversation("a")',ctx);assert.equal(vm.runInContext('chats[0].title',ctx),'Nuevo nombre');vm.runInContext(remove+';deleteConversation("a")',ctx);assert.equal(vm.runInContext('chats.length',ctx),3);ctx.confirm=()=>true;vm.runInContext('deleteConversation("a")',ctx);assert.equal(vm.runInContext('current.id',ctx),'b');assert.equal(vm.runInContext('chats.find(c=>c.id==="c").title',ctx),'Chat');
});
