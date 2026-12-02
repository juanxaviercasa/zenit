const {spawn}=require('node:child_process'),path=require('node:path'),os=require('node:os');
let busy=false;
async function run(kind,value,context="",voiceId){
 if(voiceId!==undefined&&!require("./voice-catalog.json").some(v=>v.id===voiceId))throw Error("Voz no permitida");
 if(typeof context!=="string"||context.length>1000)throw Error("Contexto de voz inválido");
 if(busy)throw Error('La voz local está ocupada. Espera a que termine.');
 if(kind==='speak'&&(typeof value!=='string'||!value.trim()||value.length>3000))throw Error('Máximo 3000 caracteres de voz');
 if(kind==='transcribe'&&(!(value instanceof ArrayBuffer)&&!ArrayBuffer.isView(value)))throw Error('Audio inválido');
 const data=kind==='speak'?{kind,text:value,...(voiceId?{voice:voiceId}:{})}:{kind,context,audio:Buffer.from(value instanceof ArrayBuffer?value:value.buffer.slice(value.byteOffset,value.byteOffset+value.byteLength)).toString('base64')};
 if(data.audio?.length>11000000)throw Error('Audio demasiado grande');busy=true;
 try{return await new Promise((resolve,reject)=>{const proc=spawn(path.join(os.homedir(),'.local/share/jarvis-voice/venv',process.platform==='win32'?'Scripts/python.exe':'bin/python'),[path.join(__dirname,'local-voice.py')],{stdio:['pipe','pipe','pipe'],env:{...process.env,HF_HUB_OFFLINE:'1',OMP_NUM_THREADS:'4'}});let output='',error='',done=false;const finish=(err,result)=>{if(done)return;done=true;clearTimeout(timer);err?reject(err):resolve(result)};const timer=setTimeout(()=>{proc.kill('SIGKILL');finish(Error('La voz local superó el tiempo de espera'))},120000);proc.stdout.on('data',b=>{output+=b;if(output.length>20000000){proc.kill();finish(Error('Audio de salida demasiado grande'))}});proc.stderr.on('data',b=>{error=(error+b).slice(-2000)});proc.on('error',()=>finish(Error('Instala los componentes de voz local de JARVIS')));proc.on('close',code=>{if(code!==0)return finish(Error('La voz local no pudo procesar la petición. Comprueba la instalación y el audio.'));try{finish(null,JSON.parse(output))}catch{finish(Error('Respuesta de voz inválida'))}});proc.stdin.on('error',()=>{});proc.stdin.end(JSON.stringify(data))})}finally{busy=false}
}
module.exports={transcribe:(audio,context)=>run('transcribe',audio,context),preview:id=>run('speak','Hola, Xavier. Esta es una muestra de esta voz. Podemos hablar de matemáticas, ciencias y desarrollo web.','',id),speak:async text=>{if(typeof text!=='string'||!text.trim()||text.length>3000)throw Error('Máximo 3000 caracteres de voz');return run('speak',await require('./math-speech.cjs').spoken(text))}};
