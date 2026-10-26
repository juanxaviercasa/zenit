// Explicit model/profile pairing: never silently fall back to another specialist.
export const codingModels = [
 {model:'qwen-coder:latest',profile:'coding',label:'Coder 14B · general'},
 {model:'qwen-coder-eval:latest',profile:'coding_eval',label:'Derivado 9B · experimental'},
 {model:'qwen-coder-eval-27b:latest',profile:'coding_eval_27b',label:'Comunitario 27B · avanzado'}
];
export function codingProfile(model='auto') {
 const item=codingModels.find(x=>x.model===(model==='auto'?'qwen-coder:latest':model));
 if(!item)throw Error('Modelo de programación no permitido');
 return item.profile;
}

// Local, inspectable recommendation before a task starts; no remote classifier.
export function recommendCodingModel(prompt='') {
 const text=String(prompt).normalize('NFD').replace(/\p{Diacritic}/gu,'').toLowerCase();
 const files=new Set(text.match(/\b[\w/-]+\.(?:py|js|ts|tsx|jsx|html|css|sql|go|rs|java|cpp)\b/g)||[]);
 let model='qwen-coder:latest',reason='Desarrollo habitual: Coder 14B';
 if(/bug|regresion|pruebas?[^.\n]{0,60}fall|fallo reproducible|diagnostico/.test(text)){
  model='qwen-coder-eval-27b:latest';reason='Reparación con un fallo o diagnóstico: 27B, con pruebas de aceptación';
 }else if(text.length>1600||files.size>=4||/refactor|migracion|arquitectura|monorepo|multiarchivo|multimodulo|proyecto existente|varios archivos|seis modulos|auditoria de codigo/.test(text)){
  model='qwen-coder-eval-27b:latest';reason='Tarea amplia o cambios entre módulos: 27B';
 }else if(text.trim().length>0&&text.length<=350&&/funcion|snippet|regex|explica|documenta|comentario|renombra|cambio simple/.test(text)){
  model='qwen-coder-eval:latest';reason='Consulta o cambio pequeño: 9B';
 }
 return {model,profile:codingProfile(model),reason};
}
export function resolveCodingModel(choice='auto',prompt='') {
 if(choice==='auto')return recommendCodingModel(prompt);
 return {model:choice,profile:codingProfile(choice),reason:'Modelo elegido por ti'};
}
