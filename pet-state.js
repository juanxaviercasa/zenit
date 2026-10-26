export function petState(engine={}, task={}, now=Date.now()) {
 if((task.active && Number(task.checkedAt)>now-15000) || (engine.phase==='ready' && Number(engine.activity?.busyUntil)>now))return 'working';
 return ({off:'sleeping',ready:'ready',starting:'starting',error:'error',unknown:'waiting',stopping:'waiting'})[engine.phase]||'waiting';
}
export const petMessages={sleeping:'El motor está apagado. Descanso hasta que lo enciendas.',ready:'El motor está conectado y listo.',starting:'Estoy esperando a que arranque el motor.',working:'Hay una tarea en marcha. Puedes revisar su avance en el espacio de trabajo.',waiting:'Esperando confirmación del motor.',error:'El motor necesita atención. Abre Estado del motor para revisar el aviso.'};
export function taskNotice(previous, next){
 if(!previous || previous.id!==next?.id || !['running','queued'].includes(previous.status))return null;
 if(next.status==='review')return 'review';
 if(['error','interrupted'].includes(next.status))return 'error';
 return null;
}
