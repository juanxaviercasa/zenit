# Instalar Zenit

## Descargas

Descarga los instaladores desde [Releases](https://github.com/juanxaviercasa/zenit/releases). Si aún se están compilando, consulta [Actions](https://github.com/juanxaviercasa/zenit/actions/workflows/desktop-release.yml). Los dos sistemas se compilan por separado. Para verificar las descargas usa `SHA256SUMS.txt`, la lista consolidada de la publicación.

- **Windows 10/11 x64:** ejecuta `Zenit-…-windows-x64-setup.exe`. Instalación por usuario, sin administrador, con accesos directos. Esta distribución aún no tiene firma de editor. La compilación no sustituye la prueba manual de micrófono y proyectos en Windows.
- **Linux x64 Debian/Ubuntu/Kali:** instala el `.deb` con `sudo apt install ./Zenit-…-linux-amd64.deb` (usa el nombre exacto descargado).
- **Otras distribuciones Linux x64:** permite ejecutar el `.AppImage` y ábrelo. Puede necesitar FUSE. No ejecutes Zenit como root.

La web de tu instalación sigue disponible en https://jarvis.forjavia.site/. Desktop utiliza su propia sesión; entra con tu clave. Los archivos del proyecto permanecen en la computadora donde se crearon. Un equipo nuevo no recibe automáticamente tus archivos locales.

## IA local opcional

Instala [Ollama](https://ollama.com/download) para tu sistema y ejecuta:

```text
ollama pull qwen3:4b-instruct
```

En Zenit elige `Local · voz y texto` y selecciona Qwen3 4B. El servicio Ollama debe estar activo. Para código, opcionalmente `ollama pull qwen2.5-coder:14b`; requiere bastante más RAM y puede ser lento sin GPU. Los modelos no van dentro del instalador.

## Micrófono y voces locales opcionales

Instala Python 3.11 de python.org (Linux: python3 y python3-venv). Descarga `Zenit-local-setup.zip` de Releases y extrae su contenido en una carpeta:

- Windows: doble clic en `Instalar-voz-Windows.cmd`, o `py -3 setup-local.py --voice mexico`.
- Linux: `python3 setup-local.py --voice argentina`.
- España: `python3 setup-local.py --voice espana`.

Se descargan Whisper small y una voz Piper oficial. Necesitas internet y espacio en disco durante esta preparación. Luego la inferencia local puede funcionar sin internet. Entra en `Personalidad y voz` para probar y guardar la voz. Autoriza el micrófono al solicitarlo Zenit.

## Desarrollo y compilación

```text
npm ci
npm test
npm run build
cd desktop
npm ci
npm run prepare:tooling
npm run dist
```

Compila Windows desde Windows y Linux desde Linux; el workflow hace ambas cosas. Los instaladores se publican con etiqueta `desktop-v<VERSION>`. No sobrescribas una versión publicada: aumenta la versión antes de otra publicación.

Los conectores de Kali y herramientas móviles dependen del sistema: Kali requiere Linux. Expo Go funciona con teléfono y red local; compilaciones nativas iOS requieren el entorno de Apple o un servicio compatible. No todas las herramientas del conector Linux se trasladan a Windows.

## Configuración del servidor

El repositorio no contiene claves de Kaggle, contraseñas, cookies ni perfiles personales. El Worker requiere sus propios secretos y recursos de Cloudflare. Copia `wrangler.example.jsonc`, configura dominio, notebooks y cuentas autorizadas y registra secretos con Wrangler; no los añadas al repositorio. Instalar Desktop no crea un servidor ni concede acceso a cuentas de terceros.
