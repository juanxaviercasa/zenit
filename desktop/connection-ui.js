(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.JarvisConnectionUI=api;})(typeof globalThis==='object'?globalThis:this,function(){
 function describe(status){
  if(!status?.authenticated)return {login:true,text:'Desktop utiliza su propia sesión. Pulsa Iniciar sesión para entrar con tu clave habitual.'};
  if(status.phase==='ready'&&['chat','coding','coding_eval','coding_eval_14b','coding_eval_27b','research','browser'].includes(status.profile))return {login:false,text:'IA conectada · especialista '+status.profile+'. Los archivos se envían solo cuando autorizas el contexto.'};
  if(status.phase==='ready')return {login:false,text:'Sesión iniciada · el motor multimedia está activo. Para programar, apágalo y enciende un especialista de texto desde JARVIS web.'};
  return {login:false,text:'Sesión iniciada · motor '+(status.phase||'sin estado')+'. Enciende un especialista de texto desde JARVIS web.'};
 }
 function attach({api,document,window,now=()=>Date.now()}){
  let checkedAt=-Infinity,pending=null;
  const label=document.querySelector('#aiConnection'),login=document.querySelector('#aiLogin');
  async function check(force=false){if(pending||(!force&&now()-checkedAt<30000))return pending;checkedAt=now();pending=(async()=>{try{const state=describe(await api.aiStatus());label.textContent=state.text;login.hidden=!state.login;}catch{label.textContent='No se pudo comprobar la conexión. Puedes volver a intentarlo con Comprobar conexión.';}finally{pending=null;}})();return pending;}
  document.querySelector('#aiStatus').onclick=()=>check(true);
  login.onclick=async()=>{try{await api.web();label.textContent='Completa el acceso en la ventana JARVIS web. Al volver, Desktop comprobará la sesión.';}catch{label.textContent='No se pudo abrir la ventana de acceso. Vuelve a intentarlo.';}};
  window.addEventListener('focus',()=>check());check(true);return {check};
 }
 return {describe,attach};
});
if(typeof document!=='undefined')JarvisConnectionUI.attach({api:window.jarvisLocal,document,window});
