(()=>{
 const apply=()=>{document.title='Zenit · Tu espacio de trabajo';const settings=document.querySelector('#assistantProfiles');if(settings&&settings.textContent!=='Personalidad y voz')settings.textContent='Personalidad y voz'};
 window.jarvisDesktop?.personaPreferences?.().then(apply).catch(apply);document.addEventListener('assistant-identity-changed',apply);
 let scheduled=false;new MutationObserver(()=>{if(scheduled)return;scheduled=true;queueMicrotask(()=>{scheduled=false;apply()})}).observe(document.body,{childList:true,subtree:true});apply();
})();
