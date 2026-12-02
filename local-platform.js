import {localInference} from './local-inference.js';
// Outbound-only local agent queue. Browser session creates jobs; device token can only poll/report.
const reply=(value,status=200)=>Response.json(value,{status,headers:{'Cache-Control':'no-store'}});
const hash=async value=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(value)))).map(v=>v.toString(16).padStart(2,'0')).join('');
export async function localPlatform(request,ctx){
 const path=new URL(request.url).pathname,store=ctx.storage;
 const policy=async()=>{const p=await store.get('local:policy');return p&&p.expiresAt>Date.now()?p:{mode:'ask',expiresAt:0,revision:'default'}};
 if(path==='/api/local/policy'&&request.method==='GET')return reply(await policy());
 if(path==='/api/local/policy'&&request.method==='POST'){
  let b;try{b=await request.json()}catch{return reply({detail:'JSON inválido'},400)}
  if(!['ask','auto','full'].includes(b.mode))return reply({detail:'Modo inválido'},400);
  const p={mode:b.mode,expiresAt:b.mode==='ask'?0:Date.now()+3600000,revision:crypto.randomUUID()};
  await store.put('local:policy',p);return reply(p);
 }

 if(path.startsWith('/api/local/agent/')){
  const device=await store.get('local:device'),token=request.headers.get('Authorization')?.replace(/^Bearer /,'')||'';
  if(!device||!token||await hash(token)!==device.tokenHash)return reply({detail:'Dispositivo no autorizado o revocado'},401);
  if(request.headers.get('X-Jarvis-Local-Model')==='enabled')device.localModelSeen=Date.now();
  device.lastSeen=Date.now();device.agentVersion=request.headers.get('X-Jarvis-Agent')||'legacy';await store.put('local:device',device);
  if(path.startsWith('/api/local/agent/inference/'))return localInference(request,ctx,{device});
  if(path==='/api/local/agent/poll'&&request.method==='GET')return ctx.blockConcurrencyWhile(async()=>{const jobs=await store.get('local:jobs')||[];const job=jobs.find(j=>j.status==='queued'&&j.deviceId===device.id);if(!job)return reply({job:null});job.status='awaiting-local-approval';job.deliveredAt=Date.now();await store.put('local:jobs',jobs);return reply({job:{id:job.id,argv:job.argv,cwd:job.cwd,timeout:job.timeout,policy:await policy()}})});
  if(path==='/api/local/agent/result'&&request.method==='POST'){
   const raw=await request.text();if(raw.length>100000)return reply({detail:'Resultado demasiado grande'},413);let b;try{b=JSON.parse(raw)}catch{return reply({detail:'JSON inválido'},400)}
   return ctx.blockConcurrencyWhile(async()=>{const jobs=await store.get('local:jobs')||[],job=jobs.find(j=>j.id===b.id&&j.deviceId===device.id);if(!job||job.status!=='awaiting-local-approval')return reply({detail:'Trabajo no disponible; no se repite automáticamente'},409);if(!['completed','error','denied','timeout'].includes(b.status))return reply({detail:'Estado inválido'},400);job.status=b.status;job.result={exitCode:Number.isInteger(b.exitCode)?b.exitCode:null,stdout:String(b.stdout||'').slice(0,24000),stderr:String(b.stderr||'').slice(0,12000),durationMs:Math.max(0,Math.min(300000,Number(b.durationMs)||0))};job.finishedAt=Date.now();await store.put('local:jobs',jobs);return reply({ok:true})});
  }
  return reply({detail:'Ruta no disponible para el dispositivo'},404);
 }
 if(path.startsWith('/api/local/inference'))return localInference(request,ctx);
 if(path==='/api/local/status'&&request.method==='GET'){const device=await store.get('local:device');return reply({device:device?{id:device.id,name:device.name,agentVersion:device.agentVersion,localModel:Date.now()-(device.localModelSeen||0)<45000,lastSeen:device.lastSeen,online:Date.now()-(device.lastSeen||0)<45000}:null,policy:await policy(),jobs:await store.get('local:jobs')||[]})}
 if(path==='/api/local/pair'&&request.method==='POST'){
  const raw=await request.text();if(raw.length>1000)return reply({detail:'Petición demasiado grande'},413);let b;try{b=JSON.parse(raw)}catch{return reply({detail:'JSON inválido'},400)}
  if(typeof b.name!=='string'||!b.name.trim()||b.name.length>80)return reply({detail:'Nombre inválido'},400);
  if(await store.get('local:device'))return reply({detail:'Revoca el dispositivo actual antes de crear otro emparejamiento'},409);
  const token=Array.from(crypto.getRandomValues(new Uint8Array(32))).map(v=>v.toString(16).padStart(2,'0')).join('');const device={id:crypto.randomUUID(),name:b.name.trim(),tokenHash:await hash(token),createdAt:Date.now(),lastSeen:0};await store.put('local:device',device);return reply({id:device.id,token,detail:'Se muestra una sola vez. Guárdalo solo en el dispositivo local; no lo pegues como comando.'},201);
 }
 if(path==='/api/local/revoke'&&request.method==='POST'){await store.delete('local:device');const jobs=await store.get('local:jobs')||[];for(const j of jobs)if(['queued','awaiting-local-approval'].includes(j.status))j.status='revoked';await store.put('local:jobs',jobs);return reply({ok:true,detail:'No se aceptan nuevos resultados ni trabajos de este dispositivo. Un proceso ya autorizado puede seguir localmente hasta su timeout.'})}
 if(['/api/local/mobile/scan','/api/local/mobile/diagnose','/api/local/mobile/scan-ios','/api/local/mobile/diagnose-ios','/api/local/mobile/pair-ios'].includes(path)&&request.method==='POST'){
  const raw=await request.text();if(raw.length>1000)return reply({detail:'Petición demasiado grande'},413);let b;try{b=JSON.parse(raw)}catch{return reply({detail:'JSON inválido'},400)}
  if(!b||typeof b!=='object'||Array.isArray(b))return reply({detail:'Petición inválida'},400);
  const action=path.split('/').pop();if((action.startsWith('diagnose')||action==='pair-ios')&&!/^[a-f0-9]{12}$/.test(b.deviceRef||''))return reply({detail:'Selecciona el celular detectado'},400);
  const device=await store.get('local:device');if(!device||Date.now()-(device.lastSeen||0)>=45000)return reply({detail:'Abre Conectar JARVIS en tu equipo antes de detectar el celular'},409);
  if(!['local-kali/3','local-kali/4'].includes(device.agentVersion)||(action.endsWith('-ios')&&device.agentVersion!=='local-kali/4'))return reply({detail:'Cierra y vuelve a abrir Conectar JARVIS para cargar el módulo móvil actualizado'},409);
  const argv=['jarvis-mobile-diagnostics',action,...((action.startsWith('diagnose')||action==='pair-ios')?[b.deviceRef]:[])];
  return localPlatform(new Request(new URL('/api/local/jobs',request.url),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({argv,cwd:'.',confirmed:true,timeout:120})}),ctx);
 }
 if(path==='/api/local/jobs'&&request.method==='POST'){
  const raw=await request.text();if(raw.length>12000)return reply({detail:'Objetivo demasiado grande'},413);let b;try{b=JSON.parse(raw)}catch{return reply({detail:'JSON inválido'},400)}
  if(!Array.isArray(b.argv)||!b.argv.length||b.argv.length>40||b.argv.some(v=>typeof v!=='string'||!v||v.length>2000||/[\x00\r\n]/.test(v))||typeof b.cwd!=='string'||b.cwd.length>500||b.confirmed!==true)return reply({detail:'Indica argv como lista, directorio y autorización explícita'},400);
  return ctx.blockConcurrencyWhile(async()=>{const device=await store.get('local:device');if(!device)return reply({detail:'Empareja tu máquina primero'},409);const jobs=await store.get('local:jobs')||[];if(jobs.some(j=>['queued','awaiting-local-approval'].includes(j.status)))return reply({detail:'Ya hay un trabajo pendiente. No se reenvía automáticamente.'},409);const job={id:crypto.randomUUID(),deviceId:device.id,argv:b.argv,cwd:b.cwd,timeout:Math.max(1,Math.min(120,Number(b.timeout)||30)),createdAt:Date.now(),status:'queued'};jobs.unshift(job);await store.put('local:jobs',jobs.slice(0,50));return reply(job,202)});
 }
 return reply({detail:'Ruta local desconocida'},404);
}
