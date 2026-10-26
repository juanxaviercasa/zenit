export const browserModels=[{model:'auto',label:'Automático · 27B'},{model:'qwen-coder-eval-27b:latest',label:'Comunitario 27B · navegador'},{model:'hermes-agent:latest',label:'Hermes · experimental'}];
export function resolveBrowserModel(choice='auto'){
 const model=choice==='auto'?'qwen-coder-eval-27b:latest':choice;
 if(!browserModels.some(x=>x.model===model))throw Error('Modelo de navegador no permitido');
 return {model,profile:model==='hermes-agent:latest'?'browser':'coding_eval_27b',reason:model==='hermes-agent:latest'?'Hermes alternativo; revisa los resultados':'27B con contexto 32K para interpretar páginas y acciones'};
}
