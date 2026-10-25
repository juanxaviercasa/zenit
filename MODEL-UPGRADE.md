# Evolución del especialista de programación

Qwen2.5 Coder 14B Q4_K_M sigue siendo el perfil activo. El dataset propio también contiene 32B Q4_K_M (19 851 336 800 bytes), pero no se carga junto al 14B. Montar más datasets de pesos no combina conocimiento ni entrena el modelo; hay que seleccionar un checkpoint y evaluarlo, o consultar documentos/código como contexto.

## Inventario Qwen3.8: inspección de cabecera GGUF

El 25 de octubre de 2026 se leyeron únicamente los primeros 1 MiB de cada archivo desde la API de Kaggle (Range HTTP 206); no se descargaron de nuevo los pesos completos.

- `Qwen3.8-9B-Distill-uncensored-heretic.Q4_K_M.gguf`: 5 780 091 232 bytes. Arquitectura declarada `qwen35`; la cabecera declara base Qwen/Qwen3.5-9B, 33 bloques y nombre Qwen3.8 9B Distill Uncensored Heretic. Es una variante comunitaria; no debe presentarse como un checkpoint oficial Qwen3.8-9B. Una cabecera no prueba procedencia criptográfica.
- `Qwen3.8-27B-Uncensored-Q4_K_M.gguf`: 16 810 714 528 bytes. Arquitectura `qwen35`, nombre interno `Abl 27b`, 65 bloques, sin procedencia base identificable en los metadatos inspeccionados. El nombre del archivo no basta para acreditar su origen.

El repositorio oficial sí publica Qwen3.8-27B: https://github.com/QwenLM/Qwen3.8 y https://huggingface.co/Qwen/Qwen3.8-27B. La documentación oficial contempla GGUF mediante runtimes compatibles. No identifica automáticamente estas dos conversiones privadas como oficiales.

## Orden de evaluación

1. Conservar Coder 14B como referencia; ejecutar pruebas idénticas de corrección de código, pruebas unitarias, propuestas JSON y uso de herramientas.
2. Probar por separado el derivado 9B existente, con contexto inicial 4096 y runtime que soporte qwen35, registrando identidad real, memoria, capas GPU, tiempos y resultados. Es candidato, todavía no un perfil validado ni activo.
3. Solo después evaluar 27B/32B. Los dos T4 no forman automáticamente una GPU de 32 GB: el reparto, la memoria de contexto y la RAM requieren medición real. El tamaño de archivo no acredita que quepa ni que resulte rápido.
4. Promover un candidato solo si mejora resultados sin regresiones. No sustituir el modelo estable ni encender varios simultáneamente por añadir datasets.
