# Video y conservación de resultados

Wan sigue experimental para uso general. El flujo oficial ComfyUI produjo un clip corto visualmente coherente; véase la validación al final. Los presets siguientes describen ensayos históricos sustituidos por el flujo oficial.
Se añadió un preset `draft` limitado a 320×192, 9 cuadros y 8 pasos, y se mantiene
`standard` a 640×384, 17 cuadros y 20 pasos. El servidor ignora tamaños arbitrarios;
solo acepta estos nombres de preset. Las pruebas rápidas verifican el recorrido,
no equivalen a una evaluación de calidad del modelo.

La sesión anterior de juxacasa/jarvis-video-engine seguía RUNNING sin heartbeat
cuando se solicitó su apagado. No se lanzó una segunda sesión. El nuevo preset
requiere un arranque con la plantilla actual después del cierre confirmado.

El botón Guardar en Drive sube el PNG o MP4 ya recuperado en el navegador a la
cuenta conectada mediante drive.file. No cambia sus permisos ni lo hace público.
Solo acepta hasta 20 MB, comprueba firma de archivo, limita lectura y espera,
no guarda bytes en el Durable Object y no devuelve el token OAuth. Se conserva
un identificador del archivo en el historial local para evitar repetir el clic.
El botón es manual; no se promete guardado automático. La subida real a Drive
sigue pendiente de prueba. Si Drive falla, descarga antes de apagar Kaggle.

Verificación: 61 pruebas Node y 3 Python multimedia pasan con servicios simulados.
No sustituyen reproducción y descarga de un clip real ni subida real a Drive.

## Diagnóstico de la ejecución 362010474

La ejecución llegó a listo con dos T4. Tras solicitar un clip rápido, el último
registro de video fue «cargando codificador en la segunda T4», antes de su primer
contador de tensores. Se canceló ese intento y Kaggle confirmó CANCEL_ACKNOWLEDGED.
No produjo un MP4 validado. Se añadió copia secuencial del checkpoint a una caché
en /kaggle/temp, comprobación de espacio y tamaño, limpieza de copia parcial,
contadores de bytes y trazas periódicas de bloqueo. Es una hipótesis de corrección
del acceso al dataset; todavía necesita una ejecución real.

El guardado de PNG en Drive sí se comprobó con el resultado real de FLUX: creación
y posterior listado con el conector existente. No se cambiaron permisos del archivo.

## Resultado visual del primer MP4

Se generó y descargó un MP4 de 320×192, 9 cuadros, 0,375 s, 111145 bytes.
El navegador lo decodificó y Drive confirmó el guardado. Sin embargo, la inspección
visual mostró manchas de color, sin el objeto solicitado: la calidad NO está
validada. Se separa este diagnóstico técnico del ensayo visual de 49 cuadros
y 50 pasos (~2,04 s), todavía no probado. Se comprueban valores finitos en
la salida del modelo; esto detecta corrupción numérica, pero no garantiza calidad
semántica. No se ha resuelto aún la compatibilidad visual de Wan FP16 en T4.

## Cambio a la referencia oficial ComfyUI

Fuentes primarias revisadas:
- https://github.com/Wan-Video/Wan2.2#run-text-image-to-video-generation
- https://docs.comfy.org/tutorials/video/wan/wan2_2
- https://github.com/Comfy-Org/workflow_templates/blob/67984637eefcd4825dcf5c134e39034785be1682/templates/video_wan2_2_5B_ti2v.json

El flujo nativo de Wan recomienda al menos 24 GB en una GPU; dos T4 no forman una
sola GPU de 32 GB. ComfyUI documenta offload para VRAM menor. Se reemplazó la ruta
activa por ComfyUI nativo: pesos oficiales repaquetados FP16, codificador UMT5 FP8
escalado, VAE oficial, precisión de carga por defecto, ModelSamplingSD3 shift 8,
UniPC, scheduler simple, CFG 5, 20 pasos y 1280×704. El flujo de referencia está
archivado en wan-reference-workflow.json y conserva su licencia. Solo se varían
prompt, semilla, prefijo de salida y length (49 cuadros para ~2,04 segundos,
frente a 121 cuadros del ejemplo). No se usa el parche de atención o T5 anterior.

Los tres pesos se descargan del commit ee6f4a40737a995bf5818954cfce6d59443b0f04 de
Comfy-Org/Wan_2.2_ComfyUI_Repackaged. Se verifican tamaño y SHA256 publicados por
Hugging Face antes de iniciar el servidor. Quedan en /kaggle/temp, sin publicarse
como resultados. El motor sigue EXPERIMENTAL hasta inspeccionar un MP4 coherente.

## Validación real — 25 de octubre de 2026

El flujo oficial produjo un MP4 de 1280×704, 49 cuadros, 24 fps y 2,0417 s,
semilla 2654350005, trabajo 632cea60ed5e9c11fb313a03f0915772. Se inspeccionaron
los cuadros inicial, central y final: estación de metro, músicos con guitarra
y pasajeros reconocibles, coherentes con el prompt del ejemplo oficial.
El navegador cargó el video con readyState 4, sin error de decodificación.
La interfaz confirmó el guardado real del MP4 en Google Drive.

Esta prueba valida un clip corto con 20 pasos; no valida todavía 121 cuadros,
resoluciones diferentes ni calidad consistente para cualquier prompt. El primer
clip de manchas quedó descartado y no se utiliza como evidencia de calidad.
El diagnóstico ahora consulta comfy.log y conserva video-generation.log como
fallback para sesiones anteriores. El historial ofrece un enlace permanente
a la copia de Drive cuando existe, incluso tras apagar Kaggle.
