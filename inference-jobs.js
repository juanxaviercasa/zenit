// A long model response never holds a Quick Tunnel request open.
export async function runInferenceJob(origin,key,body,options={}) {
 const fetcher=options.fetcher||fetch,wait=options.wait||((ms)=>new Promise(r=>setTimeout(r,ms))),now=options.now||Date.now;
 const id=options.id||crypto.randomUUID().replaceAll('-','');
 const url=origin+'/v1/chat/jobs/'+id,headers={Authorization:'Bearer '+key,'Content-Type':'application/json'};
 const raw=JSON.stringify({...body,stream:false}),deadline=now()+(options.timeoutMs||480000);
 let started=false,errors=0,requests=0,polls=0;
 while(now()<deadline&&requests<45){
  requests++;
  let response,data;
  try{
   response=await fetcher(url,{method:started?'GET':'POST',headers,...(!started?{body:raw}:{}),signal:AbortSignal.timeout(15000),redirect:'manual'});
   data=await response.json();
  }catch{
   if(++errors>5)return Response.json({detail:'Se perdió la conexión al consultar la inferencia.'},{status:502});
   await wait(2000);continue;
  }
  if(response.status>=500){if(++errors>5)return Response.json({detail:'El túnel no pudo recuperar la inferencia.'},{status:502});await wait(2000);continue}
  errors=0;
  if(!response.ok)return Response.json({detail:typeof data.detail==='string'?data.detail:'No se pudo consultar la inferencia.'},{status:response.status});
  if(data.id!==id)return Response.json({detail:'Respuesta de inferencia no reconocida.'},{status:502});
  started=true;
  if(data.status==='complete'){
   if('result' in data)return Response.json(data.result);
   await wait(2000);continue; // Older job servers return only a receipt on POST retries.
  }
  if(data.status==='error')return Response.json({detail:data.detail||'Falló la inferencia.'},{status:[400,502,504].includes(data.code)?data.code:502});
  if(data.status!=='running')return Response.json({detail:'Estado de inferencia no reconocido.'},{status:502});
  await wait(Math.min(15000,2000*2**Math.min(polls++,3)));
 }
 return Response.json({detail:'Se agotó la espera o el presupuesto de consultas. El motor conserva el trabajo hasta que termine.'},{status:504});
}
