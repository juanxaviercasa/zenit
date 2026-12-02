import {accountRoutes,chooseAccount,credential} from './account-routing.js';
import {prepareResearchMessages} from './research-grounding.js';
import {runInferenceJob} from './inference-jobs.js';
import {codingProfile} from './coding-models.js';
import {resolveBrowserModel} from './browser-models.js';
import {runner,router,media} from './runner-template.js';
import {profiles,publicCatalog} from './catalog.js';
import {equal,issueSession,validSession,tunnelOrigin,publicState} from './security.js';
import {platform} from './platform.js';
import {summarizeEngineLog,readEngineDiagnosticFile} from './engine-diagnostics.js';
import {normalizeAgentTools} from './agent-tool-format.js';
const json=(body,status=200,headers={})=>Response.json(body,{status,headers:{'Cache-Control':'no-store',...headers}});
const rpc='https://api.kaggle.com/v1/kernels.KernelsApiService/';
const quotaCache=new Map();
const poolCredential=(env,pool)=>env['KAGGLE_API_TOKEN_'+pool]||env['KAGGLE_'+pool+'_API_TOKEN'];
function configured(env){return Boolean(env.ADMIN_PASSWORD?.length>=16&&env.SESSION_SECRET?.length>=32&&env.KAGGLE_API_TOKEN&&env.APP_ORIGIN&&env.KAGGLE_KERNEL)}
function safeKaggleReason(raw){const text=String(raw).toLowerCase();return /quota|time.*limit|time.*remaining|gpu.*hours/.test(text)?'cuota de GPU insuficiente':/concurrent|already.*running|active.*session|too many/.test(text)?'límite de sesiones simultáneas':/not found|does not exist|no kernel|could not find/.test(text)?'notebook inexistente':/dataset|data source/.test(text)?'acceso a datasets':/unauth|credential|permission|token/.test(text)?'credenciales o permisos':null}
export default {
  async fetch(request,env){
    let u=new URL(request.url);const testing=u.pathname.startsWith('/api/testing/');
    if(testing){u.pathname='/api/'+u.pathname.slice('/api/testing/'.length);request=new Request(u,request)}
    const path=u.pathname;
    const scope=testing?'testing-27b':'work';const testProfile=env.KAGGLE_TEST_PROFILE||'coding_eval_27b',testAccount=env.KAGGLE_TEST_ACCOUNT||'cuenta_8';
    try{
      if(!path.startsWith('/api/'))return env.ASSETS.fetch(request);
      // The previous controller was shut down before activating this profile-aware instance.
      if(testing&&!/^\/api\/internal\/media\/jobs(?:\/[a-f0-9]{32}(?:\/result)?)?$/.test(path)&&!['/api/internal/llm/diagnostics','/api/internal/llm/start','/api/internal/llm/status','/api/internal/llm/disconnect','/api/internal/llm/chat/completions','/api/internal/heartbeat','/api/status','/api/start','/api/disconnect','/api/models','/api/chat/completions','/api/engine-diagnostics','/api/activity','/api/reconcile','/api/quota'].includes(path))return json({detail:'Ruta no disponible en la sesión de pruebas'},404);
      const engine=env.ENGINE.get(env.ENGINE.idFromName(testing?'personal-testing-27b-v1':'personal-v5-multimodal'));
      const leases=env.ENGINE.get(env.ENGINE.idFromName('personal-compute-leases-v1'));
      const leaseRequest=(action,body)=>leases.fetch(new Request(u.origin+'/internal/compute-lease/'+action,{method:'POST',body:JSON.stringify({...body,scope})}));
      const workspace=env.ENGINE.get(env.ENGINE.idFromName('personal-workspace-v1'));
      if(path.startsWith('/api/local/agent/'))return workspace.fetch(request);
      if(path==='/api/internal/heartbeat')return engine.fetch(request);
      if(path==='/api/internal/agents/heartbeat'){
        if(request.method!=='POST'||!env.AGENT_BRIDGE_TOKEN||!await equal(request.headers.get('Authorization'),'Bearer '+env.AGENT_BRIDGE_TOKEN))return json({detail:'No autorizado'},401);
        const heartbeat=await request.clone().json().catch(()=>({}));
        if(typeof heartbeat.busy==='boolean')await engine.fetch(new Request(u.origin+'/api/activity',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(heartbeat.busy?{leaseSeconds:60}:{releaseLease:true})}));
        return workspace.fetch(request);
      }
      if(testing&&['/api/internal/llm/diagnostics','/api/internal/llm/start','/api/internal/llm/status','/api/internal/llm/disconnect'].includes(path)){
        if(!env.AGENT_LLM_TOKEN||!await equal(request.headers.get('Authorization'),'Bearer '+env.AGENT_LLM_TOKEN))return json({detail:'No autorizado'},401);
        if(path.endsWith('/start')){
          if(request.method!=='POST')return json({detail:'Método no permitido'},405);
          const work=env.ENGINE.get(env.ENGINE.idFromName('personal-v5-multimodal'));const state=await(await work.fetch(new Request(u.origin+'/api/status'))).json();
          if(['starting','ready','stopping','unknown','error'].includes(state.phase)&&state.compute?.account===(accountRoutes(env,testProfile).find(r=>r.id===testAccount)?.username))return json({detail:'Cuenta de pruebas ocupada por trabajo'},409);
          const route=accountRoutes(env,testProfile).find(r=>r.id===testAccount);if(!route)return json({detail:'Cuenta de pruebas no configurada'},503);const lock=await leaseRequest('acquire',{kernel:route.kernel});if(!lock.ok)return lock;
          return engine.fetch(new Request(u.origin+'/api/start',{method:'POST',body:JSON.stringify({runner,router,media,profile:testProfile,scope,route:{kernel:route.kernel,pool:route.pool}})}));
        }
        if(path.endsWith('/disconnect')&&request.method!=='POST')return json({detail:'Método no permitido'},405);
        const response=await engine.fetch(new Request(u.origin+(path.endsWith('/disconnect')?'/api/disconnect':path.endsWith('/diagnostics')?'/api/engine-diagnostics':'/api/status'),{method:path.endsWith('/disconnect')?'POST':'GET'}));
        if(path.endsWith('/status')&&(await response.clone().json()).phase==='off')await leaseRequest('release',{});
        return response;
      }
      if(testing&&/^\/api\/internal\/media\/jobs(?:\/[a-f0-9]{32}(?:\/result)?)?$/.test(path)){
        if(!env.AGENT_LLM_TOKEN||!await equal(request.headers.get('Authorization'),'Bearer '+env.AGENT_LLM_TOKEN))return json({detail:'No autorizado'},401);
        const target=new URL(u);target.pathname=path.replace('/api/internal/media/','/api/media/');
        return engine.fetch(new Request(target,request));
      }
      if(path==='/api/internal/llm/chat/completions'){
        if(request.method!=='POST'||!env.AGENT_LLM_TOKEN||!await equal(request.headers.get('Authorization'),'Bearer '+env.AGENT_LLM_TOKEN))return json({detail:'No autorizado'},401);
        const raw=await request.text();if(raw.length>1000000)return json({detail:'Petición demasiado grande'},413);
        let body;try{body=JSON.parse(raw)}catch{return json({detail:'JSON inválido'},400)}
        const response=await engine.fetch(new Request(u.origin+'/api/chat/completions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...body,stream:false})}));
        if(!response.ok)return response;
        const result=normalizeAgentTools(await response.json(),body.tools);
        if(!body.stream)return json(result);
        const message=result.choices[0].message;
        if(message.tool_calls)message.tool_calls=message.tool_calls.map((call,index)=>({...call,index}));
        const chunk={id:result.id,object:'chat.completion.chunk',created:result.created,model:result.model,choices:[{index:0,delta:message,finish_reason:null}]};
        const end={...chunk,choices:[{index:0,delta:{},finish_reason:result.choices[0].finish_reason}]};
        return new Response('data: '+JSON.stringify(chunk)+'\n\ndata: '+JSON.stringify(end)+'\n\ndata: [DONE]\n\n',{headers:{'Content-Type':'text/event-stream','Cache-Control':'no-store'}});
      }
      if(path==='/api/session'&&request.method==='GET')return json({configured:configured(env),bootstrapRevision:runner.includes('registration_deadline')?'tunnel-retry-v3':'legacy',authenticated:await validSession(request.headers.get('Cookie'),env.SESSION_SECRET)});
      if(!configured(env))return json({detail:'Falta configurar los secretos del Worker.'},503);
      // OAuth returns cross-site without the Strict session cookie; one-use state
      // was created by an authenticated POST and is verified inside the controller.
      if(/^\/api\/connectors\/(github|drive)\/callback$/.test(path)&&request.method==='GET')return workspace.fetch(request);
      if(request.method!=='GET'&&request.headers.get('Origin')!==u.origin)return json({detail:'Origen no autorizado'},403);
      if(path==='/api/login'&&request.method==='POST')return engine.fetch(request);
      if(path==='/api/logout'&&request.method==='POST')return json({ok:true},200,{'Set-Cookie':'jarvis_session=; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=0'});
      if(!await validSession(request.headers.get('Cookie'),env.SESSION_SECRET))return json({detail:'Inicia sesión para controlar tu IA'},401);
      if(path==='/api/research/search'&&request.method==='POST'){
        const raw=await request.text();if(raw.length>2000)return json({detail:'Búsqueda demasiado grande'},413);
        let query,brand;try{const parsed=JSON.parse(raw);query=parsed.query;brand=parsed.brand}catch{return json({detail:'JSON inválido'},400)}
        if(brand!==undefined&&!['Samsung','Motorola','Nokia / HMD','Google / Pixel','Apple / iPhone'].includes(brand))return json({detail:'Marca desconocida'},400);
        if(typeof query!=='string'||query.trim().length<2||query.length>300||/[\x00-\x1f]/.test(query))return json({detail:'Escribe una búsqueda de 2 a 300 caracteres.'},400);
        return workspace.fetch(new Request(u.origin+'/api/research/search',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({query:query.trim(),...(brand?{brand}:{})})}));
      }
      if(path==='/api/quota'&&request.method==='GET'){
        const state=await(await engine.fetch(new Request(u.origin+'/api/status'))).json();
        let account=state.compute?.account||env.KAGGLE_KERNEL.split('/')[0];const suffix=(state.profile||'chat').toUpperCase();
        const assigned=env['KAGGLE_KERNEL_'+suffix];let token=assigned?.split('/')[0]===account?(poolCredential(env,env['KAGGLE_TOKEN_POOL_'+suffix]||suffix)||(suffix==='VIDEO_LTX'?env.KAGGLE_API_TOKEN:undefined)):env.KAGGLE_API_TOKEN;
        const activeRoute=accountRoutes(env,state.profile||'chat').find(r=>r.username===account);if(activeRoute)token=credential(env,activeRoute.pool);
        if(u.searchParams.has('account')){
          const id=u.searchParams.get('account');if(!/^cuenta_[1-8]$/.test(id))return json({detail:'Cuenta desconocida'},400);
          let team=[];try{team=JSON.parse(env.KAGGLE_TEAM_REGISTRY||'[]')}catch{}
          const member=team.find(row=>row.id===id);if(!member)return json({detail:'Cuenta no registrada'},404);
          account=member.username;token=poolCredential(env,'TEAM_'+id.split('_')[1]);
        }
        if(!token)return json({detail:'La cuenta no tiene una credencial configurada para consultar cuota.',account},503);
        const cached=quotaCache.get(account);if(cached&&Date.now()-cached.checkedAt<60000)return json(cached);
        try{const response=await fetch(rpc+'GetAcceleratorQuotaStatistics',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:'{}',redirect:'manual',signal:AbortSignal.timeout(15000)});if(!response.ok)throw Error();const data=await response.json();if(!data.gpuQuota)throw Error();const result={account,checkedAt:Date.now(),gpu:data.gpuQuota,resetsAt:data.quotaRefreshTime||null};quotaCache.set(account,result);return json(result)}catch{return json({detail:'Kaggle no permitió consultar la cuota de esta cuenta mediante esta API. Consulta su panel; no se estiman horas restantes.'},503)}
      }
      if(path==='/api/voice/ws'&&request.headers.get('Origin')!==u.origin)return json({detail:'Origen no autorizado'},403);
      if((path==='/api/tasks'||path==='/api/voice/offer')&&request.method==='POST'){
        const state=await (await engine.fetch(new Request(u.origin+'/api/status'))).json();
        const body=await request.clone().json().catch(()=>({}));if(['coding','browser'].includes(body.kind)){try{body.kind==='coding'?codingProfile(body.model):resolveBrowserModel(body.model)}catch{return json({detail:'Modelo de especialista no permitido'},400)}}const needed=path==='/api/voice/offer'?'chat':body.kind==='coding'?codingProfile(body.model):body.kind==='browser'?resolveBrowserModel(body.model).profile:'chat';
        if(state.phase!=='ready'||state.profile!==needed)return json({detail:'Enciende el especialista '+needed+' antes de iniciar esta tarea.'},409);
        if(path==='/api/tasks')await engine.fetch(new Request(u.origin+'/api/activity',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({leaseSeconds:960})}));
      }
      if(path==='/api/documents/extract'&&request.method==='POST')return workspace.fetch(request);
      if(/^\/api\/(local|workspace|projects|memory|connectors|agents|tasks|voice|semantic-memory)(\/|$)/.test(path))return workspace.fetch(request);
      if(path==='/api/account-options'&&request.method==='GET'){const profile=u.searchParams.get('profile')||'coding';if(!Object.hasOwn(profiles,profile))return json({detail:'Perfil desconocido'},400);return json({accounts:accountRoutes(env,profile).map(({id,username})=>({id,username}))})}
      if(path==='/api/catalog'&&request.method==='GET')return json({profiles:publicCatalog().map(p=>({...p,account:(env['KAGGLE_KERNEL_'+p.id.toUpperCase()]||env.KAGGLE_KERNEL).split('/')[0]}))});
      if(path==='/api/start'&&request.method==='POST'){
        // The current Worker supplies the template; clients cannot override executable code.
        const headers=new Headers(request.headers);headers.set('Content-Type','application/json');
        const input=await request.json().catch(()=>({}));
        const profile=input.profile||'chat';
        if(!Object.hasOwn(profiles,profile))return json({detail:'Perfil desconocido'},400);
        if(testing&&profile!==testProfile)return json({detail:'La sesión de pruebas usa un especialista independiente'},400);
        const current=await(await engine.fetch(new Request(u.origin+'/api/status'))).json();if(['starting','ready','stopping','unknown'].includes(current.phase)&&current.profile!==profile)return json({detail:'Apaga el especialista de esta sesión antes de cambiarlo'},409);
        if(['starting','ready','stopping','unknown'].includes(current.phase))return engine.fetch(new Request(request,{headers,body:JSON.stringify({profile})}));
        const selection=testing?testAccount:input.account||'auto';
        const routes=accountRoutes(env,profile);
        // Legacy deployments without a registry keep their original single-account path.
        let route;
        if(routes.length){const chosen=await chooseAccount({routes,selection,accelerator:profiles[profile].accelerator||'gpu',quota:async candidate=>{const response=await fetch(rpc+'GetAcceleratorQuotaStatistics',{method:'POST',headers:{Authorization:'Bearer '+credential(env,candidate.pool),'Content-Type':'application/json','User-Agent':'jarvis-cloudflare/0.1'},body:'{}',redirect:'manual',signal:AbortSignal.timeout(15000)});if(!response.ok)throw Error();return (await response.json()).gpuQuota},reserve:async candidate=>{
          const other=env.ENGINE.get(env.ENGINE.idFromName(testing?'personal-v5-multimodal':'personal-testing-27b-v1'));const state=await(await other.fetch(new Request(u.origin+'/api/status'))).json();if(['starting','ready','stopping','unknown','error'].includes(state.phase)&&state.compute?.account===candidate.username)return false;
          return (await leaseRequest('acquire',{kernel:candidate.kernel})).ok;
        }});if(chosen.error)return json({detail:chosen.error},chosen.status);route=chosen.route}
        else{if(input.account&&input.account!=='auto')return json({detail:'Cuenta no preparada'},400);const kernel=env['KAGGLE_KERNEL_'+profile.toUpperCase()]||env.KAGGLE_KERNEL;const lock=await leaseRequest('acquire',{kernel});if(!lock.ok)return lock}
        return engine.fetch(new Request(request,{headers,body:JSON.stringify({runner,router,media,profile,scope,...(route?{route:{kernel:route.kernel,pool:route.pool}}:{})})}));
      }
      if(/^\/api\/media\/jobs(?:\/[a-f0-9]{32}(?:\/result)?)?$/.test(path))return engine.fetch(request);
      if(path==='/api/status'){
        const response=await engine.fetch(request);const state=await response.clone().json();
        if(state.phase==='off')await leaseRequest('release',{});
        return response;
      }
      if(['/api/reconcile','/api/engine-diagnostics','/api/quota','/api/activity','/api/status','/api/disconnect','/api/models','/api/chat/completions','/api/audio/transcriptions','/api/documents/extract'].includes(path))return engine.fetch(request);
      return json({detail:'Ruta desconocida'},404);
    }catch{return json({detail:'No se pudo completar la solicitud. Revisa el registro del Worker.'},500)}
  }
};
export class KaggleEngine {
  constructor(ctx,env){this.ctx=ctx;this.env=env;this.starting=null;this.generating=false}
  async kaggle(method,body){
    const session=await this.ctx.storage.get('session');
    const token=session?.pool?poolCredential(this.env,session.pool):this.env.KAGGLE_API_TOKEN;
    const response=await fetch(rpc+method,{method:'POST',headers:{'Authorization':'Bearer '+token,'Content-Type':'application/json','User-Agent':'jarvis-cloudflare/0.1'},body:JSON.stringify(body),signal:AbortSignal.timeout(20000)});
    if(!response.ok){const error=Error('Kaggle rechazó la petición (HTTP '+response.status+').');error.kaggleStatus=response.status;error.kaggleReason=safeKaggleReason((await response.text()).slice(0,50000));throw error}
    const result=await response.json();if(result.error||result.code>=400){const error=Error('Kaggle no aceptó la operación.');if(Number.isInteger(result.code)&&result.code>=400)error.kaggleStatus=result.code;error.kaggleReason=safeKaggleReason(JSON.stringify(result.error||result));throw error}return result;
  }
  async login(request){
    // Serializing the attempt counter prevents concurrent brute-force requests bypassing it.
    return this.ctx.blockConcurrencyWhile(async()=>{
      const now=Date.now();let attempts=await this.ctx.storage.get('loginAttempts');
      if(!attempts||now-attempts.since>60000)attempts={since:now,count:0};
      if(attempts.count>=10)return json({detail:'Demasiados intentos. Espera un minuto.'},429);
      attempts.count++;await this.ctx.storage.put('loginAttempts',attempts);
      const body=await request.json();
      if(!await equal(body.password,this.env.ADMIN_PASSWORD))return json({detail:'Clave incorrecta'},401);
      const token=await issueSession(this.env.SESSION_SECRET);
      return json({ok:true},200,{'Set-Cookie':`jarvis_session=${token}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=43200`});
    });
  }
  async fetch(request){
    const path=new URL(request.url).pathname,method=request.method;
    if(path.startsWith('/internal/compute-lease/')&&method==='POST')return this.ctx.blockConcurrencyWhile(async()=>{
      const b=await request.json();if(!['work','testing-27b'].includes(b.scope))return json({detail:'Sesión inválida'},400);
      const locks=await this.ctx.storage.get('computeLeases')||{};const now=Date.now();
      for(const [key,value] of Object.entries(locks))if(value.expiresAt<=now)delete locks[key];
      if(path.endsWith('/acquire')){
        if(typeof b.kernel!=='string'||!b.kernel.includes('/'))return json({detail:'Notebook inválido'},400);
        const account=b.kernel.split('/')[0];const owner=locks[account];
        if(owner&&owner.scope!==b.scope)return json({detail:'Esta cuenta está ocupada por otra sesión. Elige otra cuenta o espera su apagado.'},409);
        locks[account]={scope:b.scope,expiresAt:now+Math.min(10800,Math.max(600,Number(this.env.SESSION_TIMEOUT_SECONDS)||3600))*1000+300000};
      }else if(path.endsWith('/release')){for(const [key,value]of Object.entries(locks))if(value.scope===b.scope)delete locks[key]}
      else return json({detail:'Acción inválida'},400);
      await this.ctx.storage.put('computeLeases',locks);return json({ok:true});
    });

    if(path==='/api/login'&&method==='POST')return this.login(request);
    if(path==='/api/internal/heartbeat'&&method==='POST')return this.heartbeat(request);
    if(path==='/api/internal/agents/heartbeat'&&method==='POST'){
      const raw=await request.text();if(raw.length>2000)return json({detail:'Petición demasiado grande'},413);
      let origin;try{origin=tunnelOrigin(JSON.parse(raw).origin)}catch{return json({detail:'Túnel inválido'},400)}
      try{const response=await fetch(origin+'/health',{headers:{Authorization:'Bearer '+this.env.AGENT_BRIDGE_TOKEN},redirect:'manual',signal:AbortSignal.timeout(10000)});if(!response.ok)return json({detail:'Oracle aún no está disponible (HTTP '+response.status+').'},503)}catch{return json({detail:'No se pudo comprobar Oracle'},503)}
      await this.ctx.storage.put('agentBridge',{origin,lastSeen:Date.now()});return json({ok:true});
    }
    
      if(/^\/api\/(local|workspace|projects|memory|connectors|agents|tasks|voice|semantic-memory)(\/|$)/.test(path))return platform(request,this.ctx,this.env);
    if(path==='/api/documents/extract'&&method==='POST')return platform(request,this.ctx,this.env);
    if(path==='/api/research/search'&&method==='POST')return platform(request,this.ctx,this.env);
    if(path==='/api/quota'&&method==='GET'){
      const session=await this.ctx.storage.get('session'),cache=await this.ctx.storage.get('quota');
      const account=session?.kernel?.split('/')[0]||this.env.KAGGLE_KERNEL.split('/')[0];
      if(cache&&cache.account===account&&Date.now()-cache.checkedAt<60000)return json(cache);
      try{const data=await this.kaggle('GetAcceleratorQuotaStatistics',{});const result={account,checkedAt:Date.now(),gpu:data.gpuQuota||null,resetsAt:data.quotaRefreshTime||null};await this.ctx.storage.put('quota',result);return json(result)}catch{return json({detail:'Kaggle no permitió consultar la cuota de esta cuenta. Consulta el panel de Kaggle.',account},503)}
    }
    if(path==='/api/engine-diagnostics'&&method==='GET'){
      const session=await this.ctx.storage.get('session');
      if(!session?.kernel)return json({detail:'Todavía no hay una ejecución para consultar.'},409);
      const cached=await this.ctx.storage.get('diagnostics');
      if(cached?.runId===session.runId&&Date.now()-cached.checkedAt<30000)return json(cached);
      const [userName,kernelSlug]=session.kernel.split('/');
      try{const [logResult,statusResult]=await Promise.allSettled([this.kaggle('ListKernelSessionOutput',{userName,kernelSlug}),this.kaggle('GetKernelSessionStatus',{userName,kernelSlug,...(session.version?{versionLabel:`v${session.version}`}:{})})]);
        if(logResult.status==='rejected'&&statusResult.status==='rejected')throw Error('Kaggle unavailable');
        const output=logResult.status==='fulfilled'?logResult.value:{};
        const diagnosticFile=await readEngineDiagnosticFile(output.files,session.profile).catch(()=>null);
        const observed=statusResult.status==='fulfilled'?statusResult.value.status:null;
        const executionStatus=['QUEUED','RUNNING','COMPLETE','ERROR','CANCEL_ACKNOWLEDGED','NEW_SCRIPT'].includes(observed)?observed:'UNKNOWN';
        const result={...summarizeEngineLog(diagnosticFile?.text||output.log,[session.key,...Object.entries(this.env).filter(([name,value])=>typeof value==='string'&&/TOKEN|SECRET|PASSWORD/.test(name)).map(([,value])=>value)]),executionStatus,source:diagnosticFile?.name||'latest-notebook-output',checkedAt:Date.now(),runId:session.runId};
        await this.ctx.storage.put('diagnostics',result);return json(result);
      }catch{return json({detail:'Kaggle aún no permite leer el registro de esta ejecución. No se ha reiniciado el motor.'},503)}
    }
    if(path==='/api/activity'&&method==='POST'){
      const session=await this.ctx.storage.get('session');if(session?.phase==='ready'){const b=await request.json().catch(()=>({}));if(b.releaseLease===true){session.busyUntil=null;await this.ctx.storage.put('session',session);return json({ok:true})}session.lastActivity=Date.now();if(b.leaseSeconds)session.busyUntil=Date.now()+Math.min(960,Math.max(0,Number(b.leaseSeconds)||0))*1000;await this.ctx.storage.put('session',session)}return json({ok:true});
    }
    if(path==='/api/status'&&method==='GET')return this.status();
    if(path==='/api/reconcile'&&method==='POST'){
      const s=await this.ctx.storage.get('session');
      if(!s||!['unknown','stopping','error'].includes(s.phase))return json({detail:'Esta sesión no necesita comprobar el cierre.'},409);
      if(Date.now()-(s.startedAt||Date.now())<120000)return json({detail:'Espera dos minutos desde el arranque antes de comprobar el cierre.'},409);
      const runId=s.runId;const [userName,kernelSlug]=(s.kernel||this.env.KAGGLE_KERNEL).split('/');
      let observed;try{observed=await this.kaggle('GetKernelSessionStatus',{userName,kernelSlug})}catch(error){
        const rejectedWithoutExecution=!s.version&&!s.lastSeen&&s.phase==='unknown'&&(s.launchRejection==='quota'||String(s.message||'').includes(' · cuota de GPU insuficiente.'));
        if(!rejectedWithoutExecution||!(error.kaggleStatus===404||error.kaggleReason==='notebook inexistente'))return json({detail:'No se pudo comprobar Kaggle. El estado se conserva.'},503);
        const latest=await this.ctx.storage.get('session');if(latest?.runId!==runId||latest.phase!=='unknown'||latest.version||latest.lastSeen)return json({detail:'El estado cambió durante la comprobación. Vuelve a consultarlo.'},409);
        latest.phase='off';latest.message='Kaggle rechazó el arranque por cuota y confirmó que el notebook no existe. No hay una ejecución que cerrar.';delete latest.key;delete latest.origin;await this.ctx.storage.put('session',latest);return json(publicState(latest));
      }
      if(!['COMPLETE','ERROR','CANCEL_ACKNOWLEDGED'].includes(observed.status))return json({detail:'Kaggle todavía informa '+(['RUNNING','QUEUED'].includes(observed.status)?observed.status:'un estado sin confirmar')+'. No se reinició la sesión.'},409);
      const latest=await this.ctx.storage.get('session');
      if(latest?.runId!==runId||!['unknown','stopping','error'].includes(latest.phase))return json({detail:'El estado cambió durante la comprobación. Vuelve a consultarlo.'},409);
      latest.phase='off';latest.message='Kaggle confirmó el cierre de la ejecución más reciente. Puedes volver a encender.';delete latest.key;delete latest.origin;await this.ctx.storage.put('session',latest);return json(publicState(latest));
    }
    if(path==='/api/start'&&method==='POST'){
      if(this.starting)return this.starting.then(s=>json(s,202));
      this.starting=(async()=>{const template=await request.json().catch(()=>({}));return this.start(template)})().finally(()=>{this.starting=null});return json(await this.starting,202);
    }
    if(path==='/api/disconnect'&&method==='POST'){
      const s=await this.ctx.storage.get('session');
      if(s){s.phase='stopping';s.message='Solicitando cierre al proceso de Kaggle';await this.ctx.storage.put('session',s)}
      return json(publicState(s));
    }
    const s=await this.ctx.storage.get('session');
    if(s?.phase!=='ready'||Date.now()-s.lastSeen>120000)return json({detail:'La IA todavía no está conectada. Enciéndela y espera al arranque.'},503);
    if(/^\/api\/media\/jobs(?:\/[a-f0-9]{32}(?:\/result)?)?$/.test(path)){
      if(!['image','video','video_ltx','music'].includes(s.profile))return json({detail:'Enciende el perfil de imágenes o video para generar.'},409);
      if(!['GET','POST'].includes(method)||(method==='POST'&&path!=='/api/media/jobs'))return json({detail:'Método no permitido'},405);
      let body;
      if(method==='POST'){
        const raw=await request.text();if(raw.length>20000)return json({detail:'Descripción demasiado grande'},413);
        try{body=JSON.stringify(JSON.parse(raw))}catch{return json({detail:'JSON inválido'},400)}
      }
      try{
        const upstream=await fetch(s.origin+path.replace('/api/','/v1/'),{method,headers:{Authorization:'Bearer '+s.key,'Content-Type':'application/json'},body,redirect:'manual',signal:AbortSignal.timeout(30000)});
        if(upstream.status>=300&&upstream.status<400)return json({detail:'El túnel redirigió la petición'},502);
        if(path.endsWith('/result')&&upstream.ok){
          const type=upstream.headers.get('content-type')||'';
          if(!['image/png','video/mp4','audio/wav'].includes(type.split(';')[0]))return json({detail:'Formato de resultado inesperado'},502);
          return new Response(upstream.body,{status:200,headers:{'Content-Type':type,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Content-Disposition':'inline'}});
        }
        try{return json(await upstream.json(),upstream.status)}catch{return json({detail:'El motor multimedia no devolvió una respuesta válida'},502)}
      }catch{return json({detail:'No se pudo contactar con el motor multimedia'},504)}
    }
    if(!['chat','coding','coding_eval','coding_eval_14b','coding_eval_27b','browser','research','cyber'].includes(s.profile||'chat'))return json({detail:'Cambia al perfil de conversación para usar chat o dictado.'},409);
    if(path==='/api/models'&&method==='GET')return json({data:[{id:'jarvis-auto-router'},...s.models.map(id=>({id}))]});
    if(path==='/api/chat/completions'&&method==='POST'){
      s.lastActivity=Date.now();await this.ctx.storage.put('session',s);
      if(this.generating)return json({detail:'Hay otra respuesta en curso'},429);
      if(Number(request.headers.get('content-length')||0)>1000000)return json({detail:'Conversación demasiado grande'},413);
      const raw=await request.text();if(raw.length>1000000)return json({detail:'Conversación demasiado grande'},413);
      let body;try{body=JSON.parse(raw)}catch{return json({detail:'JSON inválido'},400)}
      if(!Array.isArray(body.messages)||body.messages.length>200)return json({detail:'Mensajes inválidos'},400);
      if(s.profile==='research'){try{body.messages=prepareResearchMessages(body.messages)}catch(error){return json({detail:error.message},400)}}
      this.generating=true;
      try{
        if(s.profile==='coding_eval_27b')return await runInferenceJob(s.origin,s.key,body);
        const upstream=await fetch(s.origin+'/v1/chat/completions',{method:'POST',headers:{'Authorization':'Bearer '+s.key,'Content-Type':'application/json'},body:JSON.stringify({...body,stream:false}),signal:AbortSignal.timeout(115000),redirect:'manual'});
        const content=await upstream.text();
        try{return json(JSON.parse(content),upstream.status)}catch{return json({detail:'El túnel no devolvió una respuesta válida. Revisa si Kaggle sigue activo.'},502)}
      }catch{return json({detail:'La generación tardó demasiado o se perdió la conexión con Kaggle.'},504)}
      finally{this.generating=false}
    }
    if((path==='/api/audio/transcriptions'||path==='/api/documents/extract')&&method==='POST'){
      const document=path==='/api/documents/extract';
      const label=document?'El documento':'La grabación';
      if(Number(request.headers.get('content-length')||0)>8000000)return json({detail:label+' supera el límite de 8 MB'},413);
      const audio=await request.arrayBuffer();
      if(!audio.byteLength)return json({detail:'El archivo está vacío'},400);
      if(audio.byteLength>8000000)return json({detail:label+' supera el límite de 8 MB'},413);
      const contentType=request.headers.get('content-type')||'audio/webm';
      if(document?!['application/pdf','application/vnd.openxmlformats-officedocument.wordprocessingml.document','application/vnd.openxmlformats-officedocument.presentationml.presentation'].includes(contentType):!contentType.startsWith('audio/'))return json({detail:'Formato de archivo no permitido'},415);
      try{
        const upstream=await fetch(s.origin+(document?'/v1/documents/extract':'/v1/audio/transcriptions'),{method:'POST',headers:{'Authorization':'Bearer '+s.key,'Content-Type':contentType},body:audio,signal:AbortSignal.timeout(document?55000:180000),redirect:'manual'});
        const content=await upstream.text();
        try{return json(JSON.parse(content),upstream.status)}catch{return json({detail:(document?'La lectura de documentos':'El servicio de voz')+' devolvió HTTP '+upstream.status+' sin una respuesta válida.'},502)}
      }catch{return json({detail:(document?'La lectura del documento':'La transcripción')+' tardó demasiado o se perdió la conexión con Kaggle.'},504)}
    }
    return json({detail:'Ruta o método no permitido'},405);
  }
  async start(template={}){
    const existing=await this.ctx.storage.get('session');
    if(existing&&['starting','ready','stopping','unknown'].includes(existing.phase))return publicState(existing);
    const profile=template.profile||'chat';
    if(!Object.hasOwn(profiles,profile))throw Error('Perfil desconocido');
    const profilePool=profile.toUpperCase();const selected=template.route;if(selected&&!accountRoutes(this.env,profile).some(r=>r.kernel===selected.kernel&&r.pool===selected.pool))throw Error('Ruta de cuenta no permitida');const pool=selected?.pool||this.env['KAGGLE_TOKEN_POOL_'+profilePool]||profilePool;const poolToken=selected?credential(this.env,pool):credential(this.env,pool)||(profile==='video_ltx'?this.env.KAGGLE_API_TOKEN:undefined),poolKernel=selected?.kernel||this.env['KAGGLE_KERNEL_'+profilePool];
    if(Boolean(poolToken)!==Boolean(poolKernel))throw Error('La cuenta de este especialista necesita token y notebook propios.');
    const kernel=poolKernel||this.env.KAGGLE_KERNEL;
    const runId=crypto.randomUUID(),key=crypto.randomUUID()+crypto.randomUUID();
    const s={runId,key,profile,kernel,pool:selected?(pool==='MAIN'?null:pool):(profile==='video_ltx'||pool==='MAIN')?null:(poolToken?pool:null),phase:'starting',message:'Kaggle está en cola o preparando modelos. Puede tardar varios minutos.',startedAt:Date.now(),lastSeen:0,models:[]};
    await this.ctx.storage.put('session',s);
    s.lastActivity=Date.now();s.maxSessionSeconds=Math.min(10800,Math.max(600,Number(this.env.SESSION_TIMEOUT_SECONDS)||3600));s.idleSeconds=900;await this.ctx.storage.put('session',s);
    const config={runId,key,profile,checkpoint:profiles[profile].checkpoint,idleSeconds:900,maxSessionSeconds:s.maxSessionSeconds,callback:this.env.APP_ORIGIN+(template.scope==='testing-27b'?'/api/testing/internal/heartbeat':'/api/internal/heartbeat')};
    const encoded=btoa(JSON.stringify(config));
    const source=`import base64,json\nRUN_CONFIG=json.loads(base64.b64decode('${encoded}'))\nROUTER_SOURCE=${JSON.stringify(template.router||router)}\nMEDIA_SOURCE=${JSON.stringify(template.media||media)}\n`+(template.runner||runner);
    const [owner,slug]=kernel.split('/');
    const timeout=Math.min(10800,Math.max(600,Number(this.env.SESSION_TIMEOUT_SECONDS)||3600));
    try{
      const saved=await this.kaggle('SaveKernel',{slug:`${owner}/${slug}`,newTitle:slug,text:source,language:'python',kernelType:'script',isPrivate:true,enableGpu:profiles[profile].accelerator!=='cpu',enableInternet:true,...(profiles[profile].accelerator==='cpu'?{}:{machineShape:'NvidiaTeslaT4'}),datasetDataSources:profiles[profile].datasets,sessionTimeoutSeconds:timeout,kernelExecutionType:'SAVE_AND_RUN_ALL'});
      s.version=saved.versionNumber;
      const latest=await this.ctx.storage.get('session');
      if(latest?.runId===s.runId){latest.version=s.version;await this.ctx.storage.put('session',latest)}
    }catch(error){
      // A lost response can still mean a job was submitted. Do not auto-launch duplicates.
      s.phase='unknown';if(error.kaggleReason==='cuota de GPU insuficiente')s.launchRejection='quota';s.message='No se confirmó el arranque'+(Number.isInteger(error.kaggleStatus)?' (Kaggle HTTP '+error.kaggleStatus+')':'')+(error.kaggleReason?' · '+error.kaggleReason:'')+'. Revisa la sesión en Kaggle antes de reintentar.';await this.ctx.storage.put('session',s);
    }
    return publicState(s);
  }
  async heartbeat(request){
    const s=await this.ctx.storage.get('session');
    if(!s||!await equal(request.headers.get('Authorization'),'Bearer '+s.key))return json({detail:'No autorizado'},401);
    const b=await request.json();if(b.runId!==s.runId)return json({detail:'Sesión obsoleta'},409);
    if(b.busy===true)s.lastActivity=Date.now();
    if(s.phase==='ready'&&!this.generating&&Date.now()>(s.busyUntil||0)&&b.busy!==true&&Date.now()-(s.lastActivity||Date.now())>=(s.idleSeconds||900)*1000){s.phase='stopping';s.message='Apagado solicitado tras 15 minutos sin actividad';await this.ctx.storage.put('session',s)}
    if(s.phase==='stopping'){
      if(b.phase==='off'){s.phase='off';s.message='IA apagada';delete s.origin;delete s.key;await this.ctx.storage.put('session',s)}
      return json({stop:true});
    }
    if(!['starting','unknown','ready'].includes(s.phase))return json({stop:true});
    if(b.phase==='ready'){
      const origin=tunnelOrigin(b.origin);
      if(!Array.isArray(b.models)||!b.models.length||b.models.some(m=>typeof m!=='string'))return json({detail:'Faltan modelos'},400);
      if(s.phase==='ready'&&s.origin===b.origin){s.lastSeen=Date.now();s.message='Kaggle conectado';await this.ctx.storage.put('session',s);return json({ok:true,stop:false,lastActivity:s.lastActivity,idleSeconds:s.idleSeconds||900})}
      // Verify actual reachability before advertising a ready engine.
      let health;
      try{health=await fetch(origin+'/health',{headers:{'Authorization':'Bearer '+s.key},signal:AbortSignal.timeout(8000),redirect:'manual'})}
      catch(error){return json({detail:'Fallo de conexión al túnel: '+String(error.message).replace(/https?:\/\/\S+/g,'[host]').slice(0,180)},503)}
      if(!health.ok){const text=await health.text();const code=text.match(/error code:\s*(\d+)/i)?.[1];return json({detail:'El túnel devolvió HTTP '+health.status+(code?' (Cloudflare '+code+')':'')},503)}
      s.lastActivity=Date.now();s.phase='ready';s.origin=origin;s.models=b.models;s.message='Kaggle conectado';s.lastSeen=Date.now();
    }else if(b.phase==='error'){s.phase='error';s.message=String(b.message||'El notebook no pudo arrancar').slice(0,300)}
    else if(b.phase==='off'){s.phase='off';s.message='La sesión terminó';delete s.origin;delete s.key}
    else{s.lastSeen=Date.now();s.message=String(b.message||s.message).slice(0,300)}
    await this.ctx.storage.put('session',s);return json({ok:true,stop:false,lastActivity:s.lastActivity,idleSeconds:s.idleSeconds||900});
  }
  async status(){
    const s=await this.ctx.storage.get('session');
    if(s?.phase==='ready'&&Date.now()-s.lastSeen>120000){s.phase='error';s.message='Se perdió la conexión con la sesión de Kaggle';await this.ctx.storage.put('session',s)}
    if(s?.version&&['starting','unknown','stopping'].includes(s.phase)&&Date.now()-(s.lastPoll||0)>20000){
      const observedPhase=s.phase;s.lastPoll=Date.now();const [userName,kernelSlug]=(s.kernel||this.env.KAGGLE_KERNEL).split('/');
      try{
        const result=await this.kaggle('GetKernelSessionStatus',{userName,kernelSlug,...(s.version?{versionLabel:`v${s.version}`}:{})});
        if(s.phase!=='stopping'&&!s.lastSeen&&result.status==='QUEUED')s.message='Kaggle puso la sesión en cola; esperando recursos de ejecución.';
        if(s.phase!=='stopping'&&!s.lastSeen&&result.status==='RUNNING')s.message='Kaggle informa RUNNING; esperando el primer aviso del motor. Puede seguir preparando recursos y datasets.';
        if(['ERROR','COMPLETE','CANCEL_ACKNOWLEDGED','NEW_SCRIPT'].includes(result.status)){
          s.phase=result.status==='ERROR'?'error':'off';s.message=result.status==='ERROR'?'Kaggle terminó con error. Revisa el registro del script.':'La sesión de Kaggle terminó';
        }
      }catch{/* Keep startup state on a temporary status failure. */}
      // A callback may have arrived during the request; never overwrite it.
      const latest=await this.ctx.storage.get('session');
      if(latest?.runId===s.runId&&latest.phase===observedPhase)await this.ctx.storage.put('session',s);
      else return json(publicState(latest));
    }
    return json(publicState(s));
  }
}
