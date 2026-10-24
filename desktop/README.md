# JARVIS Desktop · primera versión para Kali/Linux x64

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
   servidor. No ejecuta todavía Vite, React, Python ni otros servidores dinámicos.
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
