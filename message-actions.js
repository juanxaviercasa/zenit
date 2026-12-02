(function(root){
 let speakingButton=null;
 function stop(){root.speechSynthesis?.cancel();if(speakingButton){speakingButton.textContent='▷';speakingButton.title='Leer en voz alta';speakingButton.setAttribute('aria-label','Leer en voz alta');speakingButton=null}}
 function mount({element,message,retry,canRetry=false,build,canBuild=false,onError=()=>{}}){
  const bar=document.createElement('div');bar.className='message-actions';bar.setAttribute('aria-label','Acciones del mensaje');
  function button(icon,label,action){const b=document.createElement('button');b.type='button';b.textContent=icon;b.title=label;b.setAttribute('aria-label',label);b.onclick=()=>Promise.resolve().then(()=>action(b)).catch(e=>onError(e.message));bar.append(b);return b}
  button('⧉','Copiar mensaje',async b=>{const text=message.taskId?message.content+'\n\n'+(element.querySelector('.coding-task pre')?.textContent||''):message.content;await navigator.clipboard.writeText(text);b.textContent='✓';b.title='Copiado';setTimeout(()=>{if(b.isConnected){b.textContent='⧉';b.title='Copiar mensaje'}},1800)});
  if(message.role==='assistant'){
   if(root.speechSynthesis&&root.SpeechSynthesisUtterance)button('▷','Leer en voz alta',b=>{if(speakingButton===b){stop();return}stop();const text=message.content.replace(/```[\s\S]*?```/g,' Bloque de código omitido. ').replace(/[#*_`]/g,'').slice(0,18000);const utterance=new root.SpeechSynthesisUtterance(text);utterance.lang='es-ES';speakingButton=b;b.textContent='■';b.title='Detener lectura';b.setAttribute('aria-label','Detener lectura');utterance.onend=()=>{if(speakingButton===b)stop()};utterance.onerror=()=>{if(speakingButton===b)stop()};root.speechSynthesis.speak(utterance)});
   if(canRetry)button('↻','Reintentar respuesta',retry);if(canBuild)button('▣','Construir proyecto y preparar vista',build);
  }
  root.JarvisMessageDownloads?.mount(bar,message);element.append(bar);
 }
 root.JarvisMessageActions={mount,stop};root.addEventListener?.('pagehide',stop);
})(globalThis);
