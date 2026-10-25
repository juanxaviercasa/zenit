# Modelos seleccionables en programación y Kali

Programación permite seleccionar Coder 14B (estable), derivado 9B o comunitario 27B (experimentales). El selector determina qué perfil arranca y qué alias recibe Oracle. Automático mantiene Coder 14B. El Worker rechaza una tarea si el perfil encendido no coincide con el modelo elegido; no cambia a otra familia silenciosamente. Una sola sesión/modelo activo; apaga y espera el cierre para cambiar.

Kali utiliza el modelo de texto encendido en JARVIS. No requiere copiar pesos al PC ni cambiar el conector. Cada instrucción genera una propuesta y mantiene el modo de aprobación vigente. La conexión del dispositivo debe estar activa para ejecutar. No hay un bucle autónomo de auditoría. El soporte de propuestas no demuestra precisión para todas las herramientas de pentesting.

Desktop usa el mismo motor mediante jarvis-auto-router; su indicador reconoce los perfiles de evaluación. El parche del indicador se aplica al abrir de nuevo la aplicación, sin cerrar proyectos ni cambiar sus archivos.

Las pruebas de generación y ejecución de un proyecto se registran por separado: seleccionar un modelo no garantiza que interprete correctamente todos los esquemas de herramientas del agente.

Para los perfiles experimentales 9B y 27B, OpenHands utiliza únicamente la herramienta terminal y un máximo de 1024 tokens por respuesta. El 27B usa contexto 8192 y condensación de historial antes de agotarlo; el 9B conserva contexto 4096 con un umbral de condensación menor. El agente escribe un archivo por llamada y puede ejecutar pruebas; Coder 14B conserva las herramientas y el límite de 1024 tokens del preset existente. Este ajuste reduce el volumen de las solicitudes, pero no garantiza disponibilidad del túnel ni convierte los checkpoints en agentes fiables para cualquier proyecto.

## Diagnóstico previo a la prueba de proyecto

La ejecución v35 seguía usando contexto 4096. El primer intento del preset completo produjo una solicitud de 4373 tokens, rechazada por Ollama. El intento con solo terminal creó stock.py y report.py, pero solicitudes posteriores alcanzaron exactamente el límite de 512 tokens y Ollama respondió HTTP 500; fue cancelado antes de completar sus pruebas. Se conservaron los archivos parciales. La revisión independiente también detectó que agrupaba importes usando solo el primer precio del SKU. Ninguno de esos intentos se considera validación completa.

El perfil 27B posterior usa contexto 8192, salida máxima 1024, condensación temprana y un solo reintento de inferencia. La nueva prueba exige explícitamente sumar los importes de cada fila y devolver la estructura acordada. Los resultados se registran después de ejecutarla.
