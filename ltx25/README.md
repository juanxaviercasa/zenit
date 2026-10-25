# LTX-2.5 con audio en Kaggle gratuito

Prueba real completada el 25 de octubre de 2026 en `juanxaviercasa/jarvis-ltx25-audio-video-probe`, versión 3. ComfyUI terminó en 262,88 segundos de inferencia; la preparación de esta sesión tardó unos 11 minutos. Resultado: MP4 640×384, 97 cuadros, 24 fps, 4,0417 s, audio estéreo 48 kHz. Se inspeccionaron cinco cuadros: campana y mano reconocibles. Se decodificó el audio: señal finita, RMS 0,0376, pico 0,3694, sin silencio total ni saturación. La calidad auditiva y la sincronía perceptual requieren escucha humana.

**Pesos persistentes propios:** los dos datasets están privados y Ready en la cuenta principal:
- https://www.kaggle.com/datasets/juanxaviercasa/ltx25-video-audio-core — 18,5 GB
- https://www.kaggle.com/datasets/juanxaviercasa/ltx25-gemma4-int8 — 15,37 GB

Ambos contienen la licencia original y su manifiesto SHA-256. La sincronización automática con los notebooks de archivado está desactivada. El generador usa únicamente estas copias, sin fallback al dataset público. La verificación completa SHA-256 desde ambos datasets propios terminó correctamente en CPU (notebook versión 1, estado COMPLETE). Los cinco archivos coinciden con la configuración que generó el clip.

## Configuración validada

DiT Q4 GGUF + codificador nativo Gemma 4 INT8 ConvRot. ComfyUI con `--lowvram --reserve-vram 2 --force-fp16 --disable-pinned-memory`, manteniendo DynamicVRAM habilitado. Con DynamicVRAM desactivado, lowvram envía el codificador a CPU; esa combinación fue descartada. El codificador Gemma 4 GGUF tampoco está admitido por la revisión fijada de ComfyUI-GGUF.

Se conserva el muestreo de dos etapas del template oficial (8+3 pasos, mismas sigmas, CFG de audio/video 1). Se cambia resolución a 640×384, duración a 97 cuadros, prompt y VAE convolucional con decodificación por mosaicos. No se necesitan kernels FP4/FP8 nativos de una GPU moderna: la cuantización y offload de esta configuración sí se ejecutaron en T4. El máximo observado en una muestra del monitor fue 12.301 MiB de VRAM. Solo se usó una de las dos T4; no se suman sus memorias.

Los scripts fijan commits, comprueban tamaños y registran uso de GPU. No contienen claves ni abren túneles. El servidor se cierra al terminar o fallar, y Kaggle confirmó COMPLETE tras la prueba. Se puede cambiar el prompt mediante `JARVIS_LTX25_PROMPT` sin editar el flujo.

`archive_on_kaggle.py` prepara dos salidas de CPU de menos de 20 GB, calcula SHA-256 y conserva la licencia original. La función nativa Notebook Output → Dataset permite conservarlas en la cuenta principal sin transferir todos los bytes por el PC. No incluye el codificador GGUF incompatible ni LoRAs no utilizados.

`kaggle_probe.py` ya exige los dos datasets propios y valida sus manifests; no tiene fallback al dataset público. `JARVIS_LTX25_PREFLIGHT_ONLY=1` permite comprobar todos sus SHA-256 en CPU. La inferencia vuelve a verificar el SHA-256 durante la copia a scratch.

`launch_ltx25.py --prompt "..."` permite lanzar el notebook privado con un prompt sin insertar credenciales en su código. Requiere la credencial oficial Kaggle local y rechaza otra ejecución si hay una sesión activa. Añadir `--preflight` comprueba los datos sin GPU. No está integrado todavía en el selector multimedia del frontend de JARVIS.

Fuentes:
- https://docs.ltx.io/open-source-model/getting-started/system-requirements/
- https://huggingface.co/Lightricks/LTX-2.5
- https://www.kaggle.com/product-announcements/735239
- https://www.kaggle.com/datasets/selenagomezrealai/ltx-2-5-gguf-q4-complete-stack/versions/1
- https://github.com/Comfy-Org/workflow_templates/blob/67984637eefcd4825dcf5c134e39034785be1682/templates/video_ltx2_5_t2v.json
- https://github.com/city96/ComfyUI-GGUF/tree/6ea2651e7df66d7585f6ffee804b20e92fb38b8a


## Notebook privado y llamada

https://www.kaggle.com/code/juanxaviercasa/jarvis-ltx25-audio-video

Los pesos permanecen en los datasets cuando termina la sesión. `/kaggle/temp` solo contiene una copia efímera de trabajo para acelerar las lecturas; no es la copia de conservación. Los MP4 de cada ejecución quedan en Output y conviene descargarlos o guardarlos aparte.

La versión 3 del notebook se guardó como JSON ipynb con QUICK_SAVE y terminó en COMPLETE en modo GPU T4, sin ejecutar otra inferencia. Queda preparada para nuevas generaciones. La prueba de integridad y los SHA-256 se conservan en `owned-datasets-validation.json` y `validated-weights.json`. El template oficial se archiva en `reference-workflow.json`, bajo la licencia MIT adjunta en `WORKFLOW-LICENSE.txt`.
