# Conector local de Kali para JARVIS

Agente Python 3.11+ de biblioteca estándar. No abre un servidor, puerto ni túnel
en tu equipo. Consulta hacia fuera al Worker HTTPS de JARVIS. No requiere paquetes
de Python, Docker, `sudo`, claves SSH ni acceso al navegador personal.

## Inicio manual

1. En JARVIS, empareja este equipo y copia su token de dispositivo. Es distinto
   del token de Kaggle y de las claves SSH. El panel permite revocarlo.
2. Elige una carpeta de trabajo existente, por ejemplo una carpeta de tu
   laboratorio. Esta será la raíz permitida para el directorio de ejecución.
3. Abre una terminal en Kali e inicia, como usuario normal:

   ```sh
   python3 /ruta/al/repositorio/local-kali/agent.py \
     --server https://jarvis.forjavia.site \
     --root /ruta/a/tu/laboratorio
   ```

4. Pega el token en la petición oculta de la terminal. No lo pongas como argumento
   de un comando, en GitHub ni en una captura. Opcionalmente `--token-file` acepta
   un archivo propio con permisos 0600. El token permanece en memoria durante la
   sesión; el agente no lo guarda por su cuenta.
5. Cada trabajo muestra el programa, argumentos, carpeta y tiempo límite. Solo
   escribir exactamente **EJECUTAR** en esa terminal lo aprueba. Enter lo rechaza.
   Mantén la terminal visible. Ctrl+C desconecta y detiene el proceso en curso.

El agente no se instala como servicio ni se inicia automáticamente. Se ha emparejado este equipo y comprobado su comunicación HTTPS, pero no se ha
ejecutado una evaluación de seguridad con esta entrega.
Las pruebas incluidas usan procesos Python inocuos en directorios temporales.

## Qué permite y qué no garantiza

- Los trabajos son listas `argv`; nunca se concatenan ni pasan a `shell=True`.
  Se bloquean shells, elevadores de permisos y envoltorios habituales de shell.
- El directorio de trabajo debe resolver dentro de `--root`, incluso frente a
  enlaces simbólicos. **Esto no es un sandbox de archivos o red**: un programa
  aprobado puede leer o escribir fuera de esa carpeta o contactar destinos que
  tenga en sus argumentos. Revisa el comando y sus objetivos antes de aprobarlo.
- No se ejecuta como root. El entorno del hijo se reduce a PATH, idioma, TERM y
  HOME dentro del directorio de trabajo; no hereda el token de emparejamiento.
- Cada comando dura como máximo 300 segundos. Salida y error se limitan a
  6 000 bytes por canal; excederlos detiene el grupo de procesos. No hay stdin
  interactivo para el comando ni una terminal remota general.
- El límite de 6 000 bytes por canal mantiene el JSON de entrega por debajo de
  100 KB incluso con escapes de caracteres de control.
- La salida se envía al **Worker JARVIS configurado** después de ejecutar. No se
  manda al modelo automáticamente desde este agente. Algunas claves reconocidas
  y el token de dispositivo se redactan, pero no es una detección universal de
  secretos: no apruebes comandos que vuelquen contraseñas, claves o archivos
  confidenciales. El backend determina dónde conserva el resultado.
- El registro local en `~/.local/state/jarvis-kali/audit.jsonl` usa permisos 0600 y
  guarda solo ID, hora, estado, código de salida y duración; no argumentos ni
  salida. Los IDs ya ejecutados no se repiten durante la sesión del agente.
  El backend también debe entregar cada trabajo una sola vez.
- No admite redirecciones HTTP, proxies heredados ni desactivar TLS. Revocar el
  token detiene futuras consultas. Si hay un error al entregar un resultado, no
  vuelve a ejecutar el comando; hay que revisar la tarea en el panel.

## Protocolo para el Worker

Todas las peticiones llevan `Authorization: Bearer <token>`,
`Origin: https://jarvis.forjavia.site` y `X-Jarvis-Agent: local-kali/1`.

- `GET /api/local/agent/poll` devuelve 204, `{ "job": null }`, o
  `{ "job": { "id": "...", "argv": ["programa", "arg"],
  "cwd": "/ruta/autorizada", "timeout": 60 } }`.
- `POST /api/local/agent/result` recibe `id`, `status`
  (`completed`, `error`, `denied`, `timeout`), `exitCode`, `stdout`, `stderr`,
  `durationMs` y opcionalmente `outputLimited`.
- 401/403 detiene el agente. Otros errores reintentan la comunicación tras el
  intervalo, sin repetir trabajos entregados. El intervalo por defecto es 10 s;
  `--poll-seconds` permite 5 a 60 s.

## Pruebas

```sh
python3 -m unittest discover -s local-kali -p 'test_*.py'
```

## Emparejamiento verificado en este equipo

El panel creó el dispositivo «Mi Kali» y se comprobó una consulta HTTPS autenticada
sin ejecutar comandos. El token está en `~/.config/jarvis/local-agent-token`, con
permisos 0600; no está en el repositorio. Para abrir la sesión interactiva:

```sh
./local-kali/start.sh
```

El lanzador usa `~/Documentos/proyectos-ai/laboratorio-jarvis` como carpeta de trabajo
por defecto y la crea si no existe. Puedes pasar otra carpeta como primer argumento.
No cambia la política de aprobación. El registro local y la cola del Worker guardan
los estados; los resultados del comando se conservan en el Worker (hasta 50 trabajos).
No se ha ejecutado una auditoría ni comandos contra redes o sistemas de terceros.

## Acceso con un clic en este equipo

Se instaló **Conectar JARVIS** en el menú de aplicaciones y en el escritorio.
Abre una terminal visible, reutiliza el token local y evita abrir dos conectores
a la vez. Cierra con Ctrl+C. Si el escritorio pide confiar en el lanzador,
selecciona «Permitir lanzar». No se inicia al arrancar Kali.

Los archivos instalados están en `~/.local/share/jarvis-kali/`. El lanzador
`.desktop` de esta instalación utiliza rutas de `/home/xavi`; adáptalas para
otro usuario. La conexión no convierte el navegador en una terminal interactiva:
cada trabajo sigue sujeto a la aprobación local del agente.

## Política de aprobación (actualización)

El botón «Aprobación · Kali» configura una autorización de una hora en el
servidor. «Solicitar aprobación» mantiene la confirmación en terminal.
«Aprobar por mí» omite la confirmación solo para `pwd`, `whoami`, `uname -s`,
`uname -a` y `git status --short`, con esos argumentos exactos. Otros comandos
requieren confirmación. «Acceso completo» omite la confirmación para comandos
que pasen la validación del conector, sin conceder root ni permitir shells.
El vencimiento vuelve al modo de confirmación; el modo se comprueba al entregar
cada comando. Cambiarlo no cancela una orden ya entregada: usa Ctrl+C.

El panel permite escribir instrucciones al modelo de texto activo de Kaggle.
Genera un comando por petición; no implementa un bucle autónomo de herramientas.
Estos modos se aplican a Kali; los agentes Oracle siguen autorizándose por
objetivo y no ofrecen todavía aprobación por acción. Reinicia el conector
tras actualizar el archivo `agent.py`.
