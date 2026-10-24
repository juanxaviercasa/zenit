# Funciones de OpenJarvis adaptadas a JARVIS

Referencia revisada: https://github.com/open-jarvis/OpenJarvis
Commit: `0ec344454de38525f3cfc52a8e06012e18871a7b` (24 octubre 2026).
Licencia del proyecto de referencia: Apache-2.0. Esta entrega implementa las ideas con código propio; no incorpora ni instala su framework ni copia sus módulos.

## Incorporado en esta entrega

- **Recetas editables** en los botones Planificar, Programar y Navegador: plan de proyecto, investigar una página, crear y probar código, revisar código. Son instrucciones iniciales; no ejecutan nada hasta que el usuario inicia la tarea. Los marcadores entre corchetes se deben completar.
- **Enrutamiento por tarea**: Hermes para planificación y navegador; Qwen Coder para programación. El usuario puede elegir uno de los dos. Oracle valida una lista cerrada y registra modelo y motivo. El motor Kaggle mantiene la comprobación de disponibilidad y no sustituye silenciosamente un modelo explícito.
- **Registro exportable**: modelo elegido, eventos reportados, resultado, espera en cola y duración de ejecución. Se puede descargar JSON por tarea. Las métricas se guardan en SQLite en Oracle junto a la tarea; no se envían a un servicio analítico. El registro exportado contiene el objetivo y resultado: compártelo solo si lo deseas. No recoge contraseñas, tokens, audio ni razonamiento interno deliberadamente.

Se inspiran en `recipes/data`, `learning/routing` y `traces` del proyecto de referencia. Son adaptaciones acotadas: los pasos reportados no equivalen a todas las herramientas invocadas y el modelo registrado es el solicitado. No medimos energía, FLOPs ni consumo monetario y no simulamos esos valores.

## Funciones que conviene añadir después

| Función de referencia | Situación y trabajo necesario |
| --- | --- |
| Investigación con documentos y citas | Ya extraemos PDF/Word como texto, pero falta un índice por documento con fragmentos y referencias verificables. No anunciar aún RAG con citas. |
| Programador de tareas / resúmenes diarios | Necesita horarios, estado persistente, límites, política de arranque de Kaggle y controles para evitar ejecuciones repetidas. No se ha creado ninguna tarea recurrente. |
| Catálogo de skills | Las recetas locales son un primer paso. Importar instrucciones de terceros requiere revisar procedencia, permisos y compatibilidad; no instalar automáticamente catálogos completos. |
| MCP | Los conectores GitHub/Drive existentes no son un cliente MCP. Falta catálogo de herramientas, autenticación por servidor y autorización de acciones. |
| Evaluaciones y aprendizaje de rutas | Medimos duración y registramos resultado; falta batería de objetivos con resultados comprobados. No entrenar con conversaciones privadas automáticamente. |
| Memoria y voz | Ya hay Mem0 y Pipecat; mantener estos adaptadores evita duplicar motores pesados en Oracle. La conversación completa por voz sigue necesitando una prueba real del usuario. |
| Canales de mensajería y agentes continuos | No configurados. Requieren accesos adicionales y límites de ejecución. |

## Límites actuales

Las tareas de navegador y programación siguen terminando en estado `review`: el usuario debe comprobar el resultado. Una receta no garantiza que el modelo siga todas las instrucciones ni que la tarea se resuelva. La prueba anterior de navegador produjo un resultado ajeno al objetivo y no se considera validación de fiabilidad. Wan continúa experimental; esta entrega no modifica generación de video.

No se instala OpenJarvis completo: está orientado a dispositivos personales y trae motores, servicios y dependencias que duplicarían nuestra arquitectura Cloudflare/Oracle/Kaggle. Ninguna función nueva requiere una API de pago ni activa facturación, aunque sigue usando las cuotas de los servicios existentes.
