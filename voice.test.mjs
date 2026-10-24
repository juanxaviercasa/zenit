import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
const html=readFileSync(new URL('./index.html',import.meta.url),'utf8');
const script=html.split('// Speech recognition starts only')[1].split('function schedulePoll()')[0];
function setup(supported=true){
 const nodes={};const $=selector=>nodes[selector]??=( {value:'Borrador',textContent:'',disabled:false,readOnly:false,attrs:{},setAttribute(k,v){this.attrs[k]=v},focus(){}} );
 const instances=[];class Recognition {constructor(){instances.push(this)}start(){}stop(){this.onend?.()}abort(){this.aborted=true}}
 const context=vm.createContext({$,busy:false,ready:true,document:{addEventListener(){}},window:{isSecureContext:true,SpeechRecognition:supported?Recognition:undefined,addEventListener(){}}});
 vm.runInContext('// Speech recognition starts only'+script,context);
 return {$,instances,context};
}
test('dictation preserves draft, replaces interim results and permits review before send',()=>{
 const {$,instances} = setup();$('#voice').onclick();const r=instances[0];
 assert.equal(r.lang,'es-PE');assert.equal($('#send').disabled,true);
 r.onresult({results:[[{transcript:'hola'}]]});assert.equal($('#prompt').value,'Borrador hola');
 r.onresult({results:[[{transcript:'hola mundo'}]]});assert.equal($('#prompt').value,'Borrador hola mundo');
 $('#voice').onclick();assert.equal($('#prompt').readOnly,false);assert.equal($('#send').disabled,false);
 assert.match($('#voiceStatus').textContent,/Revisa/);
});
test('permission rejection explains recovery and ends listening',()=>{
 const {$,instances}=setup();$('#voice').onclick();const r=instances[0];r.onerror({error:'not-allowed'});r.onend();
 assert.match($('#voiceStatus').textContent,/Permite el micrófono/);assert.equal($('#voice').attrs['aria-pressed'],'false');
});
test('changing conversation aborts microphone and ignores late results',()=>{
 const {$,instances,context}=setup();$('#voice').onclick();const r=instances[0],late=r.onresult;
 vm.runInContext('cancelDictation()',context);late({results:[[{transcript:'late'}]]});
 assert.equal(r.aborted,true);assert.equal($('#prompt').value,'Borrador');
});
test('unsupported browser keeps text entry available',()=>{
 const {$}=setup(false);assert.equal($('#voice').disabled,true);assert.match($('#voiceStatus').textContent,/no está disponible/);
});
