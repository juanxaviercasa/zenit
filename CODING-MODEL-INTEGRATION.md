# Modelos seleccionables en programación y Kali

Programación permite seleccionar Coder 14B (estable), derivado 9B o comunitario 27B (experimentales). El selector determina qué perfil arranca y qué alias recibe Oracle. Automático recomienda 9B para consultas pequeñas, 14B para desarrollo habitual y 27B para objetivos amplios o entre módulos, mediante reglas locales visibles. La selección se resuelve antes de arrancar; no cambia durante una tarea. El Worker rechaza una tarea si el perfil encendido no coincide con el modelo elegido; no cambia a otra familia silenciosamente. Una sola sesión/modelo activo; apaga y espera el cierre para cambiar.

Kali utiliza el modelo de texto encendido en JARVIS. No requiere copiar pesos al PC ni cambiar el conector. Cada instrucción genera una propuesta y mantiene el modo de aprobación vigente. La conexión del dispositivo debe estar activa para ejecutar. No hay un bucle autónomo de auditoría. El soporte de propuestas no demuestra precisión para todas las herramientas de pentesting.

Desktop usa el mismo motor mediante jarvis-auto-router; su indicador reconoce los perfiles de evaluación. El parche del indicador se aplica al abrir de nuevo la aplicación, sin cerrar proyectos ni cambiar sus archivos.

Las pruebas de generación y ejecución de un proyecto se registran por separado: seleccionar un modelo no garantiza que interprete correctamente todos los esquemas de herramientas del agente.

Para los perfiles experimentales 9B y 27B, OpenHands utiliza únicamente la herramienta terminal y un máximo de 1024 tokens por respuesta. Ambos perfiles usan ahora contexto real 16384 y condensación a 8000 tokens. Las cifras 4096 y 8192 de los apartados siguientes son históricas. El agente escribe un archivo por llamada y puede ejecutar pruebas; Coder 14B conserva las herramientas y el límite de 1024 tokens del preset existente. Este ajuste reduce el volumen de las solicitudes, pero no garantiza disponibilidad del túnel ni convierte los checkpoints en agentes fiables para cualquier proyecto.

## Diagnóstico previo a la prueba de proyecto

La ejecución v35 seguía usando contexto 4096. El primer intento del preset completo produjo una solicitud de 4373 tokens, rechazada por Ollama. El intento con solo terminal creó stock.py y report.py, pero solicitudes posteriores alcanzaron exactamente el límite de 512 tokens y Ollama respondió HTTP 500; fue cancelado antes de completar sus pruebas. Se conservaron los archivos parciales. La revisión independiente también detectó que agrupaba importes usando solo el primer precio del SKU. Ninguno de esos intentos se considera validación completa.

El perfil 27B posterior usa contexto 8192, salida máxima 1024, condensación temprana y un solo reintento de inferencia. La nueva prueba exige explícitamente sumar los importes de cada fila y devolver la estructura acordada. Los resultados se registran después de ejecutarla.

OpenHands 1.58.1 rechaza por defecto contextos inferiores a 16384 tokens. Para los perfiles experimentales se activa ALLOW_SHORT_CONTEXT_WINDOWS únicamente en el proceso de esa tarea y se declara el presupuesto real al SDK. No se amplía ficticiamente el contexto del modelo ni se cambian permisos del dispositivo. Esta compatibilidad de contexto corto sigue siendo experimental y requiere validar cada clase de proyecto; no equivale a cumplir el contexto recomendado por OpenHands.

## Validación completa: 25 de octubre de 2026

La ejecución v36 cargó el 27B con contexto 8192 y 66/66 capas en dos T4. La instantánea de calentamiento registró 8277 y 8683 MiB usados, respectivamente; son valores puntuales. El agente creó stock.py, report.py y test_stock.py mediante siete acciones. Ejecutó python -m unittest -v con salida 0 y siete pruebas aprobadas. Los mismos archivos pasaron cuatro pruebas independientes de agrupación, importes por fila, orden, no mutación y TSV. Se observó condensación del historial y un error transitorio recuperado; no fue una ejecución sin errores.

La tarea 118fc229-d22b-491a-84b9-9ada0748e634 terminó en review en 250,6 segundos. Se revisó el código generado y se verificaron los SHA-256 de los tres archivos contra la copia persistida en Oracle después de apagar Kaggle. GetKernelSessionStatus confirmó COMPLETE. No se enviaron trabajos nuevos al dispositivo Kali.

El resultado valida este proyecto pequeño con 27B, no cualquier proyecto ni el agente 9B. Coder 14B sigue siendo la recomendación para desarrollo habitual. La validación posterior del 9B figura al final de este documento. Resultados estructurados: CODING-MODEL-INTEGRATION-RESULTS.json.

## Ampliación de contexto y prueba 9B

La ejecución v38 usa contexto real 16384 para el derivado 9B. /api/ps confirmó 5887271895 bytes de modelo, todos en VRAM, con una instantánea de 5743 MiB usados en una T4 y 0 en la otra. Los perfiles 9B y 27B pasan a 16384, sin ALLOW_SHORT_CONTEXT_WINDOWS. Las solicitudes transitorias se reintentan hasta tres veces, esperando entre 10 y 30 segundos.

La tarea 7b983a96-aaf9-4b21-8280-f235f05c4bdd terminó en review en 141 segundos: tres archivos y cinco pruebas ejecutadas por el agente. Los archivos exportados pasaron además cuatro pruebas independientes. El primer intento había fallado con HTTP 429 por otra respuesta en curso; el resultado corresponde al reintento completo. Kaggle confirmó COMPLETE para v38. Esto valida ese proyecto pequeño; no acredita precisión general.
