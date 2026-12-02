const {contextBridge,ipcRenderer}=require('electron');
contextBridge.exposeInMainWorld('jarvisDesktop',{
 previewVoice:id=>ipcRenderer.invoke('desktop:previewVoice',id),
 personaPreferences:()=>ipcRenderer.invoke('desktop:personaPreferences'),
 setPersonaPreferences:value=>ipcRenderer.invoke('desktop:setPersonaPreferences',value),
 localTranscribe:(audio,context)=>ipcRenderer.invoke('desktop:localTranscribe',audio,context),
 localSpeak:text=>ipcRenderer.invoke('desktop:localSpeak',text),
 localVoiceChat:(messages,selection)=>ipcRenderer.invoke('desktop:localVoiceChat',messages,selection),
 startVoiceStream:(id,messages,selection)=>ipcRenderer.invoke('desktop:startVoiceStream',messages,selection,id),
 cancelVoiceStream:id=>ipcRenderer.invoke('desktop:cancelVoiceStream',id),
 onVoiceStream:fn=>{if(typeof fn!=='function')return;const listener=(_event,data)=>fn(data);ipcRenderer.on('desktop:voiceStream',listener);return()=>ipcRenderer.removeListener('desktop:voiceStream',listener)},
 localModels:()=>ipcRenderer.invoke('desktop:localModels'),
 localChat:(messages,selection)=>ipcRenderer.invoke('desktop:localChat',messages,selection),
 propose:text=>ipcRenderer.invoke('desktop:propose',text),
 mobileCreate:()=>ipcRenderer.invoke('desktop:mobileCreate'),
 status:()=>ipcRenderer.invoke('desktop:status'),
 openProject:()=>ipcRenderer.invoke('desktop:openProject'),
 showTools:tab=>ipcRenderer.invoke('desktop:showTools',tab),
 hideTools:()=>ipcRenderer.invoke('desktop:hideTools'),
 onPane:fn=>{if(typeof fn!=='function')return;const listener=(_event,visible)=>fn(visible===true);ipcRenderer.on('desktop-pane',listener);return()=>ipcRenderer.removeListener('desktop-pane',listener)}
});
