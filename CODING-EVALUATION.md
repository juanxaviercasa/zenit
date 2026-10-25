# Comparación de modelos de programación

El banco de evaluación mantiene el perfil estable `coding` y añade dos perfiles separados: `coding_eval` (derivado comunitario 9B cuyo GGUF declara base Qwen3.5-9B) y `coding_eval_14b` (el mismo checkpoint Coder 14B estable, con contexto reducido para comparar). Ambos usan contexto 4096, temperatura 0,2 y el mismo límite de salida. En el 9B se solicita `think: false` mediante la API chat; el 14B no es un modelo con ese modo.

Los perfiles se eligen antes de encender Kaggle. La referencia 14B se puede seleccionar desde Modelos, sin alterar el contexto 8192 del espacio estable de programación. Solo se ejecuta un motor a la vez. No se crean ni duplican datasets de pesos.

## Protocolo

`coding-evaluation-cases.json` contiene tres consignas idénticas, cada una en conversación nueva: duplicados estables, fusión de intervalos y puertos. `coding_evaluation.py respuestas.json` evalúa las funciones generadas con casos normales, límites y conservación de la entrada. El archivo de respuestas es una lista de objetos con `id` y `answer`. Se admite código directo o un bloque Python cercado.

El evaluador está dirigido a estas funciones simples en Linux: rechaza imports y capacidades ajenas al ejercicio; ejecuta en un proceso separado, con builtins reducidos y límites de CPU/memoria/tiempo. No es un sandbox general para proyectos arbitrarios. Las funciones no reciben acceso a archivos, red o credenciales. Las fixtures usadas para comprobar el evaluador no se cuentan como respuestas de modelos.

Las propuestas locales se comprueban por separado en modo Solicitar aprobación, sin enviarlas al dispositivo: directorio actual (`pwd`) y versión del kernel (`uname -r`). Se registra la primera respuesta y, si procede, una corrección con el fallo de prueba. Es una evaluación pequeña, no un benchmark general ni una garantía de calidad profesional. No se usa el tiempo observado en el navegador como medida precisa de tokens por segundo.

## Compatibilidad detectada

La primera ejecución del 9B descargó los pesos temporales desde el dataset propio, identificó familia `qwen35`, 9.2B, Q4_K_M y contexto 4096. Ollama confirmó 34/34 capas en GPU. Las tres solicitudes de código funcionaron. Las propuestas locales fallaron por `System message must be at the beginning`: la plantilla no acepta las dos instrucciones system que estaba enviando el router. Se añadió normalización a una sola instrucción system inicial, conservando el contenido y sin modificar los mensajes originales. La regresión tiene pruebas unitarias y se verificó después en GPU: las dos propuestas de comandos se prepararon correctamente.

## Criterios de promoción

El candidato continúa experimental. Una respuesta sintácticamente válida no basta: debe cumplir las pruebas, respetar el contrato de herramientas y completar una tarea real de desarrollo antes de sustituir el perfil estable. El de 27B y el Coder 32B permanecen fuera de este banco inicial.

## Resultado de la comparación

| Modelo | Código, primer intento | Después de un feedback | Propuestas locales |
|---|---:|---:|---:|
| Coder 14B Q4_K_M | 2/3 | 3/3 | 2/2 |
| Derivado Qwen3.5-9B Q4_K_M | 2/3 | 3/3 | 2/2 |

Ambos modificaban la entrada en fusión de intervalos. Se les proporcionó la misma descripción del fallo (`input list was mutated`) junto con su solución anterior; ambos lo corrigieron y pasaron las mismas pruebas. Las otras dos tareas fueron duplicados estables y puertos. El caso `+80` se excluyó del evaluador porque la consigna no prohibía expresamente signos; no se usó como fallo del modelo.

Las propuestas se comprobaron con modo Solicitar aprobación. El historial permaneció en tres trabajos previos: no se enviaron nuevos trabajos al agente local. Las funciones Python se evaluaron por separado con los límites descritos arriba.

Las ejecuciones privadas fueron v31 (9B inicial), v32 (14B) y v33 (9B con corrección de compatibilidad y feedback). La versión inicial v31 tuvo el fallo técnico de plantilla; no se cuenta como fallo semántico del modelo en las propuestas. La API de Kaggle confirmó COMPLETE en las tres, sin GPU activa al finalizar. Los metadatos y resultados consolidados están en CODING-EVALUATION-RESULTS.json.

Validación de código de JARVIS: 77 pruebas Node y 15 Python aprobadas. La igualdad en tres ejercicios no permite afirmar igualdad general ni mayor velocidad. Se mantiene la opción estable y se ofrece 9B como alternativa experimental para evaluación, sin activar 27B/32B.
