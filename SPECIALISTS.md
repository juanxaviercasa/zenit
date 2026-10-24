# Especialistas y cuentas del equipo

La elección del especialista precede al arranque. `catalog.js` contiene la lista permitida de perfiles, su dataset y el motor. No se aceptan datasets ni código arbitrarios desde el cliente.

| Grupo | Perfil | Adaptador |
| --- | --- | --- |
| Conversación / copy | chat | Qwen 2.5 7B Q4; archivo GGUF 4.68 GB verificado. Nueva selección pendiente de primer arranque GPU. |
| Programación | coding | Qwen Coder GGUF + contenedor OpenHands Oracle |
| Navegador / agentes | browser | Hermes GGUF + Chromium Oracle |
| Investigación | research | Qwen 3 8B Q4; archivo GGUF 5.03 GB verificado. Experimental; no implica RAG ni buscador web. |
| Imágenes / diseño | image | FLUX Schnell |
| Video | video | Wan, experimental; prueba previa sin completar |
| Voz, clonación, música, OCR avanzado, avatar | pendiente | Hay datasets inventariados, pero faltan adaptadores y pruebas específicas. No aparecen como motores ejecutables. |

Se revisaron los metadatos de 38 datasets de la cuenta el 24 de octubre de 2026. Un tamaño informado como cero no prueba que el dataset esté vacío; hace falta revisar sus archivos. El catálogo distingue inventario de integración. Ver `dataset-inventory.json`.

## Uso de cuentas distintas

Por defecto se usa `KAGGLE_API_TOKEN` y `KAGGLE_KERNEL`. Cada perfil puede asignarse a una cuenta del equipo configurando en Cloudflare **ambas** variables:

- Secreto `KAGGLE_API_TOKEN_CODING` y variable `KAGGLE_KERNEL_CODING=usuario/notebook-privado` para programación.
- Lo mismo con sufijos `CHAT`, `BROWSER`, `RESEARCH`, `IMAGE` o `VIDEO`.

Un par incompleto impide iniciar ese grupo. El identificador del perfil, cuenta seleccionada y notebook se fijan en la sesión, y el sondeo usa esa misma asignación. Los tokens quedan en secretos del Worker y no llegan al navegador, repositorio ni notebook. Cada cuenta debe tener autorización de su titular, acceso a los datasets correspondientes y GPU habilitada.

**Todavía hay una sola sesión de inferencia activa en JARVIS.** Cambiar de grupo exige apagar la anterior y esperar; asignar tokens de varias cuentas no habilita concurrencia. Ejecutar seis especialistas simultáneos requiere controladores separados por grupo, asignación de peticiones y límites independientes. No se han configurado ni usado las otras cinco cuentas. No se agrupan cuotas ni se promete disponibilidad continua.

Para conectar el equipo conviene que cada titular guarde su token directamente como secreto en Cloudflare, sin enviarlo por captura al chat. Después se valida por cuenta un notebook privado y una tarea pequeña antes de habilitar su grupo.
