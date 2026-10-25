# LTX-2.5 en JARVIS

En Video, «Modelo de video» permite elegir Wan sin audio o LTX-2.5 con audio antes de encender el motor. LTX usa el notebook privado `juanxaviercasa/jarvis-ltx25-audio-video`, autenticado con la cuenta principal. No reutiliza el notebook de video de la cuenta 2.

Solo monta los datasets propios `juanxaviercasa/ltx25-video-audio-core` y `juanxaviercasa/ltx25-gemma4-int8`. La preparación copia secuencialmente los cinco pesos a almacenamiento temporal y verifica sus SHA-256 contra los manifiestos. Los originales siguen persistidos como datasets privados. No se descarga de nuevo el modelo desde un tercero.

El adaptador usa el mismo grafo de la prueba real de T4: 640 × 384, 97 cuadros a 24 fps, audio integrado, DiT Q4 y Gemma4 INT8 ConvRot. Conserva DynamicVRAM y las revisiones de ComfyUI/GGUF verificadas. El primer arranque necesita copiar unos 34 GB y preparar dependencias; la generación no es instantánea. Solo se admite una generación simultánea, con un límite de 25 minutos por trabajo y el apagado de sesión existente.

El MP4 conserva la pista de audio y utiliza la misma descarga autenticada y guardado en Drive. Los archivos de trabajo siguen siendo temporales hasta descargarlos o guardarlos en Drive.

Validación previa del modelo: `ltx25/owned-datasets-validation.json` y `ltx25/README.md`. Pruebas locales: 68 Node y 9 Python. La inspección estructural no sustituye escuchar y valorar la sincronización del resultado.

## Prueba completa desde JARVIS — 25 de octubre de 2026

La versión 5 del notebook superó el recorrido real: botón de encendido, cinco pesos propios verificados, túnel registrado, generación desde el mensaje, recuperación tras recargar durante la generación, reproducción hasta el final, descarga, guardado en Drive y apagado por botón. Kaggle confirmó `COMPLETE` y JARVIS mostró IA apagada. El enlace a Drive sobrevivió a la recarga y su descarga tiene el mismo SHA-256 que el MP4 original.

El arranque registró 587,9 segundos y la inferencia 255,93 segundos. El archivo de 436 915 bytes contiene 97 cuadros a 24 fps (640 × 384, 4,04 segundos) y audio estéreo a 48 kHz. La señal de audio no es silenciosa; no se observaron errores de memoria. Los fotogramas muestran una campana y una mano con movimiento. Esto no acredita por sí solo fidelidad acústica ni sincronización semántica: requieren escucha humana. Las medidas y comprobaciones están en `LTX25-LIVE-VALIDATION.json`.

El cliente ahora reintenta solo consultas de estado ante fallos temporales; nunca reenvía automáticamente una generación. Una consulta fallida conserva el trabajo para recuperarlo al recargar, y las tarjetas muestran resolución, duración, fps y audio cuando esos datos existen. Las etiquetas de progreso distinguen LTX de FLUX. Los fallos transitorios se probaron con simulaciones; la recuperación por recarga se probó en esta sesión real.
