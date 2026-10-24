# Espacio de programación y navegador

Los botones **Planificar**, **Programar**, **Navegador** y **Dibujar** están junto al mensaje del chat.

## Programación

1. Elige y enciende el especialista Programación en Kaggle.
2. Abre Programar, escribe el objetivo y autoriza las acciones indicadas.
3. El agente usa OpenHands en un contenedor de Oracle. Consulta su resultado y el registro de eventos.
4. Selecciona Archivos y editor para leer o guardar archivos de texto de hasta 80 KB. No se permite editar mientras el agente está ejecutándose. Las rutas se limitan al proyecto, sin enlaces simbólicos.
5. Cambios muestra hasta 50 diferencias de texto contra el estado previo a la primera edición o contra la tarea de origen. No sustituye Git; las eliminaciones y binarios no aparecen en esta vista.
6. Pedir pruebas al agente prepara un objetivo; revisa y pulsa Iniciar tarea para ejecutarlo. Continuar copia los archivos a una tarea nueva y conserva la anterior.
7. Descarga el ZIP para recuperar el proyecto. No se despliega ni publica código automáticamente.

El registro muestra eventos y resultados, no una terminal de host. No se ofrece una terminal arbitraria ni vista previa de servidores web ejecutados. El editor no incluye autocompletado ni depurador. El contenedor limita el sistema de archivos visible, pero el agente puede acceder a Internet. No proporciones secretos en el objetivo.

## Navegador remoto

Chromium se ejecuta en Oracle con Browser Use. Incluye una URL pública y un objetivo concreto. Si das URLs, la sesión restringe sus dominios a los indicados. Vista del navegador muestra la última captura JPEG por paso y la URL reportada, autenticadas por el Worker. Detener agente cancela el proceso y permite revisar el resultado parcial.

No es video en directo, no permite tomar el ratón ni completar manualmente el inicio de sesión en esa sesión. Una tarea posterior abre otra sesión independiente. No comparte cookies del navegador personal. No se implementa un proxy para incrustar sitios de terceros en un iframe. El agente puede equivocarse: un resultado en estado `review` requiere comprobación. La captura aporta evidencia de la página visitada; no certifica que se completó el objetivo.

## Documentos y dibujo

PDF, DOCX y PPTX se extraen en un proceso acotado de Oracle (8 MB, hasta 100 páginas o diapositivas, 60 000 caracteres); ya no necesitan GPU para extraer texto. Los archivos no se guardan deliberadamente en disco por el extractor; el texto adjunto y el mensaje siguen el historial del chat. PowerPoint conserva textos y orden de las diapositivas; no interpreta imágenes, animaciones ni diseño. Los escaneos PDF siguen necesitando OCR no integrado.

El lienzo Dibujar permite lápiz, color, grosor, deshacer y descargar PNG. Permanece en memoria del navegador; recargar pierde el dibujo si no lo descargaste. No se envía al modelo ni constituye edición de imágenes mediante IA.

## Almacenamiento

Código, tareas, baselines y capturas se guardan en `/var/lib/jarvis` en Oracle. Conversaciones y preferencias siguen el esquema de historial local y proyectos de Cloudflare. No hay todavía un respaldo automático externo ni una política de retención configurable. Drive guarda conversaciones solo cuando lo solicitas; no se convierte en el disco del contenedor.
