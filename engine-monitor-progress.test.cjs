const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const elements=new Map(), listeners={}, intervals=[];
function element(){return {hidden:false,disabled:false,textContent:'',className:'',replaceChildren(){},append(){},prepend(){},set innerHTML(v){this.html=v},get innerHTML(){return this.html}}}
const document={hidden:false,head:element(),createElement:element,querySelector(s){if(!elements.has(s))elements.set(s,element());return elements.get(s)},addEventListener(n,f){listeners[n]=f},dispatchEvent(){}};
let calls=0;const context={document,localStorage:{getItem(){return null},setItem(){}},setInterval(fn){intervals.push(fn)},Date,CustomEvent:function(){},fetch:async()=>{calls++;return {ok:true,json:async()=>({stage:'Esperando',executionStatus:'RUNNING',checkedAt:Date.now()})}}};
vm.runInNewContext(fs.readFileSync('engine-monitor.js','utf8'),context);
listeners['jarvis-engine-state']({detail:{phase:'starting',startedAt:Date.now(),message:'Preparando'}});
assert.equal(elements.get('#engineLoading').hidden,false);
intervals[1]();setImmediate(()=>{assert.equal(calls,1);assert.match(elements.get('#engineDiagnosticResult').textContent,/RUNNING/);listeners['jarvis-engine-state']({detail:{phase:'ready',startedAt:Date.now()}});assert.equal(elements.get('#engineLoading').hidden,true);console.log('Progreso y diagnóstico automático comprobados');});
