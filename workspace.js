// Separate UI for the persistent workspace. No provider tokens enter the browser.
(() => {
 const $=s=>document.querySelector(s);
 const dialog=document.createElement('dialog');dialog.id='workspaceDialog';
 dialog.innerHTML=`<div class="workspace-heading"><h2>Tu espacio de trabajo</h2><button id="workspaceClose" type="button">Cerrar</button></div>
 <nav class="workspace-tabs" aria-label="Secciones del espacio"><button data-tab="projects">Proyectos</button><button data-tab="connectors">Conectores</button><button data-tab="accounts">Cuentas Kaggle</button><button data-tab="memory">Memoria</button><button data-tab="voice">Conversación por voz</button></nav>
 <p id="workspaceNotice" role="status"></p><div id="workspaceContent"></div>`;
 document.body.append(dialog);
 const style=document.createElement('style');style.textContent=`#workspaceDialog{width:min(900px,95vw);max-width:900px;max-height:90dvh;overflow:auto}#workspaceDialog p{line-height:1.6;color:#b5c3bc}#workspaceDialog input,#workspaceDialog textarea{display:block;width:100%;border:1px solid #43534b;border-radius:8px;padding:12px;margin:12px 0;background:#111719;color:#fff}#workspaceDialog input[type=checkbox]{display:inline;width:auto;margin:0 8px 0 0}#workspaceDialog textarea{min-height:110px}.workspace-heading,.workspace-tabs,.workspace-actions{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.workspace-heading{justify-content:space-between}.workspace-tabs{padding:12px 0;border-bottom:1px solid #35433a}.workspace-tabs button[aria-current=true]{background:#34483a}.workspace-card{border:1px solid #35433a;border-radius:12px;padding:16px;margin-top:14px}.workspace-card h3{margin-top:0}.workspace-card pre{white-space:pre-wrap;overflow-wrap:anywhere;font:13px/1.6 system-ui}.workspace-card small{color:#a7b8ae}.workspace-card a{display:block;margin:10px 0}.connector-files{max-height:260px;overflow:auto;overscroll-behavior:contain;padding-right:8px;scrollbar-width:thin}.workspace-heading{position:sticky;top:0;background:#19201e;z-index:2;padding:8px 0}#workspaceNotice{color:#dfc49d!important}#workspaceButton{font-size:12px}`;document.head.append(style);
 const button=document.createElement('button');button.id='workspaceButton';button.type='button';button.textContent='Espacio de trabajo';$('.tool-row').append(button);
 let tab='projects',timer=null,workspace=null,voicePeer=null,voiceStream=null,voiceAudio=null,voiceStarting=false,voiceSocket=null,voiceContext=null,voiceNode=null,voiceSources=new Set(),voiceNext=0,voiceActivity=null; 
 async function api(path,options={}){const res=await fetch(path,{...options,headers:{'Content-Type':'application/json',...options.headers}});const data=await res.json();if(!res.ok)throw Error(data.detail||'No se pudo completar la operación');return data}
 function notice(message){$('#workspaceNotice').textContent=message}
 function node(tag,text){const el=document.createElement(tag);el.textContent=text;return el}
 function action(text,fn){const el=node('button',text);el.type='button';el.onclick=async()=>{el.disabled=true;try{await fn()}catch(e){notice(e.message)}finally{el.disabled=false}};return el}
 function card(title,text){const el=document.createElement('section');el.className='workspace-card';el.append(node('h3',title));if(text)el.append(node('p',text));$('#workspaceContent').append(el);return el}
 async function refresh(){clearTimeout(timer);$('#workspaceContent').replaceChildren();notice('');for(const b of dialog.querySelectorAll('[data-tab]'))b.setAttribute('aria-current',String(b.dataset.tab===tab));try{workspace=await api('/api/workspace');await ({projects,connectors,accounts,tasks,memory,voice})[tab]()}catch(e){notice(e.message)}}
 document.addEventListener('jarvis-open-workspace',e=>{tab=e.detail.tab;dialog.showModal();refresh().then(()=>{if(e.detail.create)dialog.querySelector('input[aria-label="Nombre del proyecto"]')?.focus()})});
 button.onclick=()=>{dialog.showModal();refresh()};$('#workspaceClose').onclick=()=>dialog.close();dialog.addEventListener('close',()=>{clearTimeout(timer);stopVoice()});
 for(const b of dialog.querySelectorAll('[data-tab]'))b.onclick=()=>{tab=b.dataset.tab;refresh()};
 async function projects(){
  const section=card('Proyectos guardados en Cloudflare','Guarda y recupera conversaciones desde cualquier dispositivo. El historial local solo cambia cuando eliges cargar un proyecto. Los archivos y resultados multimedia no se incluyen en esta copia.');
  const name=document.createElement('input');name.placeholder='Nombre del proyecto';name.maxLength=100;name.setAttribute('aria-label','Nombre del proyecto');section.append(name,action('Crear proyecto',async()=>{await api('/api/projects',{method:'POST',body:JSON.stringify({name:name.value})});await refresh()}));
  const {projects:items}=await api('/api/projects');for(const project of items){const row=card(project.name);row.append(action('Guardar historial actual',async()=>{await api('/api/projects/'+project.id+'/conversations',{method:'PUT',body:JSON.stringify({conversations:window.JarvisWorkspace.getConversations()})});notice('Conversaciones guardadas en Cloudflare.')}),action('Cargar conversaciones',async()=>{const result=await api('/api/projects/'+project.id+'/conversations');if(!result.conversations.length){notice('Este proyecto todavía no tiene conversaciones.');return}if(confirm('¿Combinar las conversaciones de este proyecto con las de este navegador?')){window.JarvisWorkspace.importConversations(result.conversations);notice('Conversaciones recuperadas.')}}))}
 }
 async function accounts(){
  card('Cuentas del equipo','Verificación de credenciales realizada al configurar. No comprueba la cuota disponible en tiempo real. Cada motor conserva su notebook y su cuenta; puede enlazar los datasets públicos de la cuenta principal sin copiarlos. Por ahora hay una sola sesión de inferencia activa.');
  for(const item of workspace.team||[]){const section=card(item.username,item.role);section.append(node('p',item.configured&&item.credentialVerified?'Credencial configurada y validada':'Credencial pendiente de verificar'),node('p',item.gpuVerified?'GPU utilizada en pruebas anteriores':'GPU pendiente de comprobar'),node('p',item.datasetsObserved===null?'Inventario no comprobado':'Datasets propios devueltos por la consulta: '+item.datasetsObserved),node('p','Perfiles asignados: '+(item.profiles?.join(', ')||'Reserva / adaptador pendiente')));if(item.notebook)section.append(node('p','Notebook privado: '+item.notebook));}
 }
 async function connectors(){
  for(const [id,title,detail]of [['github','GitHub','Consulta tus repositorios públicos. Esta conexión no solicita permiso para escribir código ni acceder a repositorios privados.'],['drive','Google Drive','Accede a los archivos creados o autorizados para JARVIS. Puedes guardar la conversación actual como texto.']]){
   const status=workspace.connections[id],section=card(title,detail);section.append(node('p',status.connected?'Cuenta conectada':status.configured?'Lista para conectar':'Falta registrar la aplicación OAuth del proveedor'));
   section.append(action(status.connected?'Volver a autorizar':'Conectar cuenta',async()=>{const {url}=await api('/api/connectors/'+id+'/authorize',{method:'POST',body:'{}'});window.location.assign(url)}));
   if(status.connected){section.append(action('Desconectar',async()=>{await api('/api/connectors/'+id+'/disconnect',{method:'POST',body:'{}'});await refresh()}),action('Ver contenido',async()=>{const {files}=await api('/api/connectors/'+id+'/files');const list=document.createElement('div');list.className='connector-files';if(!files.length)list.append(node('p','No hay archivos visibles para esta aplicación.'));for(const file of files){const url=file.url&&new URL(file.url);if(url?.protocol==='https:'){const link=node('a',file.name);link.href=url.href;link.target='_blank';link.rel='noopener noreferrer';list.append(link)}else list.append(node('p',file.name))}section.append(list)}));
    if(id==='drive')section.append(action('Guardar conversación actual en Drive',async()=>{const chat=window.JarvisWorkspace.getCurrent();if(!chat?.messages.length)throw Error('Primero abre una conversación con mensajes.');await api('/api/connectors/drive/upload',{method:'POST',body:JSON.stringify({name:chat.title+'.txt',text:chat.messages.map(m=>(m.role==='user'?'Tú':'JARVIS')+': '+m.content).join('\n\n')})});notice('Conversación guardada en Drive.')}));
   }
  }
 }
 async function memory(){
  const section=card('Lo que JARVIS recuerda','Los recuerdos se guardan en Cloudflare. Tú eliges qué añadir y borrar; no se extraen datos automáticamente de tus conversaciones.');
  const label=document.createElement('label'),enabled=document.createElement('input');enabled.type='checkbox';enabled.checked=localStorage.getItem('jarvis-use-memory')==='true';enabled.onchange=()=>localStorage.setItem('jarvis-use-memory',String(enabled.checked));label.append(enabled,document.createTextNode('Incluir estos recuerdos como contexto en mis mensajes'));section.append(label);
  const text=document.createElement('textarea');text.maxLength=2000;text.placeholder='Por ejemplo: prefiero explicaciones en español y desarrollo con Python.';text.setAttribute('aria-label','Nuevo recuerdo');section.append(text,action('Guardar recuerdo',async()=>{await api('/api/memory',{method:'POST',body:JSON.stringify({text:text.value})});await refresh()}));
  if(workspace.oracleConfigured){section.append(action('Guardar también en Mem0',async()=>{await api('/api/semantic-memory',{method:'POST',body:JSON.stringify({text:text.value})});notice('Recuerdo guardado en Mem0, en Oracle.')}),action('Buscar en Mem0',async()=>{const result=await api('/api/semantic-memory/search',{method:'POST',body:JSON.stringify({text:text.value})});const list=card('Resultados semánticos');for(const item of result.results||[])list.append(node('p',item.memory||item.text||''));if(!result.results?.length)list.append(node('p','Sin resultados.'))}))}
  const {memories}=await api('/api/memory');for(const item of memories){const row=card('Recuerdo',item.text);row.append(action('Borrar',async()=>{await api('/api/memory/'+item.id,{method:'DELETE'});await refresh()}))}
 }
 async function tasks(){
  const section=card('Agentes y tareas','Planifica un objetivo, realiza una tarea en el navegador de Oracle o programa en un contenedor independiente. Enciende antes el perfil de conversación de Kaggle.');
  if(!workspace.oracleConfigured){section.append(node('p','Pendiente: instalar el servicio en Oracle y enlazarlo con Cloudflare.'));return}
  const health=await api('/api/agents/health');section.append(node('small','Oracle conectado · '+Object.entries(health.versions||{}).map(([k,v])=>k+' '+(v||'no instalado')).join(' · ')));
  const kind=document.createElement('select');kind.setAttribute('aria-label','Tipo de agente');for(const [id,title]of [['plan','Planificar'],['browser','Navegador · Browser Use'],['coding','Programar · OpenHands']]){const option=node('option',title);option.value=id;kind.append(option)}
  const prompt=document.createElement('textarea');prompt.maxLength=10000;prompt.placeholder='Describe el objetivo, los sitios o el repositorio y lo que consideras un resultado correcto.';prompt.setAttribute('aria-label','Objetivo de la tarea');
  const recipes=[
   {name:'Personalizada',kind:'plan',text:''},
   {name:'Plan de proyecto',kind:'plan',text:'Prepara un plan para: [objetivo]. Incluye dependencias, pasos pequeños, riesgos y criterios verificables. No afirmes haber ejecutado acciones.'},
   {name:'Investigar una página',kind:'browser',text:'Consulta únicamente [URL pública]. Resume los hechos relevantes sobre [tema], cita las URLs consultadas y distingue hechos de inferencias. No envíes formularios ni modifiques datos. Si no encuentras evidencia, indícalo.'},
   {name:'Crear y probar código',kind:'coding',text:'Crea en /workspace una solución para: [objetivo]. Incluye instrucciones de uso y pruebas relevantes. Ejecuta las pruebas y reporta sus resultados reales. No publiques ni despliegues nada.'},
   {name:'Revisar código',kind:'coding',text:'Revisa este código: [código o URL de repositorio público]. Prioriza fallos reproducibles y explica cómo comprobarlos. Si necesitas archivos o acceso que no tienes, indícalo. No publiques cambios.'}
  ];
  const recipe=document.createElement('select');recipe.setAttribute('aria-label','Receta de tarea');recipes.forEach((item,i)=>{const option=node('option',item.name);option.value=String(i);recipe.append(option)});
  recipe.onchange=()=>{const item=recipes[Number(recipe.value)];kind.value=item.kind;prompt.value=item.text};
  const model=document.createElement('select');model.setAttribute('aria-label','Modelo del agente');for(const [value,title]of [['auto','Automático según tarea'],['hermes-agent:latest','Hermes · agente general'],['qwen-coder:latest','Qwen · programación'],['qwen-chat:latest','Qwen · conversación']]){const option=node('option',title);option.value=value;model.append(option)}
  const confirmed=document.createElement('input');confirmed.type='checkbox';const label=document.createElement('label');label.append(confirmed,document.createTextNode('Autorizo las acciones descritas para esta tarea. No incluyas compras, publicaciones ni borrados que no quieras realizar.'));
  section.append(document.createElement('br'),recipe,kind,model,prompt,label,document.createElement('br'),action('Iniciar tarea',async()=>{const engine=await api('/api/status');if(engine.phase!=='ready'||engine.profile!==(kind.value==='coding'?'coding':kind.value==='browser'?'browser':'chat'))throw Error('Espera a que el especialista correspondiente esté conectado en Kaggle.');const job=await api('/api/tasks',{method:'POST',body:JSON.stringify({kind:kind.value,model:model.value,prompt:prompt.value,confirmed:confirmed.checked})});prompt.value='';notice('Tarea creada: '+job.id);await updateTasks()}));
  const list=document.createElement('div');list.id='workspaceTasks';$('#workspaceContent').append(list);await updateTasks();
 }
 async function updateTasks(){
  if(!dialog.open||tab!=='tasks')return;clearTimeout(timer);
  try{const result=await api('/api/tasks');const list=$('#workspaceTasks');if(!list)return;list.replaceChildren();for(const task of result.tasks||[]){const row=document.createElement('section');row.className='workspace-card';row.append(node('h3',task.prompt.slice(0,100)),node('p',task.status+' · '+task.stage));for(const event of (task.events||[]).slice(-5))row.append(node('small',event.text),document.createElement('br'));if(task.model)row.append(node('small',task.model+' · '+task.routingReason),document.createElement('br'));if(task.metrics)row.append(node('p','Cola: '+(task.metrics.queueMs/1000).toFixed(1)+' s · Ejecución: '+(task.metrics.durationMs/1000).toFixed(1)+' s · Pasos reportados: '+task.metrics.reportedSteps));row.append(action('Exportar registro JSON',()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(task,null,2)],{type:'application/json'}));const link=node('a','Registro');link.href=url;link.download='jarvis-task-'+task.id+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}));if(task.result)row.append(node('pre',task.result));if(task.artifact){const download=node('a','Descargar proyecto ZIP');download.href='/api/tasks/'+task.id+'/artifact';download.download='jarvis-project.zip';row.append(download)}if(['queued','running'].includes(task.status))row.append(action('Cancelar tarea',async()=>{await api('/api/tasks/'+task.id+'/cancel',{method:'POST',body:'{}'});await updateTasks()}));list.append(row)}if((result.tasks||[]).some(t=>['queued','running'].includes(t.status)))timer=setTimeout(updateTasks,4000)}catch(e){notice(e.message)}
 }
 async function voice(){
  const section=card('Hablar con JARVIS','Conversación de audio mediante Pipecat: Whisper reconoce tu voz, tu modelo de Kaggle responde y Kokoro genera la voz. El audio no se guarda como archivo.');
  section.append(node('p','Necesita el servicio de Oracle activo, el perfil de conversación encendido en Kaggle y el servicio de voz activo. El modelo responde por turnos; la primera respuesta puede tardar en cargar.'));
  section.append(action('Iniciar conversación por voz',startVoice),action('Terminar llamada',()=>{stopVoice();notice('Llamada terminada.')}));
  if(voicePeer)section.append(node('p','Hay una llamada iniciada. Puedes terminarla aquí o cerrar este panel.'));
 }
 function stopVoice(){clearInterval(voiceActivity);voiceActivity=null;voicePeer?.close();voicePeer=null;const socket=voiceSocket;voiceSocket=null;socket?.close();voiceNode?.disconnect();voiceNode=null;voiceStream?.getTracks().forEach(t=>t.stop());voiceStream=null;for(const source of voiceSources){try{source.stop()}catch{}}voiceSources.clear();voiceContext?.close().catch(()=>{});voiceContext=null;voiceNext=0;if(voiceAudio){voiceAudio.remove();voiceAudio=null}}
 async function startVoice(){
  if(voiceSocket||voiceStarting)return;voiceStarting=true;
  try{
   const health=await api('/api/agents/health');if(!health.voiceEnabled)throw Error('Activa Pipecat en Oracle antes de iniciar la llamada.');
   const status=await api('/api/status');if(status.phase!=='ready'||status.profile!=='chat')throw Error('Enciende el especialista correspondiente en Kaggle antes de llamar.');
   voiceStream=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true}});
   voiceContext=new AudioContext({sampleRate:16000});await voiceContext.resume();await voiceContext.audioWorklet.addModule('/voice-capture.js');
   const socket=new WebSocket(location.origin.replace(/^http/,'ws')+'/api/voice/ws');voiceSocket=socket;socket.binaryType='arraybuffer';
   let listening=false;
   socket.onmessage=e=>{
    if(socket!==voiceSocket)return;
    if(typeof e.data==='string'){const event=JSON.parse(e.data);if(event.type==='ready'){listening=true;voiceActivity=setInterval(()=>api('/api/activity',{method:'POST',body:'{}'}).catch(()=>{}),30000);notice('JARVIS está escuchando. Puedes hablar.')}else if(event.type==='status')notice(event.text);else if(event.type==='interrupt'){for(const source of voiceSources){try{source.stop()}catch{}}voiceSources.clear();voiceNext=0}return}
    if(!voiceContext)return;const pcm=new Int16Array(e.data),buffer=voiceContext.createBuffer(1,pcm.length,24000),channel=buffer.getChannelData(0);for(let i=0;i<pcm.length;i++)channel[i]=pcm[i]/32768;
    const source=voiceContext.createBufferSource();source.buffer=buffer;source.connect(voiceContext.destination);voiceSources.add(source);source.onended=()=>voiceSources.delete(source);voiceNext=Math.max(voiceNext,voiceContext.currentTime);if(voiceNext-voiceContext.currentTime>8){source.disconnect();voiceSources.delete(source);return}source.start(voiceNext);voiceNext+=buffer.duration;
   };
   await new Promise((resolve,reject)=>{socket.onopen=resolve;socket.onerror=()=>reject(Error('No se pudo conectar el audio con Oracle.'));socket.onclose=()=>reject(Error('El servicio cerró la conexión de voz.'))});
   if(socket!==voiceSocket)return;
   socket.onclose=()=>{stopVoice();notice('Llamada terminada.')};socket.onerror=()=>{stopVoice();notice('Se perdió la conexión de audio.')};
   const input=voiceContext.createMediaStreamSource(voiceStream);voiceNode=new AudioWorkletNode(voiceContext,'jarvis-pcm');voiceNode.port.onmessage=e=>{if(listening&&socket.readyState===WebSocket.OPEN&&socket.bufferedAmount<64000)socket.send(e.data)};input.connect(voiceNode);voiceNode.connect(voiceContext.destination);notice('Preparando la voz en Oracle…');
  }catch(e){stopVoice();throw e}finally{voiceStarting=false}
 }
 window.addEventListener('pagehide',stopVoice);
})();
