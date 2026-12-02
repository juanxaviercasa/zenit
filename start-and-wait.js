(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.JarvisEngineGate=api})(typeof globalThis==='object'?globalThis:this,()=>{
 async function waitForEngine({profile,getState,start,subscribe,signal,timeoutMs=720000,onWaiting=()=>{}}){
  const first=getState();if(first.phase==='ready'&&first.profile===profile)return;
  if(['ready','starting','stopping','unknown'].includes(first.phase)&&first.profile!==profile)throw Error('Hay otro especialista activo. Apágalo antes de encender este perfil.');
  if(['stopping','unknown'].includes(first.phase))throw Error('Espera a confirmar el estado de Kaggle antes de enviar.');
  await new Promise((resolve,reject)=>{let settled=false,timer,unsubscribe=()=>{};
   const finish=error=>{if(settled)return;settled=true;clearTimeout(timer);unsubscribe();signal?.removeEventListener('abort',abort);error?reject(error):resolve()};
   const abort=()=>finish(Object.assign(Error('Espera cancelada. El mensaje sigue en el editor; la IA puede continuar encendida.'),{name:'AbortError'}));
   const receive=s=>{if(settled)return;if(s.profile!==profile&&['starting','ready'].includes(s.phase))return finish(Error('Cambió el especialista; se conservó tu mensaje.'));if(s.profile===profile&&s.phase==='ready')finish();else if(s.phase==='unknown')finish(Error(s.message||'Kaggle no confirmó el arranque. El mensaje se conserva; comprueba la sesión antes de reintentar.'));else if(s.phase==='error')finish(Error(s.message||'No se pudo iniciar la IA. Tu mensaje está conservado.'));else if(s.phase==='stopping')finish(Error('La IA se está apagando; se conservó tu mensaje.'))};
   unsubscribe=subscribe(receive);signal?.addEventListener('abort',abort,{once:true});timer=setTimeout(()=>finish(Error('El arranque superó el tiempo de espera. El mensaje está conservado; consulta el estado de Kaggle.')),timeoutMs);
   if(signal?.aborted)return abort();onWaiting();
   if(['off','error'].includes(first.phase))Promise.resolve().then(()=>{if(!settled)return start()}).then(()=>receive(getState()),finish);else receive(getState());
  });
 }
 return {waitForEngine};
});
