const path=require('node:path'),{execFile}=require('node:child_process');
function stopTree(child,{force=false,platform=process.platform,kill=process.kill,exec=execFile,systemRoot=process.env.SystemRoot||'C:\\Windows'}={}){if(!child||!Number.isSafeInteger(child.pid)||child.pid<=0||(child.exitCode!=null||child.signalCode!=null))return false;
 if(platform==='win32'){exec(path.win32.join(systemRoot,'System32','taskkill.exe'),['/PID',String(child.pid),'/T',...(force?['/F']:[])],{windowsHide:true},()=>{});return true}
 try{kill(-child.pid,force?'SIGKILL':'SIGTERM');return true}catch{return false}
}
module.exports={stopTree};
