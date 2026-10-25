const fs=require('node:fs'),path=require('node:path'),bundle=require('./skills-bundle.json');
const definitions=[
 {id:'landing-page',name:'Landing page',match:/landing|página de (venta|captación)|pagina de (venta|captacion)|conversi[oó]n/i},
 {id:'frontend-design',name:'Diseño web',match:/web|interfaz|diseñ|disen|frontend|p[aá]gina|landing|dashboard/i},
 {id:'react',name:'React',match:/react|vite|componente|hooks?|\.(jsx|tsx)/i},
 {id:'systematic-debugging',name:'Depuración',match:/error|bug|fall[ao]|depur|debug|no funciona|corrige/i}
];
function selectSkills(instruction,choice='auto'){if(choice!=='auto'&&!definitions.some(d=>d.id===choice))throw Error('Habilidad no disponible');const picked=choice==='auto'?definitions.filter(d=>d.match.test(instruction)).sort((a,b)=>['systematic-debugging','react','landing-page','frontend-design'].indexOf(a.id)-['systematic-debugging','react','landing-page','frontend-design'].indexOf(b.id)).slice(0,2):definitions.filter(d=>d.id===choice);picked.push({id:'verification-before-completion',name:'Verificación'});return picked.map(d=>({...d,text:bundle.records.find(r=>r.id===d.id).guide.split('\n---\n').pop().slice(0,1700)}))}
async function exportSkills(target){for(const record of bundle.records){if(!/^[a-z-]+$/.test(record.id))throw Error('Identificador inválido');const folder=path.join(target,record.id);await fs.promises.mkdir(folder,{recursive:true});await fs.promises.writeFile(path.join(folder,'SKILL.md'),record.guide);if(record.upstream)await fs.promises.writeFile(path.join(folder,'UPSTREAM-SKILL.md'),record.upstream);if(record.license)await fs.promises.writeFile(path.join(folder,'LICENSE.txt'),record.license)}return bundle.records.length}
module.exports={selectSkills,exportSkills,listSkills:()=>definitions.map(({id,name})=>({id,name}))};
