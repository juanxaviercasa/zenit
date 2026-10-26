const {contextBridge,ipcRenderer}=require('electron');
contextBridge.exposeInMainWorld('jarvisLocal',Object.fromEntries(['prepare','transcribe','audioCancel','skills','aiAuto','aiStatus','aiGenerate','aiApply','aiCancel','devStatus','devTouch','devStop','devStart','state','open','newFile','read','image','save','draft','getDraft','history','version','preview','stopPreview','command','stopCommand','web','closed'].map(name=>[name,(...args)=>ipcRenderer.invoke('local:'+name,...args)])));
ipcRenderer.on('request-close',()=>window.dispatchEvent(new Event('jarvis-close')));
