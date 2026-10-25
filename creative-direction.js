// Local creative brief builder. It never starts compute or submits a generation.
export function buildCreativePrompt(brief) {
 const text = value => String(value || '').trim().slice(0, 1800);
 const parts = [text(brief.subject)];
 for (const [key, label] of [['scene','Scene'],['composition','Composition'],['lighting','Lighting'],['style','Visual style']]) {
  if (text(brief[key])) parts.push(`${label}: ${text(brief[key])}`);
 }
 if (brief.kind === 'video' && text(brief.motion)) parts.push(`Subject and camera motion: ${text(brief.motion)}`);
 return parts.filter(Boolean).join('. ');
}
if (typeof document !== 'undefined') {
 const $ = selector => document.querySelector(selector);
 const dialog = document.createElement('dialog');
 dialog.id = 'creativeDirection';
 dialog.setAttribute('aria-labelledby', 'creativeTitle');
 dialog.innerHTML = `<form method="dialog"><header><h2 id="creativeTitle">Dirección creativa</h2><button value="cancel" aria-label="Cerrar dirección creativa">✕</button></header><p>Prepara la escena sin encender la GPU. Estos controles orientan el prompt; el modelo puede interpretar los detalles de forma aproximada.</p><label>Formato<select name="kind"><option value="image">Imagen · FLUX</option><option value="video">Video · modelo seleccionado</option></select></label><label>Sujeto y objetivo<textarea name="subject" maxlength="1800" placeholder="Qué quieres mostrar y para qué"></textarea></label><details><summary>Escena, encuadre y estilo</summary><label>Escena<input name="scene" maxlength="1800" placeholder="Lugar, entorno y momento"></label><label>Encuadre<select name="composition"><option value="">Libre</option><option>Wide shot</option><option>Medium shot</option><option>Close-up</option><option>Overhead shot</option></select></label><label>Iluminación<select name="lighting"><option value="">Libre</option><option>Soft natural light</option><option>Golden hour</option><option>Studio lighting</option><option>Cinematic low-key lighting</option></select></label><label>Estilo visual<input name="style" maxlength="1800" placeholder="Fotografía, ilustración, producto…"></label></details><label id="creativeMotion">Movimiento de sujeto y cámara<input name="motion" maxlength="1800" placeholder="Qué se mueve, cómo y en qué dirección"></label><label>Prompt editable<textarea name="preview" maxlength="10000"></textarea></label><div class="creative-actions"><button type="button" id="creativeBuild">Actualizar prompt</button><button type="button" id="creativeUse">Usar en el mensaje</button></div><p role="status" id="creativeNote"></p></form>`;
 document.body.append(dialog);
 const css = document.createElement('style');
 css.textContent = `#creativeDirection{width:min(580px,94vw);max-width:580px;max-height:88dvh;overflow:auto;padding:20px}#creativeDirection header{padding:0;height:auto;min-height:0;border:0}#creativeDirection h2{font-size:19px}#creativeDirection p{font-size:13px;line-height:1.6;color:#aebcb5}#creativeDirection label{display:grid;gap:6px;margin:14px 0;font-size:13px}#creativeDirection input,#creativeDirection select,#creativeDirection textarea{margin:0;width:100%;max-width:none;background:#111719;border:1px solid #43534b;border-radius:8px;padding:10px;color:inherit;font:inherit}#creativeDirection textarea{min-height:90px;resize:vertical}#creativeDirection [hidden]{display:none}.creative-actions{display:flex;flex-wrap:wrap;gap:8px}`;
 document.head.append(css);
 const form=dialog.querySelector('form'), field=name=>form.elements.namedItem(name);
 const note=$('#creativeNote');
 const build=()=>{field('preview').value=buildCreativePrompt(Object.fromEntries(new FormData(form)));};
 const update=()=>{const video=field('kind').value==='video';$('#creativeMotion').hidden=!video;note.textContent=video?($('#videoEngine')?.value==='video_ltx'?'LTX-2.5: video con audio. Describe también los sonidos; la sincronización precisa depende del modelo.':'Wan: video sin audio. Describe movimiento, encuadre y escena.'):'FLUX: generación desde texto. Edición y referencias de imagen aún no están conectadas.';};
 field('kind').onchange=()=>{update();build();};
 for(const name of ['subject','scene','composition','lighting','style','motion'])field(name).addEventListener('input',build);
 $('#creativeBuild').onclick=build;
 $('#creativeUse').onclick=()=>{
  if(!field('subject').value.trim()){note.textContent='Describe primero el sujeto y el objetivo.';field('subject').focus();return;}
  if(!field('preview').value.trim())build();
  if($('#prompt').value.trim()&&!confirm('¿Reemplazar el borrador del mensaje con este prompt?'))return;
  try {window.JarvisWorkspace.selectProfile(field('kind').value==='video'?($('#videoEngine')?.value||'video'):field('kind').value);$('#prompt').value=field('preview').value;$('#prompt').dispatchEvent(new Event('input',{bubbles:true}));dialog.close();$('#prompt').focus();}catch(error){note.textContent=error.message;}
 };
 const open=()=>{field('kind').value=['video','video_ltx'].includes($('#mode').value)?'video':'image';update();if(!dialog.open)dialog.showModal();};
 const button=document.createElement('button');button.type='button';button.id='creativeOpen';button.textContent='Dirección creativa';button.onclick=open;
 $('.tool-row').append(button);
 const sync=()=>{button.hidden=!['image','video','video_ltx'].includes($('#mode').value);};
 $('#mode').addEventListener('change',sync);
 document.addEventListener('jarvis-profile-selected',sync);
 document.addEventListener('jarvis-route',sync);
 // Profile switches may originate outside the native selector (sidebar and history).
 const original=window.JarvisWorkspace.selectProfile;
 window.JarvisWorkspace.selectProfile=function(...args){const result=original.apply(this,args);sync();return result;};
 sync();
}
