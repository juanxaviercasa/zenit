# Consola local de JARVIS

La consola web puede situarse a la derecha, debajo o en vista amplia. El control
de tamaño conserva la posición y tamaño en este navegador. La vista es un panel
sin modal: el chat permanece accesible en las posiciones acopladas. En pantallas
pequeñas, la vista lateral ocupa el ancho disponible.

Los resultados se consultan cada 15 segundos mientras el panel está visible;
con la pestaña oculta, la consulta se pospone a 60 segundos. La consulta no usa
inferencia ni GPU y no borra el borrador de instrucciones. Los resultados de cada
comando aparecen al terminar: no es un flujo continuo de stdout ni una sesión
PTY remota. Se pueden descargar individualmente como texto JSON.

«Conexión y permisos» contiene el emparejamiento, la política de autorización y
el editor manual avanzado. El distintivo superior muestra el modo activo. Cerrar
el panel no detiene el conector ni un proceso que ya está en ejecución. Ctrl+C
en la terminal del conector lo desconecta y detiene su proceso en curso.

## Verificación real · 24 de octubre de 2026

- `pwd`: código 0, raíz del laboratorio local; salida visible en la web.
- Python: creación, escritura y lectura de un archivo temporal dentro del
  laboratorio; salida `JARVIS_OK` y `TEMP_CLEANED`, código 0. Sin archivos de
  prueba remanentes.
- Python: espera de 5 segundos con límite de 1 segundo; estado `timeout`,
  código -15, duración registrada 1003 ms.
- Exportación: descarga válida y comprobación del contenido de la segunda prueba.
- Interfaz: lateral, inferior y amplia; tamaño al 45 %, reapertura conservada;
  borrador conservado durante una actualización automática.

Las pruebas se autorizaron con el modo de confirmación. No se activó acceso
completo ni se ejecutó ningún escaneo o evaluación de seguridad. Kaggle estaba
apagado: queda pendiente la prueba integrada de generación de comandos por IA.
La consola de Codex es independiente del panel web implementado aquí.

## Refinamiento de interfaz

- El botón «Permisos de Kali» abre un cuadro pequeño de aprobación, sin abrir la
  consola. La consola se abre por separado desde su icono lateral.
- Cabecera y cierre visibles fuera de la zona desplazable. Escape funciona
  también si el foco está en el chat. Cerrar libera el espacio reservado y
  devuelve el foco al acceso de consola.
- «Actividad reciente» y cada resultado se abren bajo demanda. Las actualizaciones
  no reconstruyen resultados idénticos ni cierran resultados abiertos.
- Estado del motor plegado por defecto; se usa una preferencia nueva para no
  heredar la apertura automática del diseño anterior.
- Verificado en escritorio y viewport móvil de 390 × 844: permisos, cierre,
  Escape y recuperación del chat. Se restauró el tamaño original del navegador.
