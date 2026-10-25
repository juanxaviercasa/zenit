# Inferencia larga del 27B

Solo el perfil coding_eval_27b utiliza trabajos asíncronos entre el Worker y Kaggle. POST /v1/chat/jobs/{id} reserva una generación y responde inmediatamente; GET consulta el mismo trabajo. El ID tiene 32 caracteres hexadecimales. Repetir el POST con idéntico cuerpo recupera el trabajo; un cuerpo diferente devuelve 409. Todas las rutas requieren la clave temporal de esa sesión, con respuestas no almacenables en caché.

Kaggle conserva hasta 64 resultados en memoria durante diez minutos después de terminar. Una sola generación puede estar activa. Reiniciar el proceso de Kaggle pierde estos resultados; los proyectos guardados en Oracle son independientes y permanecen allí.

El Worker consulta con espera adaptativa de 2 a 15 segundos, hasta ocho minutos y un máximo de 45 peticiones externas. Tolera cinco errores de transporte consecutivos sin crear otro ID. El límite deja margen respecto a las 50 subpeticiones del plan gratuito documentadas por Cloudflare: https://developers.cloudflare.com/workers/platform/limits/. El cliente de Oracle permite 600 segundos por respuesta; Ollama tiene una espera de lectura de 420 segundos. No se cambia de modelo silenciosamente.

El adaptador conserva finish_reason=length cuando Ollama recorta la salida y no convierte ese texto en herramientas ejecutables. También transmite los contadores de tokens que realmente informa Ollama, cuando están disponibles.

El 27B pasa a una configuración de 32768 tokens de contexto, salida máxima 4096 y condensación a 20000. La retención de contexto fue comprobada con 20.070 tokens de entrada y un marcador inicial recuperado exactamente; respondió en 59,96 segundos. La reparación dirigida del dashboard aprobó 13 grupos externos y 900 casos adicionales. Un proyecto distinto de seis módulos aprobó 30 pruebas propias y 17 grupos externos. Estos resultados funcionales no demuestran fiabilidad universal. El 9B mantiene 16384 y Coder 14B, 8192. La cabecera del GGUF 27B declara contexto nativo 262144, pero no acredita la procedencia exacta de sus pesos.

Se fija Ollama 0.40.11 para el 27B y se comprueba su versión antes de conectarlo. La instalación usa el mecanismo OLLAMA_VERSION de la documentación oficial: https://docs.ollama.com/linux#installing-specific-versions. OpenHands e imagen del agente siguen en 1.58.1.

El servicio limita las tareas del 27B a treinta minutos; las otras conservan quince. Oracle comunica cada treinta segundos si tiene tareas activas. Eso renueva una protección de sesenta segundos y actividad del motor; al terminar libera la protección sin inventar actividad nueva. Se conserva la política de quince minutos sin uso y el máximo de sesión de Kaggle.

El contenedor inicia con acceso temporal al directorio montado, cuyo padre en Oracle es privado (0700). Antes de actuar el modelo, se asigna el proyecto al UID del agente y GID del puente, con directorios 0770 y archivos 0660 (0770 si eran ejecutables). Al terminar se recoge la propiedad para el puente. Los datos del SDK se ubican en /tmp/jarvis-conversations dentro del contenedor y no en el proyecto exportable. El título se establece desde el objetivo antes de enviar el primer mensaje, para evitar una generación auxiliar de título.

## Evidencia inicial

En v40, aún con contexto 16384, una respuesta real duró 150,79 segundos y llegó con HTTP 200: 130 funciones correctas según verificación independiente del AST. Sin embargo, el dashboard no terminó y su módulo pasó 8/13 comprobaciones independientes. Se conservan los intentos fallidos; ese resultado no se presenta como estabilidad del agente. Las pruebas de 32K se registrarán por separado al terminar.


## Comprobaciones ejecutables del proyecto

Oracle admite un plan `JARVIS_CHECKS.json` capturado antes de actuar el agente. Ejecuta hasta cuatro comprobaciones dentro del contenedor, con tiempo y salida limitados, y protege por hash el manifiesto y los archivos de aceptación indicados. Si fallan, permite una única corrección automática con las salidas como diagnóstico; vuelve a comprobar y falla la tarea si persiste el error. Consulta [oracle/PROJECT-CHECKS.md](oracle/PROJECT-CHECKS.md). Sin manifiesto no se activan comprobaciones adicionales. No se alteran los pesos del modelo ni se promete eliminar todos sus errores.
