const {stopTree}=require('./process-tree.cjs');
const fs=require('node:fs/promises'),path=require('node:path'),http=require('node:http'),{spawn}=require('node:child_process');
class DevServer{
 constructor(){this.child=null;this.url=null;this.log='';this.started=0;this.lastUse=0;this.generation=0;this.watchdog=setInterval(()=>{if(this.child&&(Date.now()-this.lastUse>900000||Date.now()-this.started>3600000))this.stop()},30000);this.watchdog.unref()}
 async detect(root){try{const cli=await fs.realpath(path.join(root,'node_modules/vite/bin/vite.js'));if(!cli.startsWith(root+path.sep))return false;return (await fs.stat(cli)).isFile()}catch{return false}}
 async start(root){if(this.child)throw Error('Ya hay un servidor activo');if(!await this.detect(root))throw Error('Vite no está instalado en este proyecto. Instala primero sus dependencias desde la consola.');const generation=++this.generation;const reservation=http.createServer();await new Promise((r,j)=>{reservation.once('error',j);reservation.listen(0,'127.0.0.1',r)});const port=reservation.address().port;await new Promise(r=>reservation.close(r));
  this.log='';const child=spawn(process.execPath,[path.join(root,'node_modules/vite/bin/vite.js'),'--host','127.0.0.1','--port',String(port),'--strictPort','--clearScreen','false'],{cwd:root,detached:true,shell:false,env:{PATH:process.env.PATH,HOME:root,LANG:process.env.LANG||'C.UTF-8',ELECTRON_RUN_AS_NODE:'1'},stdio:['ignore','pipe','pipe']});this.child=child;this.started=this.lastUse=Date.now();const append=b=>{this.log=(this.log+b).slice(-32000)};child.stdout.on('data',append);child.stderr.on('data',append);child.on('error',e=>append(e.message));child.on('close',()=>{if(this.child===child){this.child=null;this.url=null}});const url='http://127.0.0.1:'+port+'/';
  for(let n=0;n<100;n++){if(generation!==this.generation)throw Error('Arranque cancelado');if(this.child!==child)throw Error('Vite se detuvo: '+this.log.slice(-2000));try{const response=await fetch(url,{signal:AbortSignal.timeout(300),redirect:'manual'});if(response.status<500){this.url=url;return this.status()}}catch{}await new Promise(r=>setTimeout(r,200))}this.stop();throw Error('Vite no respondió a tiempo. '+this.log.slice(-1500))
 }
 touch(){this.lastUse=Date.now();return this.status()}
 status(){return {running:!!this.child,url:this.url,log:this.log}}
 stop(force=false){this.generation++;const child=this.child;this.child=null;this.url=null;if(child){stopTree(child,{force});if(!force){const timer=setTimeout(()=>{stopTree(child,{force:true});},2000);timer.unref()}}return this.status()}
}
module.exports={DevServer};
