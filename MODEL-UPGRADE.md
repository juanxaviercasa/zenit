# Evolución del especialista de programación

Qwen2.5 Coder 14B Q4_K_M sigue siendo el perfil activo. El dataset propio también contiene 32B Q4_K_M (19 851 336 800 bytes), pero no se carga junto al 14B. Montar más datasets de pesos no combina conocimiento ni entrena el modelo; hay que seleccionar un checkpoint y evaluarlo, o consultar documentos/código como contexto.

## Inventario Qwen3.8: inspección de cabecera GGUF

El 25 de octubre de 2026 se leyeron únicamente los primeros 1 MiB de cada archivo desde la API de Kaggle (Range HTTP 206); no se descargaron de nuevo los pesos completos.

- `Qwen3.8-9B-Distill-uncensored-heretic.Q4_K_M.gguf`: 5 780 091 232 bytes. Arquitectura declarada `qwen35`; la cabecera declara base Qwen/Qwen3.5-9B, 33 bloques y nombre Qwen3.8 9B Distill Uncensored Heretic. Es una variante comunitaria; no debe presentarse como un checkpoint oficial Qwen3.8-9B. Una cabecera no prueba procedencia criptográfica.
- `Qwen3.8-27B-Uncensored-Q4_K_M.gguf`: 16 810 714 528 bytes. Arquitectura `qwen35`, nombre interno `Abl 27b`, 65 bloques, sin procedencia base identificable en los metadatos inspeccionados. El nombre del archivo no basta para acreditar su origen.

El repositorio oficial sí publica Qwen3.8-27B: https://github.com/QwenLM/Qwen3.8 y https://huggingface.co/Qwen/Qwen3.8-27B. La documentación oficial contempla GGUF mediante runtimes compatibles. No identifica automáticamente estas dos conversiones privadas como oficiales.

## Orden de evaluación

1. Conservar Coder 14B como referencia; ejecutar pruebas idénticas de corrección de código, pruebas unitarias, propuestas JSON y uso de herramientas.
2. El derivado 9B existente ya se evaluó por separado, con contexto 4096 y runtime compatible con qwen35. Identidad, capas GPU y resultados quedaron registrados en CODING-EVALUATION.md. Continúa experimental.
3. Solo después evaluar 27B/32B. Los dos T4 no forman automáticamente una GPU de 32 GB: el reparto, la memoria de contexto y la RAM requieren medición real. El tamaño de archivo no acredita que quepa ni que resulte rápido.
4. Promover un candidato solo si mejora resultados sin regresiones. No sustituir el modelo estable ni encender varios simultáneamente por añadir datasets.

## Comparación realizada

El derivado 9B y la referencia Coder 14B cargaron todas sus capas en GPU (34/34 y 49/49, respectivamente), con contexto 4096. Ambos pasaron dos de tres tareas de código en el primer intento y tres de tres tras recibir una vez el fallo de una prueba. Ambos prepararon correctamente dos propuestas de comandos locales después de corregir la compatibilidad de los mensajes system. Las propuestas no se enviaron al conector de Kali.

Se conserva Coder 14B como opción estable. El 9B queda disponible como evaluación experimental; no se ha demostrado superioridad general ni se han validado sus herramientas como agente de programación completo. Resultados reproducibles: CODING-EVALUATION-RESULTS.json. El 27B comunitario se evalúa por separado en CODING-27B-EVALUATION.md; el 32B sigue pendiente. Ninguno se enciende automáticamente ni reemplaza al perfil estable.
