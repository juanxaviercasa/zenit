# Perfil de ciberseguridad — primera fase

El perfil `cyber` monta únicamente `juanxaviercasa/whiterabbitneo-cyber-warfare-suite-gguf`, en la cuenta principal. Registra `whiterabbit-cyber` en Ollama usando exclusivamente `WhiteRabbitNeo_WhiteRabbitNeo-V3-7B-Q4_K_M.gguf` (4 683 074 752 bytes), con contexto de 4096 tokens. El cargador comprueba nombre, tamaño y cabecera GGUF; no sustituye el modelo por los de 13B o 33B si falta el archivo de 7B. Esto no sustituye una verificación criptográfica de procedencia ni una evaluación de calidad.

Programación continúa usando Qwen2.5 Coder 14B Instruct abliterated Q4_K_M: `Qwen2.5-Coder-14B-Instruct-abliterated-Q4_K_M.gguf` (8 988 111 200 bytes), contexto de 8192 tokens y alias `qwen-coder`. Antes el cargador elegía el GGUF más pequeño del pack, que contiene las variantes 14B y 32B. Ahora el checkpoint 14B queda fijado explícitamente con las mismas comprobaciones. La implementación de Programación no se reemplaza por WhiteRabbitNeo.

El usuario elige un especialista antes de encender Kaggle y debe apagarlo antes de cambiar a otro. No se añaden descargas de modelos, credenciales ni servicios de pago. La sesión privada de texto comparte el controlador existente y monta el dataset del perfil elegido.

## Alcance de esta fase

Conversación y revisión de hallazgos, documentos o registros de auditorías autorizadas. El conector local puede solicitar al modelo activo una propuesta JSON de un comando, bajo los modos de aprobación ya existentes. Este cambio no amplía permisos locales, no elimina validaciones de comandos y no incorpora un bucle autónomo de auditoría. La entrada por dictado no se habilita específicamente para este perfil hasta verificarla.

La consulta documental actualizada (CVE/OWASP/MITRE), los perfiles Cisco Foundation-Sec y la evaluación comparativa de herramientas quedan para fases posteriores.

## Pruebas locales

76 pruebas Node aprobadas y seis pruebas Python del router y selección estricta de checkpoint: variante correcta, archivo ausente, tamaño incorrecto, cabecera inválida y nombre con ruta no permitido.

## Calibración y plantilla

La primera prueba funcional detectó dos fallos de calidad: mezcla de hallazgos y argumentos espurios en una propuesta de `pwd`. No se ejecutó la propuesta. Se añadió una plantilla ChatML explícita para el nuevo especialista, basada en `ollama/ollama/template/chatml.gotmpl` y compatible con los delimitadores de `DeepHat/DeepHat-V1-7B/chat_template.jinja`. La licencia de la plantilla está en CYBER-TEMPLATE-LICENSE.txt.

El router usa temperatura 0,1 en este perfil e instrucciones de idioma, separación de evidencias y campos JSON. Las propuestas siguen necesitando validación; el perfil se publica como experimental. Las herramientas nativas/autónomas no se anuncian como compatibles en esta fase. El arranque realiza una inferencia corta, además de cargar el modelo, antes de declararlo listo. `selected-model.json` conserva nombre, tamaño, familia y cuantización reportados por Ollama, sin credenciales.

## Resultado funcional

La segunda ejecución pasó el calentamiento con inferencia y separó dos hallazgos ficticios en español. No constituye una evaluación profesional: en propuestas JSON inventó un directorio y, en una conversación nueva con cwd explícito, sugirió ls cuando se pidió consultar el directorio actual. Por ello sigue experimental y sus propuestas desde el conector local requieren revisión y envío manual incluso cuando el modo general permite envío automático. No se ejecutó ningún comando durante estas pruebas. Programación conserva Qwen Coder.

## Contrato de propuestas locales

La consola envía `jarvis_task: local_command`; el router fuerza un esquema JSON con `argv`, `cwd` y `timeout`, o una pregunta de aclaración. Limita salida a 384 tokens y temperatura cero. Valida tipos, campos exactos, caracteres de control, cwd `.` y tiempo de 1 a 30 segundos. Rechaza invocaciones directas a shells/sudo. Hay una comprobación de regresión específica para consultas del directorio actual: exige `pwd` sin argumentos. No es un verificador semántico general ni un sandbox.

Si la propuesta falla, permite una sola corrección con el error de validación. Si vuelve a fallar, devuelve un error sin crear trabajos. El router nunca ejecuta comandos. El conector conserva sus comprobaciones y el especialista experimental requiere envío manual. Las validaciones estructurales no garantizan que cualquier otro comando cumpla el objetivo del usuario.

Pruebas de esta revisión: 12 casos Python (incluyen las regresiones observadas de ruta inventada, argumentos cwd, ls en lugar de pwd, reintento acotado y rechazo final). La conversación normal conserva su formato libre.

La prueba real de v30 detectó `question: pwd`, que no es una aclaración válida. Se añadió rechazo de aclaraciones demasiado cortas o sin signo de pregunta, también en el cliente; se conserva el carácter experimental. El refresco de estado de la consola ya no sobrescribe el resultado de una propuesta.
