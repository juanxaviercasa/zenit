# Estado de JARVIS — 25 de octubre de 2026

Este documento resume el estado vigente. Los informes de evaluación describen ejecuciones concretas y conservan sus fallos históricos; no prometen que todas las tareas futuras funcionen.

| Función | Estado comprobado | Límite relevante |
|---|---|---|
| Web Cloudflare | Acceso, espacios, proyectos, conectores, biblioteca | Una sesión de inferencia activa a la vez; disponibilidad y cuota de Kaggle |
| Programación 27B | Contexto real 32768, dos proyectos reparados y comprobaciones independientes; corrección automática acotada | Los resultados se revisan; no se modificaron ni entrenaron pesos |
| Modelos 9B/14B | Evaluaciones de código registradas y selección por alcance | No equivalen al mismo nivel de validación del agente 27B |
| Desktop 0.2.3 Linux x64 | Paquete publicado con SHA-256, 19 pruebas, propuesta real de IA y persistencia local | Sesión independiente de la web; micrófono físico pendiente |
| Imágenes FLUX | PNG real, descarga y recuperación tras recarga | Archivos temporales en Kaggle hasta descargar o guardar en Drive |
| Video Wan y LTX-2.5 | MP4 real; LTX incluye pista de audio y copia verificada en Drive | Calidad acústica y sincronización requieren evaluación humana |
| GitHub y Drive | OAuth y lectura real de repositorios/archivos | No implica acceso general a cualquier archivo de Drive o repo privado |
| Kali local | Conector y consola; permisos explícitos por modo | Ejecuta con los permisos del usuario local y depende del conector abierto |
| Navegador remoto | Navegación y capturas reales en Oracle | Experimental: la prueba de dos documentos no completó toda la verificación |
| Dictado | Grabación a Whisper y controles de cancelación; 11 regresiones de voz | Ruta de archivo a Whisper verificada con voz sintética; micrófono físico pendiente |
| Música, OCR y búsqueda documental con citas | Pendientes | No se presentan como funciones disponibles |

## Distribución actual

La cuenta principal conserva sus datasets. La cuenta 4 (`xaviercabello`) tiene lectura del Qwen 2.5 7B privado, que sigue privado; no es una copia de pesos. El motor avanzado se verificó en esa cuenta con dos T4, 66 capas en GPU y contexto 32K. Su ejecución v1 terminó con estado COMPLETE. Conversación Qwen 7B también arrancó en esa cuenta y respondió correctamente la prueba JSON (17+25=42, idioma español). Coder 14B también arrancó y ejecutó dos tareas reales. Pasó 6/7 grupos independientes (incluidos 100 casos aleatorios), pero falló al rechazar True incluso tras recibir el diagnóstico; la corrección declarada no estaba en los archivos. No se considera una reparación aprobada. Las cuentas no se suman como una sola GPU ni eliminan límites del proveedor.

## Uso y guardado

1. Elige Conversación, Programación, Imágenes, Video o Navegador antes de encender.
2. Espera las etapas reales del motor; no se muestra un porcentaje ficticio.
3. En programación, define un objetivo verificable y revisa los cambios y comprobaciones.
4. En Desktop, abre una carpeta: los archivos y sus versiones permanecen en tu equipo. En Oracle, los archivos de tarea quedan en su espacio de trabajo; exporta o sincroniza el trabajo importante.
5. El historial del chat puede ser local al navegador. Un proyecto sincronizado y un archivo multimedia guardado en Drive tienen persistencia distinta. Vincular Drive no guarda automáticamente cualquier archivo subido.
6. Apaga la IA para liberar recursos. El heartbeat se consulta cada 30 segundos; las tareas activas renuevan una concesión corta. La cuota se consulta al pulsar Actualizar, no cada cinco segundos.
7. Si un arranque queda sin confirmar, comprueba su cierre en Kaggle. El botón de reconciliación solo confirma estados terminales del mismo notebook; no lanza otra sesión.

## Prueba de voz sintética

El WebSocket autenticado de Oracle procesó voz sintetizada en español mediante Whisper → Qwen/Kaggle → Kokoro y devolvió 378240 bytes PCM de 24 kHz (7,88 segundos). La carga de un WAV desde la web también llegó a Whisper. La transcripción sintetizada tuvo errores: esto valida el transporte, no precisión acústica ni el micrófono físico.

## Cierre pendiente

- Mejorar la reparación autónoma del 14B: su última prueba no superó el contrato independiente. Mantener revisión y pruebas protegidas.
- Completar una prueba reproducible de navegador con varias páginas antes de declararlo estable.
- Verificar micrófono físico y conversación de voz en el equipo del usuario.
- Mantener pruebas de regresión y copias de seguridad: una evaluación aprobada no garantiza ausencia de errores.

Informes: [27B y reparación](CODING-27B-32K-RESULTS.json), [evaluación de modelos](CODING-EVALUATION.md), [video](VIDEO-VALIDATION.md), [LTX](LTX25-INTEGRATION.md), [Desktop](desktop/README.md).

Los informes nuevos de programación incluyen hasta 1500 caracteres finales de la salida real de cada comando registrado. El resumen del modelo no reemplaza esa evidencia.
