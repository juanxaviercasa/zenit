export const mobileSources=[
 {brand:'Apple / iPhone',title:'Actualizar iPhone · guía oficial',url:'https://support.apple.com/en-us/118575',platform:'Actualización en el teléfono o con herramientas oficiales de Windows/macOS. La detección ADB no es para iPhone.'},
 {brand:'Samsung',title:'Actualizar y recuperar con Smart Switch',url:'https://www.samsung.com/us/support/answer/ANS10002027/',platform:'Actualización en el teléfono; Smart Switch en Windows o macOS.'},
 {brand:'Motorola',title:'Software Fix · recuperación oficial',url:'https://en-us.support.motorola.com/app/answers/detail/a_id/171320/~/how-to-run-a-rescue-software-update',platform:'Herramienta oficial de PC; comprueba compatibilidad del modelo y Windows.'},
 {brand:'Nokia / HMD',title:'Actualizaciones y soporte oficial',url:'https://www.hmd.com/en_eg/support/topics/software-and-updates/how-can-i-install-available-updates',platform:'La disponibilidad depende del modelo. No es un catálogo universal de firmware.'},
 {brand:'Google / Pixel',title:'Android Flash Tool oficial',url:'https://flash.android.com/',platform:'Solo dispositivos compatibles; el flujo oficial comprueba requisitos y efectos.'},
 {brand:'Samsung',title:'Cambiar de operador',url:'https://www.samsung.com/us/support/answer/ANS10002910/',platform:'Revisa los requisitos de liberación con el operador.'},
 {brand:'Motorola',title:'Liberación de operador',url:'https://en-gb.support.motorola.com/app/answers/detail/a_id/175421/p/10774',platform:'La liberación de red la gestiona el operador.'},
 {brand:'Android',title:'Revisión de aplicaciones con Play Protect',url:'https://support.google.com/googleplay/answer/2812853?hl=es',platform:'Revisión guiada en el teléfono; este diagnóstico no es un antivirus.'},
 {brand:'Android',title:'ADB oficial · conexión y autorización',url:'https://developer.android.com/tools/adb',platform:'El teléfono debe autorizar la depuración USB. No requiere Android Studio.'}
];
export function updatePlan(item){
 if(!item.model?.trim())return ['Identifica el modelo exacto antes de elegir una actualización.'];
 return ['Confirmar '+(item.brand||'la marca')+' '+item.model+' y la variante del equipo.', 'Comprobar región y operador: '+(item.region||'pendiente')+' / '+(item.carrier||'pendiente')+'.', 'Guardar una copia de seguridad y comprobar la batería.', 'Abrir la fuente oficial y comprobar que admite ese modelo exacto.', 'Revisar si la recuperación borra datos antes de continuar en la herramienta oficial.', 'Después, volver a revisar la versión y el funcionamiento. JARVIS no ha instalado ningún sistema.'];
}
export async function mobileCases(request,ctx){
 const reply=(b,s=200)=>Response.json(b,{status:s,headers:{'Cache-Control':'no-store'}}),path=new URL(request.url).pathname;
 if(request.method==='GET'){const items=await ctx.storage.get('mobile:cases')||[];if(path==='/api/workspace/mobile/cases')return reply({cases:items});const item=items.find(c=>c.id===path.split('/').pop());return item?reply(item):reply({detail:'Caso no encontrado'},404)}
 if(!['POST','PUT'].includes(request.method))return reply({detail:'Método no disponible'},405);
 const raw=await request.text();if(raw.length>16000)return reply({detail:'Caso demasiado grande'},413);let b;try{b=JSON.parse(raw)}catch{return reply({detail:'JSON inválido'},400)}
 if(!b||typeof b!=='object'||Array.isArray(b))return reply({detail:'Caso inválido'},400);
 const fields={title:100,brand:60,model:100,region:80,carrier:80,problem:2000,notes:8000},clean={};
 for(const [key,max] of Object.entries(fields)){const value=b[key]??'';if(typeof value!=='string'||value.length>max||value.includes('\0'))return reply({detail:'Campo inválido: '+key},400);clean[key]=value.trim()}
 if(!clean.title)return reply({detail:'Pon un nombre al caso'},400);clean.status=b.status||'abierto';if(!['abierto','en_revision','resuelto','archivado'].includes(clean.status))return reply({detail:'Estado inválido'},400);
 return ctx.blockConcurrencyWhile(async()=>{const items=await ctx.storage.get('mobile:cases')||[];
  if(request.method==='POST'){if(path!=='/api/workspace/mobile/cases')return reply({detail:'Ruta inválida'},404);if(items.length>=100)return reply({detail:'Límite de 100 casos'},409);const item={...clean,id:crypto.randomUUID(),createdAt:Date.now(),updatedAt:Date.now()};items.unshift(item);await ctx.storage.put('mobile:cases',items);return reply(item,201)}
  const id=path.split('/').pop(),item=items.find(c=>c.id===id);if(!item)return reply({detail:'Caso no encontrado'},404);Object.assign(item,clean,{updatedAt:Date.now()});await ctx.storage.put('mobile:cases',items);return reply(item);
 });
}
