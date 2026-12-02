// Metadata only. Media bytes remain in Drive or the active Kaggle session.
const kinds=new Set(['image','video','music']);
export function normalizeMediaEntry(value,{requireDrive=false}={}){
 if(!value||typeof value.id!=='string'||!/^[a-f0-9]{32}$/.test(value.id)||!kinds.has(value.kind))return null;
 const driveId=typeof value.driveId==='string'&&/^[A-Za-z0-9_-]{10,200}$/.test(value.driveId)?value.driveId:null;
 if(requireDrive&&!driveId)return null;
 const entry={id:value.id,kind:value.kind,title:typeof value.title==='string'?value.title.slice(0,160):'Archivo generado',model:typeof value.model==='string'?value.model.slice(0,100):'',createdAt:Number.isFinite(value.createdAt)&&value.createdAt>0&&value.createdAt<=8640000000000000?value.createdAt:0,driveId};
 if(typeof value.conversationId==='string'&&value.conversationId.length<=100)entry.conversationId=value.conversationId;
 for(const key of ['width','height','frames','fps','duration','sampleRate'])if(Number.isFinite(value[key])&&value[key]>0&&value[key]<=100000)entry[key]=value[key];
 if(typeof value.audio==='boolean')entry.audio=value.audio;
 return entry;
}
export function collectMediaEntries(conversations){
 const entries=new Map();
 for(const c of conversations||[])for(const m of c.messages||[]){const media=m.media;if(media?.status!=='completed')continue;const entry=normalizeMediaEntry({...media,title:c.title,conversationId:c.id,model:m.model||media.model,driveId:media.driveSaved?.id});if(entry)entries.set(entry.id,entry);}
 return [...entries.values()].sort((a,b)=>b.createdAt-a.createdAt);
}
export function mergeMediaEntries(local,remote){
 const entries=new Map();
 for(const item of [...remote,...local]){const entry=normalizeMediaEntry(item);if(!entry)continue;const prior=entries.get(entry.id);entries.set(entry.id,{...prior,...entry,driveId:entry.driveId||prior?.driveId||null});}
 return [...entries.values()].sort((a,b)=>b.createdAt-a.createdAt);
}
export function filterMediaEntries(entries,{kind='all',query='',saved=false}={}){
 const q=query.trim().toLocaleLowerCase('es');
 return entries.filter(e=>(kind==='all'||e.kind===kind)&&(!saved||e.driveId)&&(!q||(e.title+' '+e.model).toLocaleLowerCase('es').includes(q)));
}
export function driveMediaUrl(id){return /^[A-Za-z0-9_-]{10,200}$/.test(id||'')?'https://drive.google.com/file/d/'+encodeURIComponent(id)+'/view':null;}
export async function mediaLibraryApi(request,ctx){
 const reply=(data,status=200)=>Response.json(data,{status,headers:{'Cache-Control':'no-store'}});
 if(request.method==='GET'){const records=await ctx.storage.list({prefix:'media-library:',limit:500});return reply({items:[...records.values()].map(v=>normalizeMediaEntry(v,{requireDrive:true})).filter(Boolean)});}
 if(request.method!=='POST')return reply({detail:'Método no permitido'},405);
 const raw=await request.text();if(raw.length>60000)return reply({detail:'Índice demasiado grande'},413);
 let body;try{body=JSON.parse(raw)}catch{return reply({detail:'JSON inválido'},400)}
 if(!body||!Array.isArray(body.items)||body.items.length>50)return reply({detail:'Envía hasta 50 archivos por lote'},400);
 const items=body.items.map(v=>normalizeMediaEntry(v,{requireDrive:true}));if(items.some(v=>!v))return reply({detail:'Archivo o referencia de Drive inválidos'},400);
 return ctx.blockConcurrencyWhile(async()=>{
  const records=await ctx.storage.list({prefix:'media-library:',limit:501});
  for(const item of items)records.set('media-library:'+item.id,item);
  if(records.size>500)return reply({detail:'La biblioteca admite hasta 500 archivos guardados'},409);
  if(items.length)await ctx.storage.put(Object.fromEntries(items.map(v=>['media-library:'+v.id,v])));
  return reply({saved:items.length});
 });
}
if(typeof document!=='undefined'){
 const $=s=>document.querySelector(s),make=(tag,text)=>{const n=document.createElement(tag);if(text)n.textContent=text;return n;};
 let syncPromise=null,syncDirty=false;
 async function sync(){
  if(syncPromise)return syncPromise;
  syncPromise=(async()=>{const local=collectMediaEntries(window.JarvisWorkspace.getMediaRecords()),saved=local.filter(e=>e.driveId);
   for(let i=0;i<saved.length;i+=50){const response=await fetch('/api/workspace/media',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({items:saved.slice(i,i+50)})});if(!response.ok)throw Error('No se pudo sincronizar el índice. Tus archivos siguen en Drive.');}
   const response=await fetch('/api/workspace/media');if(!response.ok)throw Error('No se pudo consultar la biblioteca de Cloudflare.');return mergeMediaEntries(local,(await response.json()).items||[]);
  })().finally(()=>{syncPromise=null;if(syncDirty){syncDirty=false;sync().catch(()=>{});}});return syncPromise;
 }
 async function open(dialog){
  dialog.replaceChildren();dialog.setAttribute('aria-labelledby','mediaLibraryTitle');
  const head=make('header'),title=make('h2','Biblioteca');title.id='mediaLibraryTitle';const close=make('button','Cerrar');close.type='button';close.setAttribute('aria-label','Cerrar biblioteca');close.onclick=()=>dialog.close();head.append(title,close);
  const note=make('p','El índice de archivos guardados se sincroniza en Cloudflare; las copias permanecen privadas en Drive. Las conversaciones y los resultados temporales pertenecen a este navegador.');
  const controls=make('div');controls.className='library-filters';const search=make('input');search.type='search';search.placeholder='Buscar archivos o modelos';search.setAttribute('aria-label','Buscar en la biblioteca');const kind=make('select');kind.setAttribute('aria-label','Tipo de archivo');for(const [value,label] of [['all','Todos'],['image','Imágenes'],['video','Videos'],['music','Música']]){const o=make('option',label);o.value=value;kind.append(o);}
  const savedLabel=make('label'),saved=make('input');saved.type='checkbox';savedLabel.append(saved,document.createTextNode(' Solo guardados en Drive'));controls.append(search,kind,savedLabel);
  const status=make('p','Sincronizando índice…');status.setAttribute('role','status');const grid=make('div');grid.className='library-grid';
  const history=make('details');history.append(make('summary','Conversaciones de este navegador'));
  for(const conversation of window.JarvisWorkspace.getConversations()){const b=make('button',conversation.title);b.type='button';b.onclick=()=>{try{window.JarvisWorkspace.openConversation(conversation.id);dialog.close()}catch(e){status.textContent=e.message}};history.append(b);}
  dialog.append(head,note,controls,status,grid,history);if(!dialog.open)dialog.showModal();
  let entries=collectMediaEntries(window.JarvisWorkspace.getMediaRecords());const localIds=new Set(window.JarvisWorkspace.getConversations().map(c=>c.id));
  function render(){grid.replaceChildren();const results=filterMediaEntries(entries,{kind:kind.value,query:search.value,saved:saved.checked});for(const item of results){const card=make('article');card.className='library-card';card.append(make('small',item.kind==='music'?'Música':item.kind==='image'?'Imagen':'Video'),make('h3',item.title));const details=[];if(item.kind==='music'&&item.duration)details.push(item.duration+' s');if(item.width&&item.height)details.push(item.width+' × '+item.height);if(item.frames&&item.fps)details.push((item.frames/item.fps).toLocaleString('es',{maximumFractionDigits:2})+' s');if(item.audio===true)details.push('Con audio');if(item.audio===false)details.push('Sin audio');card.append(make('p',details.join(' · ')),make('p',item.model),make('p',item.driveId?'Guardado en Drive':'Resultado temporal de Kaggle'));if(item.createdAt){const time=make('time',new Date(item.createdAt).toLocaleString('es',{dateStyle:'medium',timeStyle:'short'}));time.dateTime=new Date(item.createdAt).toISOString();card.append(time);}
   const url=driveMediaUrl(item.driveId);if(url){const a=make('a','Abrir en Drive');a.href=url;a.target='_blank';a.rel='noopener noreferrer';card.append(a);}
   if(localIds.has(item.conversationId)){const b=make('button','Abrir conversación');b.type='button';b.onclick=()=>{try{window.JarvisWorkspace.openConversation(item.conversationId);dialog.close()}catch(e){status.textContent=e.message}};card.append(b);}grid.append(card);
  }if(!results.length)grid.append(make('p',entries.length?'No hay archivos con esos filtros.':'Todavía no hay imágenes o videos generados en la biblioteca.'));}
  search.oninput=kind.onchange=saved.onchange=render;render();
  try{entries=await sync();if(!dialog.open)return;status.textContent='Índice sincronizado · '+entries.length+' archivos';render();}catch(e){if(dialog.open)status.textContent=e.message+' Mostrando el índice local.';}
 }
 window.JarvisMediaLibrary={open};
 document.addEventListener('jarvis-media-library-changed',()=>{if(syncPromise){syncDirty=true;return;}sync().catch(()=>{});});
}
