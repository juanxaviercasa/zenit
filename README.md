# JARVIS · Tu espacio de trabajo

Aplicación personal en https://jarvis.forjavia.site con espacios separados de conversación, programación y creación multimedia. Cloudflare sirve la web y controla las sesiones; Kaggle ejecuta los modelos bajo demanda; Oracle ejecuta tareas de código y navegador; Desktop permite trabajar con archivos locales.

**Estado vigente, pruebas y pendientes:** [DELIVERY-STATUS.md](DELIVERY-STATUS.md). Los documentos de evaluación conservan ejecuciones históricas, incluidas las que fallaron.

## Desktop Linux x64

[Descargar JARVIS Desktop 0.2.5 y SHA256SUMS](https://github.com/juanxaviercasa/jarvis/releases/tag/v0.2.5). Comprueba el hash, extrae el paquete y ejecuta `install.sh` sin sudo. La sesión es independiente de la del navegador. Incluye carpeta local, autoguardado, versiones recuperables, propuestas de IA, habilidades, consola y vista previa HTTP. Consulta [desktop/README.md](desktop/README.md).

## Desarrollo y despliegue

Requiere Node 22. En Cloudflare importa este repositorio como Worker con instalación `npm ci`, build `npm run build` y deploy `npx wrangler deploy`.

```
npm ci
npm test
npm run build
npm run dev
```

Configura como secretos `ADMIN_PASSWORD` (al menos 16 caracteres), `SESSION_SECRET` (al menos 32) y `KAGGLE_API_TOKEN`. Los perfiles del equipo usan secretos de token separados y notebooks explícitos; las variables no secretas están en `wrangler.jsonc`. Nunca subas credenciales ni scripts privados generados con claves temporales.

El dominio personalizado y los conectores se configuran una vez. Para desarrollo local usa `.dev.vars`, ignorado por Git. El arranque remoto de Kaggle requiere un callback HTTPS público. Los cambios publicados en main pueden desplegarse mediante Workers Builds.

## Documentación

- [Motores, progreso y apagado](ENGINE-MONITOR.md)
- [Programación y modelos](CODING-MODEL-INTEGRATION.md)
- [Oracle, voz y conectores](INTEGRATIONS.md)
- [Consola Kali y permisos](KALI-CONSOLE.md)
- [Biblioteca y persistencia multimedia](MEDIA-LIBRARY.md)
- [Video Wan](VIDEO-VALIDATION.md) y [LTX con audio](LTX25-INTEGRATION.md)
- [Dirección creativa](CREATIVE-DIRECTION.md)

Los modelos y servicios están sujetos a memoria, cuota y disponibilidad. La web sigue accesible con la GPU apagada. La lectura de un dataset o un arranque correcto no prueba por sí solo que una inferencia cumpla el objetivo.
