# Video y conservación de resultados

Wan sigue experimental: no hay un clip generado y validado con el adaptador actual.
Se añadió un preset `draft` limitado a 320×192, 9 cuadros y 8 pasos, y se mantiene
`standard` a 640×384, 17 cuadros y 20 pasos. El servidor ignora tamaños arbitrarios;
solo acepta estos nombres de preset. Las pruebas rápidas verifican el recorrido,
no equivalen a una evaluación de calidad del modelo.

La sesión anterior de juxacasa/jarvis-video-engine seguía RUNNING sin heartbeat
cuando se solicitó su apagado. No se lanzó una segunda sesión. El nuevo preset
requiere un arranque con la plantilla actual después del cierre confirmado.

El botón Guardar en Drive sube el PNG o MP4 ya recuperado en el navegador a la
cuenta conectada mediante drive.file. No cambia sus permisos ni lo hace público.
Solo acepta hasta 20 MB, comprueba firma de archivo, limita lectura y espera,
no guarda bytes en el Durable Object y no devuelve el token OAuth. Se conserva
un identificador del archivo en el historial local para evitar repetir el clic.
El botón es manual; no se promete guardado automático. La subida real a Drive
sigue pendiente de prueba. Si Drive falla, descarga antes de apagar Kaggle.

Verificación: 61 pruebas Node y 3 Python multimedia pasan con servicios simulados.
No sustituyen reproducción y descarga de un clip real ni subida real a Drive.
