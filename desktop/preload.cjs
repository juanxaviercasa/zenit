const {contextBridge,ipcRenderer}=require('electron');
contextBridge.exposeInMainWorld('jarvisLocal',{embedded:process.argv.includes('--jarvis-embedded'),...Object.fromEntries(['hidePane','expoStatus','expoLogin','mobileCreate','expoManage','expoDevice','appStatus','appStop','previewApp','phoneStart','phoneStop','prepare','transcribe','audioCancel','skills','aiAuto','aiStatus','aiGenerate','aiApply','aiCancel','devStatus','devTouch','devStop','devStart','state','open','newFile','importFile','read','image','save','draft','getDraft','history','version','preview','stopPreview','command','stopCommand','web','closed'].map(name=>[name,(...args)=>ipcRenderer.invoke('local:'+name,...args)]))});
ipcRenderer.on('request-close',()=>window.dispatchEvent(new Event('jarvis-close')));

ipcRenderer.on('desktop-tool',(_e,tab)=>window.dispatchEvent(new CustomEvent('desktop-tool',{detail:tab})));ipcRenderer.on('project-refresh',()=>window.dispatchEvent(new Event('project-refresh')));

ipcRenderer.on('desktop-instruction',(_e,text)=>window.dispatchEvent(new CustomEvent('desktop-instruction',{detail:text})));

ipcRenderer.on('desktop:identity',(_e,name)=>{if(typeof name==='string'&&name.length<100)window.dispatchEvent(new CustomEvent('assistant-identity',{detail:name}))});
