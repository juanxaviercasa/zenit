// Conversation inference queue, separate from commands. Device must explicitly opt in.
export async function localInference(request,ctx,{device=null}={}){
 const store=ctx.storage,path=new URL(request.url).pathname,now=Date.now();
 const reply=(data,status=200)=>Response.json(data,{status,headers:{'Cache-Control':'no-store'}});
 if(path==='/api/local/agent/inference/heartbeat'&&request.method==='GET')return reply({ok:true});
 const list=async()=>await store.get('local:inference')||[];
 if(path==='/api/local/agent/inference/poll'&&request.method==='GET')return ctx.blockConcurrencyWhile(async()=>{
  let jobs=await list();for(const j of jobs)if(['queued','running'].includes(j.status)&&now-j.createdAt>240000){j.status='error';j.error='La consulta local venció; no se reenvía automáticamente';delete j.messages;}
  const job=jobs.find(j=>j.status==='queued'&&j.deviceId===device.id);if(job){job.status='running';job.startedAt=now;}await store.put('local:inference',jobs);
  return reply({job:job?{id:job.id,messages:job.messages}:null});
 });
 if(path==='/api/local/agent/inference/result'&&request.method==='POST'){
  const raw=await request.text();if(raw.length>100000)return reply({detail:'Respuesta demasiado grande'},413);let b;try{b=JSON.parse(raw)}catch{return reply({detail:'JSON inválido'},400)}
  return ctx.blockConcurrencyWhile(async()=>{const jobs=await list(),job=jobs.find(j=>j.id===b.id&&j.deviceId===device.id&&j.status==='running');if(!job)return reply({detail:'Consulta no disponible'},409);
   if(!['completed','error'].includes(b.status)||b.status==='completed'&&(typeof b.content!=='string'||!b.content.trim()||b.content.length>24000))return reply({detail:'Respuesta inválida'},400);
   job.status=b.status;job.finishedAt=now;if(b.status==='completed'){job.content=b.content;job.model=String(b.model||'local').slice(0,120)}else job.error='El motor local no pudo responder. Comprueba Ollama en tu equipo.';delete job.messages;await store.put('local:inference',jobs);return reply({ok:true});});
 }
 if(path==='/api/local/inference'&&request.method==='POST'){
  const raw=await request.text();if(raw.length>100000)return reply({detail:'Contexto demasiado grande'},413);let b;try{b=JSON.parse(raw)}catch{return reply({detail:'JSON inválido'},400)}
  if(!b||!Array.isArray(b.messages)||b.messages.length<1||b.messages.length>40||b.messages.some(m=>!m||typeof m!=='object'||!['user','assistant','system'].includes(m.role)||typeof m.content!=='string')||b.messages.reduce((n,m)=>n+m.content.length,0)>16000)return reply({detail:'Máximo 40 mensajes y 16000 caracteres para el motor local'},400);
  return ctx.blockConcurrencyWhile(async()=>{const d=await store.get('local:device');if(!d||now-d.lastSeen>45000||now-(d.localModelSeen||0)>45000)return reply({detail:'Abre Conectar JARVIS con el modelo local habilitado en tu equipo'},409);
   const jobs=(await list()).filter(j=>now-j.createdAt<3600000);if(jobs.some(j=>['queued','running'].includes(j.status)&&now-j.createdAt<240000))return reply({detail:'Ya hay una consulta local en curso'},409);
   const job={id:crypto.randomUUID(),deviceId:d.id,status:'queued',createdAt:now,messages:b.messages.map(({role,content})=>({role,content}))};jobs.unshift(job);await store.put('local:inference',jobs.slice(0,10));return reply({id:job.id,status:job.status},202);});
 }
 if(/^\/api\/local\/inference\/[a-f0-9-]{36}$/.test(path)&&request.method==='GET'){
  const job=(await list()).find(j=>j.id===path.split('/').pop());if(!job)return reply({detail:'Consulta no encontrada'},404);
  if(now-job.createdAt>240000&&['queued','running'].includes(job.status))return reply({id:job.id,status:'error',error:'La consulta local venció. No se reenviará automáticamente.'});
  return reply({id:job.id,status:job.status,content:job.content,model:job.model,error:job.error});
 }
 return reply({detail:'Ruta de inferencia desconocida'},404);
}
