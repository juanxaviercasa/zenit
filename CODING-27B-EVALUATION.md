# Evaluación del checkpoint comunitario 27B

Se utiliza el archivo existente `Qwen3.8-27B-Uncensored-Q4_K_M.gguf` (16 810 714 528 bytes), en `juanxaviercasa/qwen3-8-uncensored-pentesting-gguf`. Su cabecera GGUF declara arquitectura `qwen35`, 65 bloques y nombre interno `Abl 27b`. Estos metadatos no acreditan que sea el checkpoint oficial Qwen3.8-27B ni prueban su procedencia criptográfica. No se copian ni publican de nuevo sus pesos.

El perfil `coding_eval_27b` se selecciona desde Modelos. Es independiente de `coding`, que conserva Coder 14B y contexto 8192. La evaluación utiliza contexto 4096, temperatura 0,2, una única solicitud/modelo simultáneo y `think: false` mediante API chat. Se reutilizan las mismas tres consignas y el evaluador de CODING-EVALUATION.md, más dos propuestas locales en modo Solicitar aprobación. Si un ejercicio falla, se permite una corrección con feedback de la prueba. No se envían trabajos al conector de Kali.

La documentación de Ollama explica que evalúa la VRAM disponible y reparte un modelo entre las GPU cuando no cabe por completo en una sola: https://docs.ollama.com/faq#how-does-ollama-load-models-on-multiple-gpus. No se presupone que dos T4 funcionen como una sola GPU de 32 GB ni que el tamaño de archivo sea toda la memoria necesaria.

Tras el calentamiento, `model-runtime.json` registra la versión de Ollama, los campos size/size_vram/context_length de /api/ps y una captura puntual de nvidia-smi (nombre y memoria total/usada de cada GPU). No registra claves ni identificadores privados del equipo. La memoria es una instantánea de ese momento; no representa un máximo continuo. Las capas realmente descargadas a GPU se comprueban en ollama.log al cerrar la ejecución.

## Resultado confirmado: 25 de octubre de 2026

La ejecución v34 terminó con estado COMPLETE. Ollama 0.40.11 cargó 66/66 capas en GPU. La instantánea después del calentamiento registró 7847 MiB y 8343 MiB usados en las dos T4 de 15360 MiB; /api/ps informó contexto 4096 y size_vram igual a size (16 714 395 809 bytes). Son medidas puntuales, no máximos de consumo.

| Perfil | Código al primer intento | Tras un feedback | Propuestas locales |
| --- | --- | --- | --- |
| Derivado 9B | 2/3 | 3/3 | 2/2 |
| Coder 14B, referencia | 2/3 | 3/3 | 2/2 |
| Comunitario 27B | 3/3 | 3/3, sin corrección necesaria | 2/2 |

El 27B resolvió stable_unique, merge_intervals y parse_ports sin modificar las entradas. Preparó pwd y uname -r con directorio relativo punto y límite de 5 segundos. Se mantuvo Solicitar aprobación y no se enviaron trabajos al dispositivo; su historial siguió en tres trabajos previos.

Se conserva Coder 14B como estable. El 27B queda como candidato experimental: esta pequeña prueba muestra viabilidad en dos T4 y mejor corrección inicial en estas tres tareas, pero no acredita superioridad general, velocidad comparable ni herramientas de agente autónomo. Falta evaluar un proyecto con varios archivos y sus pruebas. No se duplicaron datasets ni pesos. La sesión ajena de la cuenta no se modificó.

Resultados estructurados: CODING-27B-RESULTS.json. Código del evaluador: coding_evaluation.py; consignas: coding-evaluation-cases.json.

El resultado anterior corresponde a v34 y contexto 4096. La integración posterior con OpenHands amplía el perfil 27B a 8192: el preset produjo una solicitud de 4373 tokens, superior al contexto inicial. Véase CODING-MODEL-INTEGRATION.md para la validación del agente y sus límites.
