# Borradores locales

El texto del compositor se guarda después de 600 ms sin escribir, al perder el foco,
al cambiar de especialista y al ocultar o salir de la página. Cada especialista
conserva un borrador diferente. Al enviar, el borrador se actualiza con el contenido
que conserva el compositor; si la aplicación vacía el mensaje, se borra el borrador.
No hay sondeos periódicos ni llamadas de red/GPU para guardar texto.

Se recupera al entrar en ese especialista desde el mismo navegador. Caduca a los
siete días cuando se consulta. Máximo 10 000 caracteres por borrador. El estado
informa si el almacenamiento no permite guardar. Una interrupción abrupta puede
perder los últimos 600 ms; el almacenamiento del navegador no sustituye una copia
externa. Los adjuntos y los resultados multimedia no se guardan con este mecanismo.

Validación: tres pruebas de almacenamiento (perfiles, borrado, caducidad, datos
corruptos, límite y errores). Suite web: 49 pruebas. En producción se comprobó
cambiar de Imágenes a Conversación y volver, y recargar: el texto se recuperó.

La recuperación del especialista al arrancar una sesión activa sincroniza también
el borrador, el menú de espacio y los controles de dirección creativa.
