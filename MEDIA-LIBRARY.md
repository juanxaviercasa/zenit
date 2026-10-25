# Biblioteca multimedia

La barra lateral abre una biblioteca de imágenes y videos generados, con búsqueda por título/modelo, filtro de tipo, filtro de copias guardadas y acceso a Drive o a la conversación local de origen. Las fichas muestran resolución, duración, audio y fecha cuando existen esos datos. No se inventan datos para resultados antiguos.

Los archivos permanecen en Google Drive; Cloudflare guarda únicamente un índice de metadatos y referencias a esos archivos. El índice permite consultar las copias desde otra sesión autenticada de JARVIS y no necesita GPU. Las conversaciones y los resultados sin copia en Drive siguen siendo locales a cada navegador. No se cambian permisos ni se crean enlaces públicos.

Al abrir la biblioteca se migra el índice de las copias de Drive que ya figuran en el historial local. Los siguientes guardados en Drive notifican a la biblioteca para sincronizar su ficha. Las operaciones se deduplican por ID del trabajo y admiten hasta 500 archivos, en lotes de hasta 50 registros. No se almacenan prompts completos, tokens, túneles, URLs arbitrarias ni archivos binarios en este índice.

`GET/POST /api/workspace/media` usa el controlador personal de espacio de trabajo, bajo la misma autenticación y validación de origen del Worker. Las escrituras se serializan para aplicar el límite del índice. La biblioteca no borra ni modifica archivos de Drive. Un archivo eliminado posteriormente en Drive puede conservar su referencia en el índice.

## Validación

- 75 pruebas Node aprobadas, incluidas nuevas pruebas de límites, registros inválidos, filtros, deduplicación, acceso autenticado y selección correcta de perfiles de video.
- Prueba real con Kaggle apagado: cinco resultados locales (tres videos respaldados en Drive y dos imágenes temporales); API persistente con tres registros de Drive.
- Búsqueda de LTX y apertura de las conversaciones Wan/LTX verificadas desde las fichas.
- Cierre del diálogo y filtros verificados en escritorio. El diseño usa cuadrícula adaptable y límites al ancho de la ventana. La emulación móvil no cambió el ancho real del navegador; la prueba en un móvil real sigue pendiente.
