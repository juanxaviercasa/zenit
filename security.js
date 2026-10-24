const encoder=new TextEncoder();
export async function equal(a,b){
  const [x,y]=await Promise.all([a,b].map(v=>crypto.subtle.digest('SHA-256',encoder.encode(v||''))));
  const p=new Uint8Array(x),q=new Uint8Array(y);let diff=0;
  for(let i=0;i<p.length;i++)diff|=p[i]^q[i];return diff===0;
}
async function sign(text,secret){
  const key=await crypto.subtle.importKey('raw',encoder.encode(secret),{name:'HMAC',hash:'SHA-256'},false,['sign']);
  return Array.from(new Uint8Array(await crypto.subtle.sign('HMAC',key,encoder.encode(text))),n=>n.toString(16).padStart(2,'0')).join('');
}
export async function issueSession(secret,now=Date.now()){
  const payload=`${now+12*60*60*1000}.${crypto.randomUUID()}`;return payload+'.'+await sign(payload,secret);
}
export async function validSession(cookie,secret,now=Date.now()){
  if(!secret||secret.length<32)return false;
  const value=cookie?.split(';').map(s=>s.trim()).find(s=>s.startsWith('jarvis_session='))?.slice(15)||'';
  const parts=value.split('.');if(parts.length!==3||!/^\d+$/.test(parts[0]))return false;
  const expiry=Number(parts[0]);if(expiry<=now||expiry>now+12*60*60*1000)return false;
  return equal(parts[2],await sign(parts[0]+'.'+parts[1],secret));
}
export function tunnelOrigin(value){
  const u=new URL(value);
  if(u.protocol!=='https:'||u.port||u.username||u.password||u.search||u.hash||u.pathname!=='/'||!/^[-a-z0-9]+\.trycloudflare\.com$/.test(u.hostname))throw Error('Dirección de túnel inválida');
  return u.origin;
}
export function publicState(s){
  return {phase:s?.phase||'off',profile:s?.profile||'chat',message:s?.message||'Kaggle está apagado',startedAt:s?.startedAt||null,activity:s?{lastActivity:s.lastActivity||s.startedAt,busyUntil:s.busyUntil||null,idleSeconds:s.idleSeconds||null,maxSessionSeconds:s.maxSessionSeconds||null,lastHeartbeat:s.lastSeen||null}:null,compute:s?.kernel?{account:s.kernel.split('/')[0],kernel:s.kernel,version:s.version||null}:null,models:s?.phase==='ready'?s.models||[]:[]};
}
