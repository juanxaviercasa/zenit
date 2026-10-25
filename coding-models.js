// Explicit model/profile pairing: never silently fall back to another specialist.
export const codingModels = [
 {model:'qwen-coder:latest',profile:'coding',label:'Coder 14B · estable'},
 {model:'qwen-coder-eval:latest',profile:'coding_eval',label:'Derivado 9B · experimental'},
 {model:'qwen-coder-eval-27b:latest',profile:'coding_eval_27b',label:'Comunitario 27B · experimental'}
];
export function codingProfile(model='auto') {
 const item=codingModels.find(x=>x.model===(model==='auto'?'qwen-coder:latest':model));
 if(!item)throw Error('Modelo de programación no permitido');
 return item.profile;
}
