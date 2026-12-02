// Only fixed labels and numeric counters leave the server. Never return raw logs.
export function summarizeEngineLog(value, secrets=[]){
 const clean=text=>{let out=text;for(const secret of secrets)if(typeof secret==='string'&&secret.length>5)out=out.split(secret).join('[redactado]');return out.replace(/(?:KGAT_|gh[pousr]_|GOCSPX-)[A-Za-z0-9_-]+/g,'[credencial]').replace(/https?:\/\/\S+/g,'[URL]').slice(0,240);};
 let raw=typeof value==='string'?value:'';
 if(raw.length<=1000000){try{const entries=JSON.parse(raw);if(Array.isArray(entries))raw=entries.map(item=>typeof item?.data==='string'?item.data:'').join('');}catch{}}
 const log=raw.slice(-40000);
 const errors=[...log.matchAll(/^(?:RuntimeError|ModuleNotFoundError|ImportError|ValueError|TypeError|OSError|FileNotFoundError):[^\r\n]+/gm)];
 const specific=errors.filter(item=>!/ComfyUI no pudo iniciar|Falló un comando de preparación/.test(item[0]));
 const error=errors.length?clean((specific.at(-1)||errors.at(-1))[0]):null;
 if(!log)return {available:false,stage:'Kaggle todavía no ofrece registros de esta ejecución.'};
 if(/DNS de Kaggle sin conexión efectiva|curl: \(6\) Could not resolve host|curl: \(28\) Resolving timed out/.test(log))return {available:true,stage:'Falló la resolución DNS al descargar un componente; no se llegó a cargar el modelo.'};
 if(/CUDA out of memory|OutOfMemoryError/i.test(log))return {available:true,stage:'El motor informó memoria insuficiente.'};
 for(const [pattern,stage] of [
  [/ComfyUI no pudo iniciar/,'ComfyUI terminó antes de iniciar su servidor.'],
  [/ComfyUI no respondió durante el arranque/,'ComfyUI no respondió dentro del tiempo de preparación.'],
  [/Falta un componente del dataset/,'Falta un archivo requerido en los datasets del especialista.'],
  [/Falló un comando de preparación/,'Falló una descarga, instalación o conversión del entorno.'],
  [/ModuleNotFoundError/,'Falta una dependencia de Python en el entorno del motor.'],
  [/No space left on device/,'El entorno de Kaggle se quedó sin espacio de almacenamiento.']
 ])if(pattern.test(log))return {available:true,stage,...(error?{error}:{})};
 if(/Traceback \(most recent call last\)/.test(log))return {available:true,stage:'El registro contiene un error de ejecución. Revisa el notebook en Kaggle.',...(error?{error}:{})};
 if(/JARVIS preparado/.test(log))return {available:true,stage:'El motor informó que está preparado.'};
 if(/T5 FP16 comprobado/.test(log))return {available:true,stage:'Codificador convertido; comprobando el servidor de imágenes.'};
 const converted=[...log.matchAll(/Preparando T5: (\d+)\/(\d+) tensores/g)].at(-1);
 if(converted)return {available:true,stage:'Conversión del codificador T5',completed:Number(converted[1]),total:Number(converted[2])};
 if(/Installing collected packages|Downloading .*whl|Resolving deltas|Cloning into/i.test(log))return {available:true,stage:'Descargando o instalando los componentes del motor.'};
 return {available:true,stage:'Kaggle tiene registros, pero aún no informa una etapa reconocible.'};
}

export async function readEngineDiagnosticFile(files,profile,fetcher=fetch){
 const names=profile==='image'?['comfy.log']:['video','video_ltx'].includes(profile)?['comfy.log','video-generation.log']:[];
 if(!names.length||!Array.isArray(files))return null;
 const file=names.map(name=>files.find(item=>(item.fileName||item.file_name)===name)).find(Boolean);
 const name=file?.fileName||file?.file_name;
 if(!file?.url)return null;
 let url;try{url=new URL(file.url);}catch{return null;}
 if(url.protocol!=='https:'||url.username||url.password||url.port||!(url.hostname==='storage.googleapis.com'||url.hostname.endsWith('.kaggleusercontent.com')))return null;
 const response=await fetcher(url.href,{redirect:'manual',signal:AbortSignal.timeout(15000)});
 if(!response.ok||!response.body)return null;
 const reader=response.body.getReader(),chunks=[];let size=0;
 try{while(true){const {value,done}=await reader.read();if(done)break;if(size+value.length>64000){await reader.cancel();return null;}chunks.push(value);size+=value.length;}}
 finally{reader.releaseLock();}
 const buffer=new Uint8Array(size);let offset=0;for(const chunk of chunks){buffer.set(chunk,offset);offset+=chunk.length;}
 return {name,text:new TextDecoder().decode(buffer)};
}
