// Retry status reads only: never resubmit a generation after a lost response.
export function retryableMediaError(error){
 return [408,425,429,500,502,503,504].includes(error?.status)||(!error?.status&&['TypeError','SyntaxError'].includes(error?.name));
}
export function waitMediaRetry(ms,signal){
 return new Promise((resolve,reject)=>{
  if(signal?.aborted){reject(signal.reason||new DOMException('Aborted','AbortError'));return;}
  const finish=()=>{signal?.removeEventListener('abort',abort);resolve();};
  const timer=setTimeout(finish,ms);
  const abort=()=>{clearTimeout(timer);signal?.removeEventListener('abort',abort);reject(signal.reason||new DOMException('Aborted','AbortError'));};
  signal?.addEventListener('abort',abort,{once:true});
 });
}
export async function readMediaState(fetchState,{signal,onRetry=()=>{},wait=waitMediaRetry,retries=5}={}){
 for(let attempt=0;;attempt++){
  signal?.throwIfAborted();
  try{return await fetchState();}
  catch(error){
   if(signal?.aborted||!retryableMediaError(error)||attempt>=retries)throw error;
   onRetry({attempt:attempt+1});
   await wait(Math.min(20000,4000*2**attempt),signal);
  }
 }
}
export function mediaProgressLabel(media){
 const stage=media.stage||'Generando… Puedes dejar esta conversación abierta.';
 return media.kind==='video'?stage.replace(/\bFLUX\b/g,media.audio===true?'LTX-2.5':'Video'):stage;
}
export function videoResultSummary(media){
 if(media.preset==='draft')return 'Clip de diagnóstico: 0,375 s a 320 × 192. No representa calidad final.';
 const parts=[];
 if(Number.isFinite(media.width)&&Number.isFinite(media.height))parts.push(`${media.width} × ${media.height}`);
 if(Number.isFinite(media.frames)&&Number.isFinite(media.fps)&&media.fps>0)parts.push((media.frames/media.fps).toLocaleString('es',{maximumFractionDigits:2})+' s');
 if(Number.isFinite(media.fps)&&media.fps>0)parts.push(media.fps+' fps');
 if(media.audio===true)parts.push('Con audio');else if(media.audio===false)parts.push('Sin audio');
 return parts.length?parts.join(' · '):'Video generado: revisa la calidad antes de utilizarlo.';
}
if(typeof document!=='undefined'){
 globalThis.JarvisMediaRecovery={readMediaState,videoResultSummary,mediaProgressLabel};
 document.dispatchEvent(new CustomEvent('jarvis-media-recovery-ready'));
}
