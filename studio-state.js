// Device-local task selection and objective. Does not submit or resume tasks.
const kinds=new Set(['coding','browser','plan']);
const validId=id=>id===null||typeof id==='string'&&/^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(id);
export class StudioState {
 constructor(storage,now=()=>Date.now()){this.storage=storage;this.now=now;}
 key(kind){if(!kinds.has(kind))throw Error('Espacio desconocido');return 'jarvis-studio-state-v1:'+kind;}
 read(kind){try{const raw=this.storage.getItem(this.key(kind));if(!raw)return null;const value=JSON.parse(raw);if(!value||typeof value.goal!=='string'||value.goal.length>10000||!validId(value.selected)||!validId(value.baseTask)||!Number.isFinite(value.at)||this.now()-value.at>7*86400000||value.at>this.now()+60000)return null;return value;}catch{return null;}}
 write(kind,{goal,selected=null,baseTask=null}){if(typeof goal!=='string'||goal.length>10000||!validId(selected)||!validId(baseTask))throw Error('Estado de tarea inválido');this.storage.setItem(this.key(kind),JSON.stringify({goal,selected,baseTask,at:this.now()}));}
}
