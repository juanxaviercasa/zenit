// Local capabilities stay behind the trusted preload; layout adds no remote access.
(() => {
 const $=s=>document.querySelector(s),workspace=$('.workspace'),aside=$('aside');
 document.body.classList.add('chat-desktop');
 const toolbar=document.createElement('div');toolbar.className='workspace-navigation';
 toolbar.innerHTML='<button id="toggleProject" aria-expanded="false">☰ Proyecto</button><span>Programación · archivos en tu equipo</span><button id="showFiles" aria-expanded="false">Archivos</button><button id="closeFile">Cerrar archivo</button>';
 if(window.jarvisLocal.embedded){const close=document.createElement('button');close.textContent='✕ Cerrar panel';close.style.marginLeft='auto';close.onclick=()=>window.jarvisLocal.hidePane();toolbar.append(close);document.addEventListener('keydown',event=>{if(event.key==='Escape'&&!document.querySelector('dialog[open]'))window.jarvisLocal.hidePane()})}workspace.prepend(toolbar);
 const fileTools=workspace.querySelector(':scope > .tools');$('#editor').parentElement.prepend(fileTools);
 const consoleButton=document.createElement('button');consoleButton.textContent='Consola';consoleButton.onclick=()=>$('#console').click();toolbar.append(consoleButton);

 const title=document.createElement('div');title.className='chat-welcome';title.innerHTML='<h1>¿Qué vamos a construir?</h1><p>Describe tu idea o díctala. Revisa los cambios y prueba el resultado aquí.</p>';
 $('#aiPanel').insertBefore(title,$('#aiPanel').firstChild);
 const options=document.createElement('details');options.className='assistant-options';const summary=document.createElement('summary');summary.textContent='Contexto y opciones del proyecto';options.append(summary);
 for(const el of [...$('#aiPanel').children])if(el.matches('label'))options.append(el);
 $('#aiGenerate').before(options);
 $('#aiPrompt').placeholder='Describe lo que quieres crear o mejorar…';$('#aiGenerate').textContent='Enviar al asistente';$('#refresh').textContent='Actualizar listado';$('#refresh').title='Volver a leer los archivos de esta carpeta; no ejecuta la IA';
 const showFiles=enabled=>{workspace.classList.toggle('show-file-pane',enabled);$('#showFiles').setAttribute('aria-expanded',String(enabled));};
 $('#toggleProject').onclick=()=>{const enabled=document.body.classList.toggle('project-visible');$('#toggleProject').setAttribute('aria-expanded',String(enabled));};
 $('#showFiles').onclick=()=>showFiles(!workspace.classList.contains('show-file-pane'));
 $('#closeFile').onclick=guarded(async()=>{await flush();file=null;viewed=null;base=null;modified=false;$('#editor').value='';$('#editor').disabled=true;$('#imagePane').hidden=true;$('#localImage').removeAttribute('src');$('#filename').textContent='Sin archivo abierto';showFiles(false);renderFiles();say('Archivo cerrado; permanece guardado en tu equipo')});
 // Opening a file reveals the optional work pane, never replaces the conversation.
 const originalOpen=openFile;openFile=async name=>{await originalOpen(name);showFiles(true)};
 const toggleAI=$('#aiToggle');toggleAI.textContent='Volver al asistente';toggleAI.onclick=()=>{$('#aiPanel').hidden=false;$('#aiPrompt').focus()};
 $('#aiClose').textContent='Ocultar herramientas';$('#aiClose').onclick=()=>{showFiles(false);$('#terminal').hidden=true;$('#previewPane').hidden=true;document.body.classList.remove('project-visible')};
 aside.setAttribute('aria-label','Explorador del proyecto local');
})();

if(window.jarvisLocal.embedded){document.body.classList.add('embedded-tools');window.addEventListener('desktop-tool',e=>{if(e.detail==='console')document.querySelector('#terminal').hidden=false;if(e.detail==='files'&&document.querySelector('#showFiles').getAttribute('aria-expanded')!=='true')document.querySelector('#showFiles').click()});window.addEventListener('project-refresh',()=>document.querySelector('#refresh').click())}

window.addEventListener('desktop-instruction',e=>{if(typeof e.detail!=='string'||!e.detail.trim()||e.detail.length>2500)return;const submit=document.querySelector('#aiGenerate');if(submit.disabled)return;document.querySelector('#aiPrompt').value=e.detail;document.querySelector('#aiPanel').hidden=false;submit.click()});
