# Desktop 0.2.5 — archivos y recuperación reforzados

Las imágenes PNG, JPEG y WebP se muestran localmente, sin enviarse a la IA. «Nuevo archivo» utiliza el diálogo del sistema dentro de la carpeta del proyecto.

Borradores y última carpeta se reemplazan de forma atómica. Los guardados pendientes conservan su carpeta original al cambiar de proyecto. Un borrador antiguo dañado no impide abrir el archivo guardado y se conserva para revisión. El instalador actualiza también los accesos directos JARVIS que ya existan.

Validación de esta actualización: 26 pruebas automatizadas, incluidas interrupción simulada de reemplazo, reapertura y cambio de carpeta con escrituras pendientes. Las verificaciones nativas históricas descritas abajo corresponden a sus versiones.

# JARVIS Desktop · versión 0.2 para Kali/Linux x64

Aplicación independiente para archivos locales. Electron está fijado en
package-lock.json. El editor se distribuye con la app, sin cargar código remoto
con acceso al sistema. La ventana JARVIS web usa un perfil separado sin puente
nativo. Se conservan el aislamiento de contexto y el sandbox de Electron.

## Uso

Extrae el paquete y ejecuta `./install.sh` para añadir **JARVIS Desktop** al menú.
También puedes ejecutar `./jarvis-desktop` sin instalar. No requiere sudo.

1. Abre una carpeta; la app nunca elige una carpeta sensible por defecto.
2. Selecciona texto/código (máximo 1 MB) o crea un archivo en una carpeta existente.
3. El editor autoguarda después de 800 ms sin escribir. Ctrl+S guarda de inmediato.
4. «Recuperar versión» permite recuperar hasta 20 contenidos previos por archivo.
5. «Consola» ejecuta listas de argumentos con confirmación nativa, límite de 30 s
   y salida acotada. No es una terminal PTY interactiva ni concede root.
6. «Vista previa» sirve HTML estático y recursos relativos del proyecto en un
   puerto aleatorio de 127.0.0.1 con URL aleatoria. Cerrar la vista detiene el
   servidor. Además de HTML estático, «Iniciar aplicación» ejecuta Vite instalado en el proyecto, con autorización nativa, en 127.0.0.1. Compatible con React/Vite; no ejecuta todavía otros servidores dinámicos.
7. «Conversación · JARVIS web» abre tu servicio existente: inicia sesión allí con
   tu clave habitual. La sesión queda en el perfil de la app, no se copia desde
   tu navegador. Los archivos locales no se envían automáticamente al modelo.

Los archivos permanecen en la carpeta elegida. Borradores e historial quedan en
el directorio userData/recovery de Electron, normalmente bajo ~/.config/JARVIS
Desktop/ (se puede consultar según la plataforma). No sustituye una copia externa
ni protege frente a la pérdida del disco. Los cambios de los últimos 800 ms antes
de un cierre abrupto pueden no haberse guardado. La app espera el guardado al
cerrarse normalmente y conserva borradores cuando falla una escritura.

Los archivos ocultos, claves por extensión y enlaces simbólicos no se exponen
en este primer editor. La carpeta elegida no es un sandbox para comandos:
un programa aprobado tiene los permisos de tu usuario. El panel web y el editor
local comparten identidad de servicio al iniciar sesión, pero no sincronizan
automáticamente sus archivos ni el historial guardado solo en otro navegador.

## Desarrollo y comprobación

Node >=22.12: `npm ci`, `npx install-electron`, `npm test`, `npm start`.
`JARVIS_SMOKE=1 xvfb-run -a node_modules/electron/dist/electron .` comprueba la
ventana, el preload y un servidor de vista previa real sin tocar proyectos.
No usar --no-sandbox ni ejecutar como root.

## Asistente y habilidades

El asistente es la vista inicial. Escribe una instrucción o pulsa Dictar. El
dictado solicita permiso nativo y, al terminar, envía el audio a JARVIS/Kaggle.
Debe haber sesión iniciada en la ventana JARVIS web y un motor de texto activo.
La inferencia real de 0.2.3 fue validada con la sesión de Electron y un proyecto de prueba; véase la sección final. El micrófono físico sigue pendiente de comprobación del usuario. Las pruebas automatizadas de interfaz utilizan además respuestas simuladas.

Las habilidades se seleccionan automáticamente o por elección: landing page,
diseño web, React y depuración; se añade verificación. Hay adaptaciones breves
para el contexto de 4096 tokens del motor actual. Las fuentes originales, sus
licencias y revisiones fijas están en skills-bundle.json. Al arrancar se exporta
la biblioteca estándar SKILL.md bajo userData/skills. No se ejecutan scripts de
repositorios externos. Ver SKILLS-RESEARCH.md para procedencia y selección.

Las propuestas no modifican archivos hasta pulsar Aplicar. Puedes habilitar por
una hora el guardado automático de propuestas para la carpeta abierta, mediante
confirmación nativa. Esto no autoriza comandos, borrados ni publicaciones. Al
cambiar de carpeta se revoca. Los archivos existentes conservan versiones previas.
Una propuesta de varios archivos no es una transacción atómica: si falla a mitad,
se informa cuáles quedaron guardados; pueden recuperarse versiones anteriores.

El contenido del archivo abierto solo se envía si marcas la casilla de contexto.
No se envía el proyecto completo. Se limita el contexto para no saturar el motor;
se rechazan solicitudes demasiado grandes y archivos con patrones de credenciales.

El servidor Vite tiene límite de una hora y se detiene tras 15 minutos sin señales
de uso desde la vista previa. Cerrar la vista previa, cambiar de proyecto o salir
de la app detiene el servidor. Requiere dependencias instaladas previamente.
Para crear el ejemplo React reproducible: node create-example.cjs <carpeta-nueva>. Sus archivos y dependencias fijas están en react-example.json. Abre la carpeta en JARVIS y usa Consola → Preparar dependencias.


## Actualización 0.2

La vista inicial prioriza instrucciones. El editor se muestra al abrir un archivo.
El modo de archivos automáticos necesita una confirmación nativa por sesión y
solo se aplica si la casilla sigue marcada en la solicitud. Las ejecuciones en
consola mantienen su propia autorización; no hay un bucle autónomo ilimitado.
Preparar dependencias es una acción explícita con límite de cinco minutos y
scripts npm desactivados. Las demás órdenes manuales mantienen el límite de 30 s.

Validado: 16 pruebas de núcleo; propuesta y aplicación automática en interfaz con
modelo simulado; React/Vite real, interacción y actualización de CSS mediante HMR;
autoguardado, vista previa y cierre. Falta validación de inferencia real de Kaggle,
sesión del usuario en la app y dictado con micrófono físico.

## Actualización 0.2.2

Desktop comprueba su sesión al abrir y al recuperar el foco (como máximo una vez
cada 30 segundos, sin sondeo periódico). Si falta el acceso, muestra un botón
Iniciar sesión en Desktop. Distingue una sesión iniciada de un motor apagado o
multimedia, para no confundir autenticación con disponibilidad de código.
Abrir el lanzador otra vez enfoca la instancia existente en lugar de iniciar una
segunda copia. El empaquetador toma la versión de package.json.

Validación 0.2.2: 19 pruebas de núcleo/estado de conexión y prueba de interfaz con
propuestas simuladas. La inferencia real y el micrófono físico siguen requiriendo
su comprobación con una sesión iniciada y el especialista de texto encendido.
La vista previa HTML también se actualiza al aplicar propuestas automáticamente;
la prueba de interfaz verifica el contenido del iframe tras guardar la propuesta.

## Validación real 0.2.3

El 24 de octubre de 2026 se verificó la sesión autenticada de Electron y una
inferencia real con los módulos instalados de Desktop, sin simular respuestas.
La propuesta modificó únicamente un HTML de prueba; se comprobó que nada cambiaba
antes de aplicar, que se guardaba la versión anterior, que la vista previa local
respondía HTTP 200 con el contenido exacto y que el archivo persistía al reabrir
el proyecto. La GPU se apagó después y Kaggle confirmó COMPLETE.
Esta integración no sustituye una prueba física del micrófono ni verifica cada
modelo disponible. Las 19 pruebas y la prueba empaquetada de interfaz también pasan.
