import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';

const html=readFileSync(new URL('./index.html',import.meta.url),'utf8');
const script=html.split('// Recording starts only')[1].split('function schedulePoll()')[0];

function setup({supported=true,permission=true,transcript='hola mundo'}={}){
 const nodes={};
 const $=selector=>nodes[selector]??={value:'Borrador',textContent:'',disabled:false,readOnly:false,attrs:{},setAttribute(k,v){this.attrs[k]=v},focus(){}};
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
 const api=async()=>({text:transcript});
 const context=vm.createContext({$,api,busy:false,ready:true,activeProfile:'chat',document:{addEventListener(){}},window:{isSecureContext:true,MediaRecorder:supported?Recorder:undefined,addEventListener(){}},navigator:{mediaDevices},MediaRecorder:supported?Recorder:undefined,Blob,setTimeout});
 vm.runInContext('// Recording starts only'+script,context);
 return {$,instances,tracks,context};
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
