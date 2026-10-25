# Evaluación de Open-Higgsfield-AI · 24 de octubre de 2026

Repositorio: https://github.com/Autom8AI/Open-Higgsfield-AI
Consulta API oficial: 1365 estrellas. Fork de Anil-matcha/Open-Generative-AI.
No se instaló ni ejecutó software de este repositorio ni se copiaron componentes.

## Hallazgos verificados

- CinemaStudio.jsx transforma cámara, lente, distancia focal y apertura en texto
  para el prompt. Ese componente importa generateImage de ../kie.js.
- El cliente packages/studio/src/kie.js dirige generación y cargas a api.kie.ai,
  usa una clave API y consulta trabajos asíncronos. No ejecuta modelos en Kaggle.
- El README describe Muapi y muapi.js, pero muapi.js devolvió 404 en la revisión.
  El proveedor real del código consultado es KIE. Debe revisarse el comportamiento
  del código concreto, sin asumir que la lista comercial representa capacidades
  ejecutables por nuestro backend.
- Hay flujos de imagen, video, imagen a video y sincronización labial declarados
  en el README. La revisión de CinemaStudio verificó dirección de prompts para
  imágenes, no una habilidad autónoma de guion o storyboard.
- El README declara MIT y packages/studio/package.json indica MIT. La raíz de la
  revisión no mostró archivo LICENSE y la API de GitHub devolvió license=null.
  Antes de redistribuir componentes, verificar los términos concretos del fork
  y de su upstream; por ahora se propone una implementación propia de los patrones.

## Adaptación recomendada a JARVIS

1. Dirección creativa: sujeto, escenario, encuadre, luz, lente, estilo y acción.
2. Convertirlo en un prompt editable, con controles avanzados plegados.
3. Enlazar con FLUX para imagen y el adaptador Wan para video, mostrando solo los
   parámetros que cada motor realmente soporte. Video sigue pendiente de prueba
   completa con nuestros recursos.
4. Usar la cola y autenticación existentes de JARVIS; no adoptar almacenamiento
   de claves en localStorage ni habilitar llamadas a servicios externos por defecto.
5. Separar instrucciones creativas de la ejecución: una guía no añade modelos ni
   capacidades como image-to-image o lip sync sin sus correspondientes adaptadores.

Fuentes:
https://github.com/Autom8AI/Open-Higgsfield-AI/blob/main/README.md
https://github.com/Autom8AI/Open-Higgsfield-AI/blob/main/packages/studio/src/components/CinemaStudio.jsx
https://github.com/Autom8AI/Open-Higgsfield-AI/blob/main/packages/studio/src/kie.js
