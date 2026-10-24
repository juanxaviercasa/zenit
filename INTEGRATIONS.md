# JARVIS: workspace and agents

## Architecture

The existing frontend and Kaggle controller remain in Cloudflare. `platform.js`
adds projects, explicit memories and OAuth connectors to a separate authenticated
Durable Object workspace instance. `workspace.js` supplies the new workspace panel. These features
do not require a running GPU session.

Python services run on the user's Oracle instance, not in a Worker or in the
Kaggle notebook. Browser Use controls its own headless browser. OpenHands runs
each coding task in a Docker workspace. Pipecat uses local Whisper and Kokoro
and sends LLM requests to Kaggle through the Worker. Mem0 uses local embeddings
and a local Qdrant store. No OpenAI account is required: the OpenAI SDK classes
are protocol adapters pointed at the JARVIS endpoint.

This integrates the selected libraries, not a wholesale fork of LibreChat or
OpenManus. Their full platforms are not bundled. The interface remains ours;
the task queue, planner and model catalogue are native JARVIS implementations.
LiveKit is an alternative to Pipecat, not a second simultaneous audio system.

## Storage and permissions

- Browser: existing local history, plus the opt-in preference for using memory.
- Cloudflare Durable Object: project conversation text, explicit memories,
  encrypted OAuth tokens and temporary OAuth state. AES-GCM derives its key
  from SESSION_SECRET. Rotating that secret requires reconnecting providers.
- Oracle `/var/lib/jarvis`: task history, Mem0 records/vector index, model caches.
  Coding workspaces persist under `workspaces/<task-id>`. Completed coding tasks
  offer a ZIP of up to 1000 regular source files / 20 MB; symlinks and dependency
  folders are excluded. This is a source export, not a full environment backup.
- Kaggle: existing temporary generated media. This release does not automatically
  copy images/videos to Oracle or Drive. Download them before shutting Kaggle down.
- Drive: conversation text only when the user presses Save. `drive.file` can see
  files created or individually authorized for this app, not the entire Drive.
- GitHub: `read:user`, public-repository listing only; private repositories and
  Git push permissions are deliberately not requested by this OAuth integration.
- Remote agents do not automatically receive GitHub/Drive OAuth credentials.
  Authenticated browsing of the user's accounts and agent connector tool access
  require additional scoped integration; the browser starts with a fresh profile.

## Oracle install

Requires Ubuntu/Debian, Python 3.12+ (3.13 recommended), Docker for coding tasks,
adequate disk space and RAM for local audio/embedding models. Check actual VM
capacity before installing all dependencies. Browser Use, Pipecat and OpenHands
version pins are in `oracle/requirements.txt`; installation compatibility must
be checked on the actual Oracle architecture. The OpenHands agent-server image
tag must exist for that version/architecture; set OPENHANDS_IMAGE to a verified
tag or digest before enabling coding.

1. Place this checkout in `/opt/jarvis`. Create a dedicated `jarvis` account with
   home `/var/lib/jarvis` and create that data directory owned by it.
2. Create `/opt/jarvis/.venv` using Python 3.12+ and install
   `oracle/requirements.txt`. Create separate `.venv-browser` and `.venv-coding`
   environments and install `requirements-browser.txt` and `requirements-coding.txt`
   respectively. Browser Use and Pipecat pin incompatible aiohttp versions and
   must not share a Python environment. Install Browser Use's Chromium runtime and required
   OS libraries as documented upstream (`uvx browser-use install`), under the
   jarvis account/cache paths used by the service. Install audio dependencies
   (FFmpeg, espeak-ng) as required by Whisper/Kokoro.
3. Copy `oracle/agents.env.example` to `/etc/jarvis/agents.env`, mode 0640,
   owner root:jarvis. Generate a random AGENT_BRIDGE_TOKEN of at least 32
   characters. Configure the same token as a Cloudflare secret. Never commit it.
4. Copy `oracle/jarvis-agents.service` into systemd, reload and start it. The HTTP
   service listens on localhost:8788 only. Publish it through an authenticated
   HTTPS tunnel, with AGENT_BRIDGE_URL set to that origin in Cloudflare. All
   endpoints require the bridge token; there is no public health or docs endpoint.
   Alternatively `jarvis-tunnel.service` uses an official Cloudflare Quick Tunnel
   and `tunnel.py` re-registers its address every 30 seconds. The Worker verifies
   the tunnel host and health, and expires registrations after 120 seconds. This
   avoids manual URL updates but has Quick Tunnel availability limits; a named
   tunnel is preferable for sustained production use.
5. Test `/health` through the Worker. Enable VOICE_ENABLED and CODING_ENABLED
   separately after real tests. Docker group membership grants host-level power
   to the service; use this dedicated host/account, never mount the Docker socket
   or the SSH key inside agent workspaces. Do not expose the Docker API publicly.
6. WebRTC needs UDP connectivity through OCI network rules and the VM firewall.
   An HTTPS tunnel carries signalling only, not the media connection. Test the
   selected network before enabling voice; TURN deployment is not included.

Task timeouts: 15 minutes, browser limit 20 steps, coding limit 30 iterations,
one active task and up to four queued/running tasks. Cancel stops the worker
process and attempts workspace cleanup; it cannot reverse actions already
performed on websites. Interrupted tasks are marked and never replayed on restart.
The planner returns a plan; it does not silently execute its steps.

## Worker secrets and OAuth applications

Existing ADMIN_PASSWORD, SESSION_SECRET and KAGGLE_API_TOKEN remain unchanged.

- AGENT_BRIDGE_URL: HTTPS origin of the Oracle service.
- AGENT_BRIDGE_TOKEN: shared private bridge credential.
- AGENT_LLM_TOKEN: separate inference-only credential. Set JARVIS_LLM_TOKEN to
  the same value in Oracle. This key cannot control agents or read the workspace.
- GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET: GitHub OAuth app. Callback:
  `https://jarvis.forjavia.site/api/connectors/github/callback`.
- GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET: Google Web OAuth client, Drive API
  enabled, consent screen configured. Callback:
  `https://jarvis.forjavia.site/api/connectors/drive/callback`.

Authorize connections from the workspace panel. OAuth uses state, PKCE,
fixed redirect URLs and server-side token exchange. Callbacks consume state
once and expire after ten minutes. User consent and provider account access
cannot be substituted by a deployment secret.

## Model capability and validation

The updated Kaggle router accepts OpenAI-style text tool calls/results and
JSON output schemas, converts them to Ollama requests and returns normalized
tool calls. Existing custom GGUF models must actually support reliable tools
and structured output; this adapter does not add those capabilities to a model.
The browser adapter uses text DOM context rather than image vision.
Streaming for the Oracle clients is SSE framing of a completed Kaggle answer,
not token-by-token inference. Voice therefore still has model-generation delay.

`npm run build && npm test`

`python3 -m unittest discover -s oracle -p 'test_*.py' -v`

These check project/memory persistence, OAuth state/PKCE/token encryption,
authentication, bridge routing, task persistence and cancellation. They do not
prove browser automation, Docker, audio or Mem0 work on Oracle. Run end-to-end
tests after installing the actual dependencies and configuring the provider apps.

## Upstream sources and licenses

Dependencies retain their own licenses; we do not relabel their source as ours.

- Browser Use: https://github.com/browser-use/browser-use (MIT).
- OpenHands SDK: https://github.com/OpenHands/software-agent-sdk (MIT).
- Pipecat: https://github.com/pipecat-ai/pipecat (BSD-2-Clause).
- Mem0: https://github.com/mem0ai/mem0 (Apache-2.0).
- Interface research: https://github.com/LibreChat-AI/LibreChat (MIT).
- Task orchestration research: https://github.com/FoundationAgents/OpenManus (MIT).
- Model-routing research: https://github.com/microsoft/JARVIS (MIT).

Open WebUI code is not incorporated; its custom branding conditions do not
apply to this implementation. Keep upstream notices if vendoring source later.

## Oracle validation, 24 October 2026

Installed on the existing forjavia-pilot ARM64 instance, in dedicated jarvis
account and three Python environments. The controller and private tunnel are
systemd services and the tunnel registers successfully with the Worker.
Verified Browser Use starts Chromium and opens example.com; OpenHands starts
an ARM64 sandbox and executes Python (2+2=4), then closes it. Pipecat loads
Whisper/Kokoro/Silero and establishes a synthetic local WebRTC audio connection.
Mem0 stores and retrieves a disposable test memory using local embeddings; the
test memory was removed. These checks do not establish an external microphone
call, or reliable model-driven browser/coding tasks. Kaggle model tool support
and OAuth applications must still be validated independently.

On Ubuntu 24.04 the executable-scoped `oracle/jarvis-chromium.apparmor` profile
permits Chromium to create its sandbox namespace. No global sandbox restriction
is disabled. Playwright installs Chromium under the jarvis account's cache.

### Voice transport update

External WebRTC signalling succeeded but the UDP media connection did not
connect. The frontend now uses authenticated WebSocket PCM audio through the
existing Worker and Oracle tunnel (16 kHz microphone input / 24 kHz playback).
The browser audio worklet emits bounded 20 ms packets; closing the panel stops
the microphone and playback. An external synthetic WebSocket test received
status/ready and sent PCM successfully. A full spoken conversation still needs
verification. WebRTC remains an optional backend transport.

The browser-agent smoke run returned content unrelated to its requested
example.com task. Browser/coding results are therefore marked for review;
explicit URL tasks restrict the browser to those hostnames. Successful process
completion is not evidence that the model achieved the user's objective.
