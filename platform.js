import {mobileCases} from './mobile-service.js';
import {mediaLibraryApi} from './media-library.js';
import {localPlatform} from './local-platform.js';
// Personal workspace. Called only after Worker authentication and origin checks.
const reply=(body,status=200)=>Response.json(body,{status,headers:{'Cache-Control':'no-store'}});
const providers={
 github:{authorize:'https://github.com/login/oauth/authorize',token:'https://github.com/login/oauth/access_token',scope:'read:user',prefix:'GITHUB'},
 drive:{authorize:'https://accounts.google.com/o/oauth2/v2/auth',token:'https://oauth2.googleapis.com/token',scope:'https://www.googleapis.com/auth/drive.file',prefix:'GOOGLE'}
};
const enc=new TextEncoder();
const b64=bytes=>btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'');
export async function seal(value,secret){const key=await crypto.subtle.importKey('raw',await crypto.subtle.digest('SHA-256',enc.encode(secret)),'AES-GCM',false,['encrypt']);const iv=crypto.getRandomValues(new Uint8Array(12));return {iv:b64(iv),data:b64(await crypto.subtle.encrypt({name:'AES-GCM',iv},key,enc.encode(JSON.stringify(value))))}}
export async function unseal(value,secret){const decode=s=>Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')),c=>c.charCodeAt(0));const key=await crypto.subtle.importKey('raw',await crypto.subtle.digest('SHA-256',enc.encode(secret)),'AES-GCM',false,['decrypt']);return JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:decode(value.iv)},key,decode(value.data))))}
export async function readBody(request,limit=100000){const text=await request.text();if(text.length>limit)throw Object.assign(Error('La petición supera el límite permitido'),{status:413});try{return JSON.parse(text)}catch{throw Object.assign(Error('JSON inválido'),{status:400})}}
function validText(value,max){return typeof value==='string'&&value.trim().length>0&&value.length<=max}
export function bridgeOrigin(env){const u=new URL(env.AGENT_BRIDGE_URL);if(u.protocol!=='https:'||u.username||u.password||u.search||u.hash||u.pathname!=='/')throw Error('AGENT_BRIDGE_URL debe ser un origen HTTPS');return u.origin}
export async function bridge(request,env,path){
 if(!env.AGENT_BRIDGE_URL||!env.AGENT_BRIDGE_TOKEN)return reply({detail:'Falta instalar y conectar el servicio de Oracle.'},503);
 const url=bridgeOrigin(env)+path;
 if(path==='/v1/voice/ws'){
  if(request.headers.get('Upgrade')?.toLowerCase()!=='websocket')return reply({detail:'Se requiere WebSocket'},426);
  return fetch(url,{headers:{Authorization:'Bearer '+env.AGENT_BRIDGE_TOKEN,Upgrade:'websocket',Origin:env.APP_ORIGIN},redirect:'manual'});
 }
 const response=await fetch(url,{method:request.method,headers:{Authorization:'Bearer '+env.AGENT_BRIDGE_TOKEN,'Content-Type':'application/json'},body:request.method==='GET'?undefined:JSON.stringify(await readBody(request)),redirect:'manual',signal:AbortSignal.timeout(25000)});
 if(response.status>=300&&response.status<400)return reply({detail:'El servicio no debe redirigir peticiones.'},502);
 if(path.split('?')[0].endsWith('/screen')&&response.ok){if(!response.headers.get('content-type')?.startsWith('image/jpeg'))return reply({detail:'Captura inválida'},502);return new Response(response.body,{headers:{'Content-Type':'image/jpeg','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}})}
 if(path.endsWith('/artifact')&&response.ok){if(response.headers.get('content-type')!=='application/zip')return reply({detail:'Formato de archivo inesperado'},502);return new Response(response.body,{headers:{'Content-Type':'application/zip','Content-Disposition':'attachment; filename="jarvis-project.zip"','Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}})}
 const data=await response.json().catch(()=>({detail:'Respuesta inválida del servicio Oracle'}));return reply(data,response.status);
}
export async function platform(request,ctx,env){
 const u=new URL(request.url),path=u.pathname,method=request.method,store=ctx.storage;
 let operation='workspace';
 try{
  if(path==='/api/workspace/media')return mediaLibraryApi(request,ctx);
  if(path==='/api/connectors/drive/media'&&method==='POST'){
   const type=request.headers.get('Content-Type')?.split(';')[0];
   if(!['image/png','video/mp4','audio/wav'].includes(type))return reply({detail:'Solo PNG, MP4 o WAV'},415);
   const limit=20000000;
   if(Number(request.headers.get('Content-Length'))>limit)return reply({detail:'El archivo supera 20 MB'},413);
   const reader=request.body?.getReader();if(!reader)return reply({detail:'Archivo vacío'},400);
   const chunks=[];let size=0;
   try{while(true){const {done,value}=await reader.read();if(done)break;size+=value.length;if(size>limit){await reader.cancel();return reply({detail:'El archivo supera 20 MB'},413)}chunks.push(value)}}finally{reader.releaseLock()}
   const bytes=new Uint8Array(size);let offset=0;for(const part of chunks){bytes.set(part,offset);offset+=part.length}
   const valid=type==='audio/wav'?size>=44&&new TextDecoder().decode(bytes.slice(0,4))==='RIFF'&&new TextDecoder().decode(bytes.slice(8,12))==='WAVE':type==='image/png'?[137,80,78,71,13,10,26,10].every((n,i)=>bytes[i]===n):size>=12&&new TextDecoder().decode(bytes.slice(4,8))==='ftyp';
   if(!valid)return reply({detail:'El contenido no coincide con PNG o MP4'},400);
   const token=await connectorToken('drive',store,env);if(!token)return reply({detail:'Conecta Google Drive desde Conectores antes de guardar.'},409);
   const name='jarvis-'+crypto.randomUUID()+(type==='audio/wav'?'.wav':type==='image/png'?'.png':'.mp4');
   const boundary='jarvis_'+crypto.randomUUID();
   const body=new Blob(['--'+boundary+'\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n'+JSON.stringify({name,mimeType:type})+'\r\n--'+boundary+'\r\nContent-Type: '+type+'\r\n\r\n',bytes,'\r\n--'+boundary+'--\r\n']);
   const res=await fetch('https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,name,webViewLink',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'multipart/related; boundary='+boundary},body,redirect:'manual',signal:AbortSignal.timeout(60000)});
   if(!res.ok)return reply({detail:'Drive no pudo guardar el archivo; puedes descargarlo.'},502);
   const result=await res.json();return reply({id:result.id,name:result.name,url:result.webViewLink||null},201);
  }
  if(/^\/api\/workspace\/mobile\/cases(?:\/[a-f0-9-]{36})?$/.test(path))return mobileCases(request,ctx);
  if(path.startsWith('/api/local/'))return localPlatform(request,ctx);
  if(!env.AGENT_BRIDGE_URL){const registration=await store.get('agentBridge');if(registration&&Date.now()-registration.lastSeen<120000)env={...env,AGENT_BRIDGE_URL:registration.origin}}
  if(path==='/api/research/search'&&method==='POST')return bridge(request,env,'/v1/research/search');
  if(path==='/api/workspace'&&method==='GET'){
   const connections={};for(const [id,p]of Object.entries(providers))connections[id]={configured:Boolean(env[p.prefix+'_CLIENT_ID']&&env[p.prefix+'_CLIENT_SECRET']),connected:Boolean(await store.get('connector:'+id))};
   return reply({connections,oracleConfigured:Boolean(env.AGENT_BRIDGE_URL&&env.AGENT_BRIDGE_TOKEN),team:JSON.parse(env.KAGGLE_TEAM_REGISTRY||'[]').map(account=>({...account,configured:Boolean(env['KAGGLE_TEAM_'+account.id.split('_').pop()+'_API_TOKEN'])})),storage:'Cloudflare Durable Object',capabilities:['projects','memory','oauth','tasks','browser','coding','voice']});
  }
  if(path==='/api/projects'){
   if(method==='GET')return reply({projects:await store.get('projects')||[]});
   if(method==='POST')return ctx.blockConcurrencyWhile(async()=>{const b=await readBody(request);if(!validText(b.name,100))return reply({detail:'Nombre de proyecto inválido'},400);const items=await store.get('projects')||[];if(items.length>=100)return reply({detail:'Límite de 100 proyectos'},409);const project={id:crypto.randomUUID(),name:b.name.trim(),createdAt:Date.now()};items.unshift(project);await store.put('projects',items);return reply(project,201)});
  }
  if(path==='/api/memory'){
   if(method==='GET')return reply({memories:await store.get('memories')||[]});
   if(method==='POST')return ctx.blockConcurrencyWhile(async()=>{const b=await readBody(request);if(!validText(b.text,2000))return reply({detail:'Escribe entre 1 y 2000 caracteres'},400);const list=await store.get('memories')||[];if(list.length>=100)return reply({detail:'Borra un recuerdo antes de añadir más'},409);const item={id:crypto.randomUUID(),text:b.text.trim(),createdAt:Date.now()};list.unshift(item);await store.put('memories',list);return reply(item,201)});
  }
  if(/^\/api\/memory\/[a-f0-9-]{36}$/.test(path)&&method==='DELETE')return ctx.blockConcurrencyWhile(async()=>{const list=await store.get('memories')||[];await store.put('memories',list.filter(x=>x.id!==path.split('/').pop()));return reply({ok:true})});
  if(/^\/api\/projects\/[a-f0-9-]{36}\/conversations$/.test(path)){
   const id=path.split('/')[3],projects=await store.get('projects')||[];if(!projects.some(x=>x.id===id))return reply({detail:'Proyecto desconocido'},404);
   const key='conversations:'+id;
   if(method==='GET')return reply({conversations:await store.get(key)||[]});
   if(method==='PUT'){const b=await readBody(request,100000);if(!Array.isArray(b.conversations)||b.conversations.length>50||b.conversations.some(c=>!validText(c.id,100)||!validText(c.title,150)||!Array.isArray(c.messages)||c.messages.length>200||c.messages.some(m=>!['user','assistant'].includes(m.role)||typeof m.content!=='string'||m.content.length>60000)))return reply({detail:'Conversaciones inválidas o demasiado grandes'},400);await store.put(key,b.conversations.map(c=>({id:c.id,title:c.title,messages:c.messages.map(m=>({role:m.role,content:m.content}))})));return reply({ok:true})}
  }
  const match=path.match(/^\/api\/connectors\/(github|drive)\/(authorize|callback|disconnect|files|upload)$/);
  if(match){
   const [,id,action]=match,p=providers[id],redirect=env.APP_ORIGIN+'/api/connectors/'+id+'/callback';
   if(action==='authorize'&&method==='POST'){
    if(!env[p.prefix+'_CLIENT_ID']||!env[p.prefix+'_CLIENT_SECRET'])return reply({detail:'Configura la aplicación OAuth de '+id+' en Cloudflare antes de conectar.'},503);
    const state=b64(crypto.getRandomValues(new Uint8Array(32))),verifier=b64(crypto.getRandomValues(new Uint8Array(48))),challenge=b64(await crypto.subtle.digest('SHA-256',enc.encode(verifier)));
    await store.put('oauth:'+id,{state,verifier,expires:Date.now()+600000});const url=new URL(p.authorize);for(const [k,v]of Object.entries({client_id:env[p.prefix+'_CLIENT_ID'],redirect_uri:redirect,response_type:'code',scope:p.scope,state,code_challenge:challenge,code_challenge_method:'S256',...(id==='drive'?{access_type:'offline',prompt:'consent'}:{})}))url.searchParams.set(k,v);return reply({url:url.href});
   }
   if(action==='callback'&&method==='GET'){
    operation='oauth-state';
    const pending=await ctx.blockConcurrencyWhile(async()=>{const saved=await store.get('oauth:'+id);if(!saved||saved.expires<Date.now()||saved.state!==u.searchParams.get('state'))return null;await store.delete('oauth:'+id);return saved});
    if(!pending||!u.searchParams.get('code'))return reply({detail:'Autorización vencida o inválida; vuelve a conectar.'},400);
    operation='oauth-token';
    const res=await fetch(p.token,{method:'POST',headers:{Accept:'application/json','Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams({grant_type:'authorization_code',client_id:env[p.prefix+'_CLIENT_ID'],client_secret:env[p.prefix+'_CLIENT_SECRET'],code:u.searchParams.get('code'),redirect_uri:redirect,code_verifier:pending.verifier}),redirect:'manual',signal:AbortSignal.timeout(20000)});
    const tokens=await res.json();if(!res.ok||!tokens.access_token)return reply({detail:'El proveedor rechazó la autorización'},400);
    operation='oauth-save';
    await store.put('connector:'+id,await seal({...tokens,expiresAt:Date.now()+(tokens.expires_in||31536000)*1000},env.SESSION_SECRET));return Response.redirect(env.APP_ORIGIN+'/?connected='+id,303);
   }
   if(action==='disconnect'&&method==='POST'){await store.delete('connector:'+id);return reply({ok:true,detail:'Credenciales eliminadas de JARVIS. Puedes revocar también el acceso desde el proveedor.'})}
   if(action==='files'&&method==='GET'){
    const token=await connectorToken(id,store,env);if(!token)return reply({detail:'Conecta primero tu cuenta'},409);
    const target=id==='github'?'https://api.github.com/user/repos?per_page=50&sort=updated':'https://www.googleapis.com/drive/v3/files?pageSize=50&fields=files(id,name,mimeType,webViewLink)&q=trashed%3Dfalse';
    const res=await fetch(target,{headers:{Authorization:'Bearer '+token,Accept:'application/json','User-Agent':'JARVIS'},redirect:'manual',signal:AbortSignal.timeout(20000)});const data=await res.json();if(!res.ok)return reply({detail:'No se pudo listar el contenido; vuelve a conectar la cuenta.'},502);
    return reply({files:id==='github'?data.map(x=>({id:String(x.id),name:x.full_name,url:x.html_url})):data.files.map(x=>({id:x.id,name:x.name,url:x.webViewLink||null}))});
   }
   if(id==='drive'&&action==='upload'&&method==='POST'){
    const b=await readBody(request,100000);if(!validText(b.name,150)||!validText(b.text,80000))return reply({detail:'Nombre o contenido inválido'},400);const token=await connectorToken(id,store,env);if(!token)return reply({detail:'Conecta Drive'},409);
    const boundary='jarvis_'+crypto.randomUUID();
    const multipart='--'+boundary+'\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n'+JSON.stringify({name:b.name,mimeType:'text/plain'})+'\r\n--'+boundary+'\r\nContent-Type: text/plain; charset=UTF-8\r\n\r\n'+b.text+'\r\n--'+boundary+'--\r\n';
    const res=await fetch('https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart&fields=id,name,webViewLink',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'multipart/related; boundary='+boundary},body:multipart,redirect:'manual',signal:AbortSignal.timeout(20000)});if(!res.ok)return reply({detail:'Drive no pudo guardar el archivo'},502);return reply(await res.json(),201);
   }
  }
  if(path==='/api/documents/extract'&&method==='POST'){
   if(!env.AGENT_BRIDGE_URL||!env.AGENT_BRIDGE_TOKEN)return reply({detail:'Oracle no está conectado para leer documentos'},503);
   const raw=await request.arrayBuffer();if(!raw.byteLength||raw.byteLength>8000000)return reply({detail:'El documento supera 8 MB o está vacío'},413);
   const response=await fetch(bridgeOrigin(env)+'/v1/documents/extract',{method:'POST',headers:{Authorization:'Bearer '+env.AGENT_BRIDGE_TOKEN,'Content-Type':request.headers.get('Content-Type')||''},body:raw,redirect:'manual',signal:AbortSignal.timeout(40000)});
   if(!response.ok)return reply({detail:'No se pudo leer el documento. Comprueba formato, tamaño y que contiene texto extraíble.'},400);
   return reply(await response.json());
  }
  if(path==='/api/agents/health'&&method==='GET')return bridge(request,env,'/health');
  if(/^\/api\/tasks(?:\/[a-f0-9-]{36}(?:\/(?:cancel|artifact|files|file|changes|screen))?)?$/.test(path)&&['GET','POST','PUT'].includes(method))return bridge(request,env,path.replace('/api','/v1')+u.search);
  if(path==='/api/voice/offer'&&method==='POST')return bridge(request,env,'/v1/voice/offer');
  if(path==='/api/voice/ws'&&method==='GET')return bridge(request,env,'/v1/voice/ws');
  if(path==='/api/semantic-memory/search'&&method==='POST')return bridge(request,env,'/v1/memory/search');
  if(path==='/api/semantic-memory'&&method==='POST')return bridge(request,env,'/v1/memory');
  return reply({detail:'Ruta de espacio de trabajo desconocida'},404);
 }catch(error){console.error('workspace_failure',JSON.stringify({operation,name:error.name}));return reply({detail:error.status?error.message:'No se pudo completar la operación del espacio de trabajo.',operation},error.status||502)}
}
async function connectorToken(id,store,env){
 const saved=await store.get('connector:'+id);if(!saved)return null;let token=await unseal(saved,env.SESSION_SECRET);
 if(token.expiresAt>Date.now()+60000)return token.access_token;if(!token.refresh_token)return null;const provider=providers[id];
 const res=await fetch(provider.token,{method:'POST',headers:{Accept:'application/json'},body:new URLSearchParams({grant_type:'refresh_token',refresh_token:token.refresh_token,client_id:env[provider.prefix+'_CLIENT_ID'],client_secret:env[provider.prefix+'_CLIENT_SECRET']}),redirect:'manual',signal:AbortSignal.timeout(20000)});const b=await res.json();if(!res.ok||!b.access_token)return null;token={...token,...b,expiresAt:Date.now()+b.expires_in*1000};await store.put('connector:'+id,await seal(token,env.SESSION_SECRET));return token.access_token;
}
