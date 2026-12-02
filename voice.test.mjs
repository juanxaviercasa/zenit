import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const html=readFileSync(new URL('./index.html',import.meta.url),'utf8');
const script=html.split('// Recording starts only')[1].split('function schedulePoll()')[0];

function setup({supported=true,permission=true,transcript='hola mundo',profile='chat',apiHandler=null}={}){
 const nodes={},events=[];
 const $=selector=>nodes[selector]??={value:'Borrador',textContent:'',disabled:false,readOnly:false,attrs:{},setAttribute(k,v){this.attrs[k]=v},focus(){},dispatchEvent(event){this.lastEvent=event}};
 const tracks=[{stopped:false,stop(){this.stopped=true}}];
 const stream={getTracks:()=>tracks};
 const instances=[];
 class Recorder {
  static isTypeSupported(type){return type.startsWith('audio/webm')}
  constructor(input,options){this.stream=input;this.mimeType=options?.mimeType||'audio/webm';this.state='inactive';instances.push(this)}
  start(){this.state='recording'}
  stop(){this.state='inactive';this.ondataavailable?.({data:new Blob(['x'.repeat(700)],{type:this.mimeType})});this.onstop?.()}
 }
 const denied=new Error('denied');Object.defineProperty(denied,'name',{value:'NotAllowedError'});
 const mediaDevices={getUserMedia:async()=>permission?stream:Promise.reject(denied)};
 const api=apiHandler|| (async()=>({text:transcript}));
 const context=vm.createContext({$,api,syncTools(){},busy:false,ready:true,activeProfile:profile,document:{addEventListener(){},dispatchEvent(event){events.push(event);return true}},window:{isSecureContext:true,MediaRecorder:supported?Recorder:undefined,addEventListener(){}},navigator:{mediaDevices},MediaRecorder:supported?Recorder:undefined,Blob,setTimeout,AbortController,CustomEvent,Event});
 vm.runInContext('// Recording starts only'+script,context);
 return {$,instances,tracks,context,events};
}

test('recording stays active until Terminar and appends the Whisper transcript',async()=>{
 const {$,instances,tracks,context}=setup();
 await $('#voice').onclick();
 assert.equal(instances[0].state,'recording');
 assert.equal($('#voice').attrs['aria-pressed'],'true');
 assert.match($('#voiceStatus').textContent,/Grabando/);
 vm.runInContext('syncVoiceAvailability()',context);
 assert.equal($('#voice').disabled,false);
 await $('#voice').onclick();await new Promise(resolve=>setTimeout(resolve,0));
 assert.equal($('#prompt').value,'Borrador hola mundo');
 assert.equal(tracks[0].stopped,true);
 assert.match($('#voiceStatus').textContent,/Dictado listo/);
});

test('permission rejection explains how to recover',async()=>{
 const {$}=setup({permission:false});await $('#voice').onclick();
 assert.match($('#voiceStatus').textContent,/Permite el micrófono/);
 assert.equal($('#voice').attrs['aria-pressed'],'false');
});

test('changing conversation stops recorder and microphone tracks without transcribing',async()=>{
 const {$,instances,tracks,context}=setup();await $('#voice').onclick();
 vm.runInContext('cancelDictation()',context);
 assert.equal(instances[0].state,'inactive');assert.equal(tracks[0].stopped,true);
 assert.equal($('#prompt').value,'Borrador');
});

test('unsupported browser keeps text entry available',()=>{
 const {$}=setup({supported:false});
 assert.equal($('#voice').disabled,true);assert.match($('#voiceStatus').textContent,/no está disponible/);
});

test('attachments accept source files, preserve newlines and reject binary or oversized files',async()=>{
 const node=()=>({value:'chat',files:[],textContent:'',append(){},replaceChildren(){},setAttribute(){}});
 const nodes={},events=[];const $=s=>nodes[s]??=node();
 const context=vm.createContext({$,ready:false,busy:false,activeProfile:'chat',dictation:null,transcribing:false,voiceStarting:false,attachments:[],catalog:[],mediaCache:new Map(),document:{createElement:node,createTextNode:t=>t,addEventListener(){}}});
 const tools=html.split('// Tools and long-running')[1].split('renderHistory();render();connect();')[0];
 vm.runInContext(html.match(/function supportsDictation\(profile\)\{[^\n]+/)[0]+'\n// Tools and long-running'+tools,context);
 $('#files').files=[{name:'test.py',size:20,text:async()=>'print("hello")\n'}];
 await $('#files').onchange();
 const composed=vm.runInContext('composeMessage("Revisa")',context);
 assert.match(composed,/Revisa\n\nArchivo: test.py\n/);assert.ok(composed.includes('print("hello")\n'));
 $('#files').files=[{name:'binary.txt',size:10,text:async()=>'bad\0data'}];await $('#files').onchange();assert.match($('#notice').textContent,/no parece contener texto/);
 $('#files').files=[{name:'big.txt',size:50001,text:async()=>''}];await $('#files').onchange();assert.match($('#notice').textContent,/50 KB/);
 assert.equal(vm.runInContext('attachments.length',context),1);
});


test('coding dictation targets the objective and emits a real input event',async()=>{
 const {$,context,events}=setup({profile:'coding_eval_27b'});const target=$('#goal');target.value='Objetivo';
 await context.window.JarvisDictation.toggle(target);assert.equal(target.readOnly,true);
 await context.window.JarvisDictation.toggle(target);await new Promise(resolve=>setTimeout(resolve,0));
 assert.equal(target.value,'Objetivo hola mundo');assert.equal($('#prompt').value,'Borrador');
 assert.equal(target.readOnly,false);assert.equal(target.lastEvent.type,'input');
 assert.ok(events.some(e=>e.detail?.target===target&&e.detail.recording));
});
test('cancelled transcription cannot write into another draft or stop a new recording',async()=>{
 let release,signal;const pending=new Promise(resolve=>release=resolve);
 const {$,context,instances}=setup({apiHandler:async(_,options)=>{signal=options.signal;return pending}});
 await $('#voice').onclick();await $('#voice').onclick();
 context.window.JarvisDictation.cancel();assert.equal(signal.aborted,true);$('#prompt').value='Nuevo borrador';
 await $('#voice').onclick();release({text:'respuesta antigua'});await new Promise(resolve=>setTimeout(resolve,0));
 assert.equal($('#prompt').value,'Nuevo borrador');assert.equal(instances[1].state,'recording');assert.equal($('#prompt').readOnly,true);
 context.window.JarvisDictation.cancel();
});
test('late microphone permission after cancellation releases the tracks without recording',async()=>{
 const {$,context,tracks,instances}=setup();let release;
 context.navigator.mediaDevices.getUserMedia=()=>new Promise(resolve=>release=resolve);
 const starting=$('#voice').onclick();context.window.JarvisDictation.cancel();
 release({getTracks:()=>tracks});await starting;
 assert.equal(instances.length,0);assert.equal(tracks[0].stopped,true);
});
test('media profiles cannot start a recording',async()=>{
 const {$,context,instances}=setup({profile:'image'});vm.runInContext('syncVoiceAvailability()',context);
 assert.equal($('#voice').disabled,true);await $('#voice').onclick();assert.equal(instances.length,0);
});
test('a pending microphone permission cannot start duplicate recordings',async()=>{
 const {$,context,tracks,instances}=setup();let release,calls=0;
 context.navigator.mediaDevices.getUserMedia=()=>{calls++;return new Promise(resolve=>release=resolve)};
 const first=$('#voice').onclick(),second=$('#voice').onclick();assert.equal(calls,1);
 context.window.JarvisDictation.cancel();release({getTracks:()=>tracks});await Promise.all([first,second]);assert.equal(instances.length,0);
});
test('an error from a cancelled recorder cannot cancel the new recording',async()=>{
 const {$,context,instances}=setup();await $('#voice').onclick();const old=instances[0];
 context.window.JarvisDictation.cancel();await $('#voice').onclick();old.onerror();
 assert.equal(instances[1].state,'recording');assert.equal($('#prompt').readOnly,true);context.window.JarvisDictation.cancel();
});

test('local Desktop dictation works with Kaggle off and never calls its transcription API',async()=>{
 const {$,context,tracks}=setup({apiHandler:()=>{throw Error('Kaggle must not be called')}});
 context.ready=false;context.window.JarvisLocalProvider={selected:()=>true};let calls=0;
 context.window.jarvisDesktop={localTranscribe:async bytes=>{calls++;assert.ok(bytes.byteLength>0);return {text:'voz local'}}};
 vm.runInContext('syncVoiceAvailability()',context);assert.equal($('#voice').disabled,false);
 await $('#voice').onclick();await $('#voice').onclick();await new Promise(r=>setTimeout(r,0));
 assert.equal(calls,1);assert.equal($('#prompt').value,'Borrador voz local');assert.equal(tracks[0].stopped,true);
});
