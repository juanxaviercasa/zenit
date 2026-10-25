# LTX-2.5: comprobación en Kaggle gratuito

Estado: prueba GPU aislada enviada; todavía no integrado ni validado en JARVIS.

La referencia completa oficial pide 32 GB VRAM y 32 GB RAM. Kaggle ofrece T4x2 de 16 GB cada una y unos 29 GB RAM; no se presupone que sus VRAM se sumen. La ruta probada usa DiT Q4 GGUF + codificador oficial INT8 ConvRot, offload lowvram, FP16 en T4 y VAE convolucional con decodificación en mosaicos.

Se reutiliza el dataset público selenagomezrealai/ltx-2-5-gguf-q4-complete-stack (versión de sus archivos y tamaños verificados antes de usar). No se crean copias de decenas de GB. El script falla si un tamaño no coincide.

Se conserva el muestreo de dos etapas del template oficial de ComfyUI (8+3 pasos, CFG video/audio 1, mismas sigmas); se cambia carga a GGUF, resolución a 640×384, duración a 97 cuadros/24 fps, prompt de campana y VAE conv por memoria. La prueba debe producir un MP4 con pista de audio y contenido reconocible antes de anunciar disponibilidad. No abre túneles ni contiene credenciales. Termina el servidor GPU al acabar o fallar. Límite de inferencia: una hora.

Fuentes:
- https://docs.ltx.io/open-source-model/getting-started/system-requirements/
- https://huggingface.co/Lightricks/LTX-2.5
- https://www.kaggle.com/product-announcements/735239
- https://www.kaggle.com/datasets/selenagomezrealai/ltx-2-5-gguf-q4-complete-stack
- https://github.com/Comfy-Org/workflow_templates/blob/67984637eefcd4825dcf5c134e39034785be1682/templates/video_ltx2_5_t2v.json
- https://github.com/city96/ComfyUI-GGUF/tree/6ea2651e7df66d7585f6ffee804b20e92fb38b8a

La primera ejecución falló antes del muestreo: ComfyUI-GGUF no admite Gemma 4 como codificador. La revisión usa CLIPLoader nativo y el INT8 ya incluido en el mismo dataset. Se copian secuencialmente los archivos a scratch para evitar mmap lento sobre el montaje; no se suben ni duplican como otro dataset.
