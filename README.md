# JARVIS — Cloudflare + Kaggle bajo demanda

Aplicación personal en **jarvis.forjavia.site**. La interfaz permanece disponible
en Cloudflare Workers; el botón **Encender IA** solicita una sesión privada de
GPU en Kaggle. Cuando el notebook ha registrado los modelos y su API es
alcanzable, avisa al Worker y el chat se habilita sin copiar URLs.

```text
Navegador → Cloudflare Worker → controlador Durable Object → API Kaggle
                     ↓                         ↑
             chat y selector       registro automático del túnel
                     ↓                         ↑
             proxy autenticado → Cloudflare Tunnel → Ollama en Kaggle
```

## JARVIS Desktop para Linux x64

[Descargar versión de prueba 0.2.2](https://github.com/juanxaviercasa/jarvis/releases/tag/v0.2.2). Incluye instalador y SHA256SUMS.txt. También se encuentra desde Ayuda → Descargar JARVIS Desktop en la web.

Trabaja con una carpeta local, autoguardado, versiones anteriores, propuestas de IA con habilidades y vista previa HTML/Vite. La sesión de Desktop es independiente de la del navegador. El código y las ejecuciones mantienen sus autorizaciones específicas. Se verificaron 19 pruebas, el paquete instalado, instancia única y propuestas simuladas con actualización de vista previa. Desktop 0.2.3 también superó una prueba real con su sesión Electron: propuesta del modelo de Kaggle, revisión previa, guardado local, recuperación de la versión anterior, vista previa HTTP y persistencia al reabrir. El micrófono físico sigue pendiente de validación.

## Desplegar desde este repositorio

1. En Cloudflare, **Workers & Pages → Create → Import a repository** y elige
   `juanxaviercasa/jarvis`. Usa **Workers**, no un proyecto Pages estático.
2. Configura Node.js 22 (variable de compilación `NODE_VERSION=22` si hace falta).
   Instalación: `npm ci`. Build: `npm run build`. Deploy: `npx wrangler deploy`.
   El directorio raíz es `/`. Si la interfaz de Cloudflare pide solo build y
   deploy, deja que instale las dependencias automáticamente.
3. Wrangler crea el Durable Object `ENGINE` mediante la migración `v1`.
4. En **Settings → Variables and Secrets**, agrega como secretos:

   | Secreto | Contenido |
   |---|---|
   | `KAGGLE_API_TOKEN` | Token válido de tu cuenta Kaggle |
   | `ADMIN_PASSWORD` | Clave personal de JARVIS, mínimo 16 caracteres |
   | `SESSION_SECRET` | Valor aleatorio largo, mínimo 32 caracteres |

5. En **Settings → Domains & Routes**, añade el dominio personalizado
   `jarvis.forjavia.site`. Comprueba si ya tiene un registro antes de reemplazarlo.
6. Confirma las variables no secretas en `wrangler.jsonc`:
   `APP_ORIGIN=https://jarvis.forjavia.site`,
   `KAGGLE_KERNEL=juanxaviercasa/jarvis-cloudflare-engine` y
   `SESSION_TIMEOUT_SECONDS=3600` (una hora por sesión de forma predeterminada).
7. Abre el dominio e inicia sesión con `ADMIN_PASSWORD`. Pulsa **Encender IA**.
   El primer arranque puede tardar varios minutos. La cuenta Kaggle debe tener
   GPU habilitada, cuota disponible y acceso a los datasets vinculados.

La configuración de secretos y dominio es necesaria una sola vez. Los siguientes
cambios en GitHub pueden desplegarse automáticamente con Workers Builds.
No habilites despliegues con secretos de producción desde PRs no confiables.

## Qué se ejecuta al encender

El Worker utiliza `SaveKernel` del servicio oficial de Kaggle con
`SAVE_AND_RUN_ALL`, guarda un script **privado** dedicado y solicita una T4.
El notebook anterior `jarvis-chat-autoconectado` no se modifica.
El nuevo script usa estos datasets ya presentes en tu cuenta:

- `juanxaviercasa/qwen2-5-coder-abliterated-suite-gguf`
- `juanxaviercasa/hermes-agent-suite-gguf`

Se registra la variante GGUF más pequeña disponible de cada familia y se limita
Ollama a un modelo y una generación simultáneos. El primer mensaje puede tardar
en cargar los pesos. Antes de conectar el túnel se precarga el modelo de código para evitar que su carga
inicial agote el tiempo de la primera consulta. Cambiar a otro modelo todavía puede
requerir una carga inicial. Que el servidor esté conectado no garantiza que cualquier
modelo quepa en memoria: los errores de carga se muestran en la interfaz.

El script genera un Quick Tunnel y registra su dirección mediante un callback
autenticado. **El dominio de la aplicación es fijo**, aunque cambie la dirección
interna del túnel. No hace falta configurar un túnel con nombre para este diseño.
El backend comprueba el servidor antes de marcar la IA como conectada.

**Apagar IA** pide al proceso que cierre Ollama, el router y el túnel en el
próximo heartbeat (unos 30 segundos, salvo una petición en curso). No es una
cancelación administrativa inmediata de Kaggle. Si el proceso está bloqueado,
detén la sesión desde Kaggle; el límite máximo de ejecución también la cierra.
Si el arranque queda «sin confirmar», revisa y detén la sesión en Kaggle: no se
reintenta automáticamente para evitar duplicar consumo de GPU.

## Barra de herramientas y perfiles multimodales

La barra del mensaje permite adjuntar hasta tres archivos de texto/código (50 KB
cada uno), leer PDF y DOCX de hasta 8 MB y transcribir archivos de audio de hasta
8 MB. Los documentos se extraen en la sesión de conversación de Kaggle: PDF con
texto hasta 100 páginas y DOCX con límites de descompresión. La lectura tiene
un límite de 45 segundos y se ejecuta en un proceso separado. Se conservan hasta
60 000 caracteres por documento y la interfaz avisa si se recorta el contenido.
Los PDF escaneados todavía necesitan conectar OCR. Los archivos DOC antiguos
no están soportados. El texto adjunto se envía
como contexto de la conversación y se guarda en el historial local. Lectura de
imágenes, edición y síntesis musical/voz todavía no están integrados.

Elige un perfil antes de pulsar **Encender IA**. Para cambiar de motor, apaga la
sesión actual y espera su cierre. Se monta solamente el dataset correspondiente:

| Perfil | Pesos | Motor |
|---|---|---|
| Conversación/código y audio a texto | Hermes y Qwen Coder | Ollama; Whisper base en CPU con PyTorch |
| Imagen | `flux1-schnell-pack` (GGUF Q4, CLIP, T5 y VAE locales) | ComfyUI + ComfyUI-GGUF, cuatro pasos, 512/768 px |
| Video experimental | `wan22-ti2v-5b-video` (checkpoint original) | Wan2.2 nativo, 17 cuadros a 640×384, CPU offload |

El perfil FLUX prepara en GPU una copia FP16 del T5 FP8 original antes de
habilitar el túnel. La copia queda en `/kaggle/temp/jarvis-flux-cache`, fuera
del directorio de resultados y sin modificar el dataset original. ComfyUI usa
cuatro hilos de CPU, gestión de memoria convencional y carga los componentes
por etapas. Si la ejecución tarda más de 90 segundos, registra una captura de
pila en `comfy.log` para diagnóstico; el cliente recibe solo etiquetas de progreso.

Los motores multimedia usan revisiones fijas de sus repositorios. La cola de
Kaggle conserva el trabajo si se detiene la espera o se recarga la página; el
frontend recupera el trabajo de la misma sesión. Solo se permite una generación
simultánea y hasta 20 resultados por sesión. Se consultan estados mediante
peticiones cortas para evitar los límites del túnel. Las imágenes y videos se
previsualizan y descargan mediante el proxy autenticado. Descarga los resultados
antes de apagar: los archivos de Kaggle son temporales. El perfil de video es
experimental: los 16 GB de una T4 pueden ser insuficientes aun con CPU offload;
que el servidor arranque no significa que la inferencia haya sido validada.

Fuentes de implementación: [API de ComfyUI](https://docs.comfy.org/development/comfyui-server/comms_routes),
[ComfyUI-GGUF](https://github.com/city96/ComfyUI-GGUF),
[Wan2.2](https://github.com/Wan-Video/Wan2.2).

## Desarrollo y pruebas

```bash
npm ci
npm run build
npm test
npm run dev
```

Para desarrollo autenticado, crea `.dev.vars` (ignorado por Git):

```text
ADMIN_PASSWORD="una-clave-personal-de-al-menos-16-caracteres"
SESSION_SECRET="valor-aleatorio-de-al-menos-32-caracteres"
KAGGLE_API_TOKEN="tu-token-de-kaggle"
```

Sin secretos, la interfaz informa que falta configurar el despliegue. No hay
credenciales de demostración ni simulaciones de respuestas activadas en producción.
Para arrancar Kaggle desde una preview necesitarás un callback HTTPS público
alcanzable y ajustar `APP_ORIGIN`; localhost no sirve como callback de Kaggle.

Las pruebas automatizadas verifican sesiones, autenticación, protección de
origen, idempotencia de encendido, callbacks, apagado y carreras entre arranque
y estado con servicios externos simulados. No consumen GPU.

## Archivos

- `index.html`: interfaz, historial local, acceso y botones de encendido/apagado.
- `worker.js`: API de control, estado persistente y proxy de inferencia.
- `security.js`: sesiones firmadas y validación del destino del túnel.
- `kaggle_runner.py`: preparación de modelos y conexión de la sesión.
- `router_server.py`: adaptador de texto/código a Ollama.
- `media_engine.py`: flujos fijos de FLUX/Wan y trabajos multimedia asíncronos.
- `catalog.js`: perfiles permitidos y sus datasets verificados.
- `build.mjs`: empaqueta las plantillas y copia la interfaz a `public/`.
- `wrangler.jsonc`: configuración de Workers, assets y Durable Object.

## Límites actuales

- Chat, código, dictado y archivos de texto; motores FLUX y Wan por perfil.
  Video en T4 está marcado como experimental hasta validar una generación real.
  OCR, análisis de imágenes, síntesis de voz/música, edición de
  archivos y terminal interactivo todavía requieren adaptadores adicionales.
- Historial local al navegador; el Worker no almacena tus conversaciones.
- Respuestas completas, sin SSE: Quick Tunnels no admite SSE.
- La cuota y disponibilidad de Kaggle condicionan el arranque. La web permanece
  disponible con la GPU apagada.
- El código de sesión contiene una clave temporal de alcance limitado y se
  guarda **solo en un script privado de Kaggle**. Nunca publiques ese script
  generado ni sus archivos de ejecución. El token administrativo no sale del Worker.
- Cloudflare aplica sus propios límites y tarifas; revisa tu plan de Workers y
  Durable Objects. No se garantiza un proveedor ilimitado ni siempre gratuito.

## Estado de entrega

Aplicación desplegada mediante GitHub y Workers Builds con dominio y secretos
configurados. Conversación y dictado fueron verificados en sesiones reales de
Kaggle. La disponibilidad de otros motores se valida por separado; las pruebas
simuladas no reemplazan una generación con GPU.


### Verificación real del 24 de octubre de 2026

Se verificó acceso al dominio, encendido por botón, instalación en Kaggle,
registro automático del túnel y una respuesta real de `qwen-coder:latest` a una
consulta Python. El primer intento de inferencia en frío agotó la espera del
túnel; el segundo devolvió la función correcta. Se añadió precarga del modelo
de código al arranque para mitigar ese caso. Después se validó un nuevo arranque
completo: alcanzó la fase de precarga, conectó el túnel y la primera consulta
de código respondió correctamente. La GPU se apagó al terminar la prueba.

Se verificó también el perfil FLUX con los cuatro componentes del dataset
`flux1-schnell-pack`: generó una imagen real de 512×512, la mostró en el chat y
el botón **Descargar imagen** guardó el PNG correctamente. Se comprobó la
recuperación de un trabajo al recargar la página. La primera carga de pesos
todavía puede tardar varios minutos. La GPU se apagó al finalizar. El adaptador
de video está implementado, pero todavía no tiene validación de inferencia real.


### Entrada por voz

El botón **Dictar** graba hasta que el usuario pulsa **Terminar**. La grabación
se envía autenticada al túnel privado y Whisper `base`, ejecutado dentro de la
sesión de Kaggle, la convierte a texto. El texto queda en el editor para
revisarlo antes de pulsar **Enviar**. Cambiar de conversación u ocultar la
pestaña detiene el micrófono. Whisper base sobre PyTorch se descarga y comprueba
durante el arranque; la primera transcripción aún puede tardar al cargarlo en el
proceso servidor. El audio se limita a 8 MB y el
archivo temporal se elimina después de transcribirlo.

Validación: pruebas del controlador, proxy de audio, grabación persistente hasta
**Terminar**, permiso rechazado, cancelación y navegador incompatible. Se verificó
también una grabación real: la respuesta de Whisper llegó al editor del dominio
y la GPU se apagó al finalizar.
# Espacio de trabajo y agentes

La ampliación añade proyectos con conversaciones persistentes, recuerdos
editables, conectores OAuth de GitHub/Drive y un panel de tareas. Los adaptadores
de Browser Use, OpenHands, Pipecat y Mem0 se ejecutan en Oracle y requieren
instalación y verificación en ese servidor; no funcionan dentro del Worker.
Consulta [INTEGRATIONS.md](INTEGRATIONS.md) para arquitectura, permisos,
almacenamiento, instalación y límites reales de esta integración.


### Verificación multimedia con la cuenta del equipo

FLUX se verificó también en `juxacasa/jarvis-image-engine`: arranque GPU, imagen real de 512×512 (semilla 2129796635), descarga PNG válida y recuperación del mismo resultado tras recargar. Se corrigió el conflicto de inicialización del asignador CUDA dejando que ComfyUI configure el entorno antes de importar PyTorch. El diagnóstico y sus límites se describen en ENGINE-DIAGNOSTICS.md. El apagado posterior se confirmó tanto en JARVIS como en GetKernelSessionStatus de Kaggle (COMPLETE). Video sigue pendiente de una generación completa.
