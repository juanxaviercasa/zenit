# Especialistas y cuentas del equipo

La elección del especialista precede al arranque. `catalog.js` limita los perfiles, datasets y adaptadores que pueden iniciarse. No se aceptan datasets ni código arbitrarios desde el cliente. Los demás modelos aparecen como inventario, no como motores listos.

| Grupo | Perfil | Motor y cuenta |
| --- | --- | --- |
| Conversación / copy | chat | Qwen 2.5 7B Q4, juanxaviercasa. Archivo GGUF 4.68 GB verificado; primer arranque de esta selección pendiente. |
| Programación | coding | Qwen Coder, juanxaviercasa, con OpenHands en Oracle. La tarea completa falló por el túnel; no se considera validada. |
| Navegador / agentes | browser | Hermes, juanxaviercasa, con Chromium en Oracle. Capturas remotas verificadas; fiabilidad del agente pendiente. |
| Investigación | research | Qwen 3 8B Q4, juanxaviercasa. Archivo GGUF 5.03 GB verificado; experimental. No incluye aún RAG ni buscador con citas. |
| Imágenes / diseño | image | FLUX Schnell, juxacasa/jarvis-image-engine. GPU, arranque y generación real de 512×512 verificados en esta cuenta; descarga PNG y recuperación tras recargar comprobadas. |
| Video | video | Wan, juxacasa/jarvis-video-engine. Notebook privado preparado en CPU. Generación experimental; prueba anterior en cuenta principal sin completar. |
| Voz / clonación / música / OCR avanzado / avatares | pendiente | Datasets inventariados; faltan adaptadores y pruebas antes de habilitarlos como motores. |

## Cuentas verificadas

Se respetan los roles de `/home/xavi/Documentos/proyectos-ai/Kaggle/accounts.json`.

- juanxaviercasa: base, conversación, código y agentes; GPU usada en pruebas anteriores.
- juxacasa: multimedia; imágenes y video asignados a notebooks privados. Arranque GPU y generación FLUX comprobados el 24 de octubre de 2026.
- zenitmath: edición fotográfica, credencial validada; adaptador pendiente.
- xaviercabello: reserva auxiliar, credencial validada.
- jhonhair: traducción, subtítulos y voz, credencial validada; adaptadores pendientes.
- nubepymes: reserva empresarial; la captura no permitió autenticar. No se configuró su token.

Las cinco credenciales verificadas están en secretos de Cloudflare `KAGGLE_TEAM_1_API_TOKEN` a `KAGGLE_TEAM_5_API_TOKEN`. No se guardan en código, navegador, notebook ni repositorio. La pestaña Cuentas Kaggle muestra la verificación de configuración. Estado del motor permite consultar manualmente la cuota reportada por Kaggle, con caché de 60 segundos.

El inventario local indicaba 21 datasets en cuenta 1 y 11 en cuenta 2. La consulta autenticada actual devolvió 38 datasets propios de cuenta 1 y cero de las otras cuentas verificadas. Tener cero propios no impide enlazar datasets públicos de otra cuenta sin copiarlos. Los datos originales no se modificaron.

## Visibilidad y montaje

FLUX figuraba como Private tanto en la API (`isPrivate: true`) como en la interfaz. Se publicó con autorización expresa del titular, y después juxacasa pudo listar sus cuatro archivos. No se cambió la visibilidad de otros datasets. No se interpreta un tamaño cero en los metadatos como ausencia de archivos.

Preparar un notebook o leer los archivos no valida disponibilidad de GPU ni generación. Cada cuenta requiere acceso a los datasets y GPU habilitada. Las pruebas de preparación en juxacasa se realizaron con GPU desactivada y sin cargar pesos en memoria.

## Asignación en Cloudflare

Por defecto se usan `KAGGLE_API_TOKEN` y `KAGGLE_KERNEL`. Cada perfil puede usar otra cuenta mediante ambos campos:

- Secreto `KAGGLE_API_TOKEN_CODING` y variable `KAGGLE_KERNEL_CODING=usuario/notebook-privado`.
- Sufijos admitidos: `CHAT`, `CODING`, `BROWSER`, `RESEARCH`, `IMAGE`, `VIDEO`.

Un par incompleto impide arrancar. La asignación queda fijada en la sesión y el sondeo utiliza ese mismo notebook. Solo existen sobrescrituras para IMAGE y VIDEO, asignadas a juxacasa.

**Todavía hay una sola sesión de inferencia activa en JARVIS.** Cambiar de especialista exige apagar la anterior y esperar. Asignar varias cuentas no habilita seis ejecuciones simultáneas. La concurrencia requiere controladores por grupo, asignación de peticiones y límites independientes; no se agrupan cuotas ni se promete disponibilidad continua.
