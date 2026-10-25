// Device-local text drafts only. Never stores attachments, credentials or results.
const profiles=new Set(['chat','coding','coding_eval','coding_eval_14b','coding_eval_27b','browser','research','cyber','audio','image','video','video_ltx']);
export class DraftStore {
 constructor(storage,now=()=>Date.now()){this.storage=storage;this.now=now;this.prefix='jarvis-draft-v1:';}
 key(profile){if(!profiles.has(profile))throw Error('Perfil de borrador desconocido');return this.prefix+profile;}
 read(profile){const key=this.key(profile);try{const raw=this.storage.getItem(key);if(!raw)return '';const item=JSON.parse(raw);if(typeof item.text!=='string'||item.text.length>10000||!Number.isFinite(item.at)||this.now()-item.at>7*86400000||item.at>this.now()+60000){this.storage.removeItem(key);return '';}return item.text;}catch{return '';}}
 write(profile,text){const key=this.key(profile);if(typeof text!=='string'||text.length>10000)throw Error('El borrador supera 10 000 caracteres');if(!text){this.storage.removeItem(key);return;}this.storage.setItem(key,JSON.stringify({text,at:this.now()}));}
}
if(typeof document!=='undefined'){
 const input=document.querySelector('#prompt'),mode=document.querySelector('#mode');
 let storage;try{storage=new DraftStore(localStorage);}catch{storage=null;}
 if(storage){
  let profile=mode.value,timer=null,failed=false;
  const label=document.createElement('span');label.id='draftStatus';label.style.cssText='display:block;font-size:10px;color:#929b96;margin-top:6px';label.setAttribute('role','status');input.closest('form').append(label);
  function flush(){clearTimeout(timer);try{storage.write(profile,input.value);failed=false;label.textContent=input.value?'Borrador guardado en este navegador · hasta 7 días':'';}catch{if(!failed)label.textContent='No se pudo guardar el borrador en este navegador.';failed=true;}}
  function restore(){const text=storage.read(profile);if(text&&!input.value){input.value=text;label.textContent='Borrador recuperado de este navegador.';}}
  function switchProfile(){if(mode.value===profile)return;flush();input.value='';profile=mode.value;label.textContent='';restore();}
  input.addEventListener('input',()=>{clearTimeout(timer);timer=setTimeout(flush,600);});
  mode.addEventListener('change',switchProfile);
  document.addEventListener('jarvis-profile-selected',switchProfile);
  const original=window.JarvisWorkspace.selectProfile;
  window.JarvisWorkspace.selectProfile=function(...args){flush();const result=original.apply(this,args);switchProfile();return result;};
  input.closest('form').addEventListener('submit',()=>queueMicrotask(flush));
  window.addEventListener('pagehide',flush);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)flush();});
  input.addEventListener('blur',flush);
  restore();
 }
}
