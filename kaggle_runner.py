"""Template launched privately by the Worker. RUN_CONFIG and ROUTER_SOURCE are injected.

The repository never contains runtime keys or the Kaggle administrative token.
"""
import glob
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

processes = []
stop_event = threading.Event()
phase = 'starting'
message = 'Preparando el entorno de Kaggle'
public_url = None
model_names = []
last_contact = time.monotonic()
ready_since = None
active_until = None


def heartbeat(current_phase=None, extra=None):
    global last_contact, active_until
    import requests
    payload = {'runId': RUN_CONFIG['runId'], 'phase': current_phase or phase,
               'message': message, 'origin': public_url, 'models': model_names}
    if extra:
        payload.update(extra)
    if phase == 'ready':
        try:
            local = requests.get('http://127.0.0.1:8000/health', headers={'Authorization': 'Bearer '+RUN_CONFIG['key']}, timeout=5).json()
            payload['busy'] = bool(local.get('busy'))
        except Exception:
            payload['busy'] = True
    response = requests.post(RUN_CONFIG['callback'], json=payload,
                             headers={'Authorization': 'Bearer ' + RUN_CONFIG['key']}, timeout=20)
    if response.status_code in (401, 409):
        stop_event.set()
        return
    response.raise_for_status()
    last_contact = time.monotonic()
    result = response.json()
    if result.get('lastActivity'):
        active_until = time.monotonic() + max(0, (result['lastActivity']/1000 + result.get('idleSeconds',900))-time.time())
    if result.get('stop'):
        stop_event.set()


def report_stage(text):
    global message
    message = text


def report_loop():
    while not stop_event.is_set():
        try:
            heartbeat()
        except Exception:
            pass  # Retry temporary Worker/tunnel failures without printing any secrets.
        if phase == 'ready' and time.monotonic()-last_contact > 300:
            stop_event.set()
        stop_event.wait(30)


def check_stop():
    if stop_event.is_set():
        raise InterruptedError('Se solicitó detener la sesión')



def check_bootstrap_network():
    """Use the platform DNS as configured; never replace resolvers or bypass egress rules."""
    from urllib.parse import urlsplit
    callback_host = urlsplit(RUN_CONFIG['callback']).hostname
    if not callback_host:
        raise RuntimeError('Callback de la aplicación inválido')
    hosts = [callback_host, 'github.com']
    report_stage('Comprobando conectividad del entorno de Kaggle')
    for attempt in range(2):
        failed = False
        for host in hosts:
            check_stop()
            try:
                result = subprocess.run([sys.executable, '-c',
                    'import socket,sys;socket.getaddrinfo(sys.argv[1],443)', host],
                    capture_output=True, text=True, timeout=6, check=False)
                failed = failed or result.returncode != 0
            except subprocess.TimeoutExpired:
                failed = True
        if not failed:
            return
        if attempt == 0:
            stop_event.wait(2)
    raise RuntimeError('DNS de Kaggle sin conexión efectiva. Se detuvo la preparación antes de descargar o cargar modelos.')


def command(args, timeout=600):
    check_stop()
    # Keep bootstrap interruptible: a stop request must work before model loading finishes.
    child = subprocess.Popen(args, start_new_session=True)
    deadline = time.monotonic() + timeout
    try:
        while child.poll() is None:
            check_stop()
            if time.monotonic() > deadline:
                raise TimeoutError('La preparación superó el tiempo permitido')
            stop_event.wait(1)
        if child.returncode:
            raise RuntimeError('Falló un comando de preparación; consulta el registro de Kaggle')
    finally:
        if child.poll() is None:
            import signal
            os.killpg(child.pid, signal.SIGTERM)
            child.wait(timeout=15)


def wait_http(url, timeout=90, headers=None):
    import requests
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        check_stop()
        try:
            result = requests.get(url, headers=headers or {}, timeout=4)
            if result.ok:
                return result
        except requests.RequestException:
            pass
        stop_event.wait(2)
    raise RuntimeError('Un servicio no respondió durante el arranque')


def select_gguf_checkpoint(files, checkpoint):
    """Select the server-pinned variant; never silently substitute a larger model."""
    name = checkpoint.get('filename', '')
    size = checkpoint.get('bytes')
    if not isinstance(name, str) or Path(name).name != name or not isinstance(size, int) or size <= 0:
        raise ValueError('Configuración de checkpoint inválida')
    matches = sorted(p for p in files if Path(p).name == name)
    if not matches:
        raise RuntimeError('Falta el checkpoint exacto configurado: ' + name)
    chosen = matches[0]
    if os.path.getsize(chosen) != size:
        raise RuntimeError('Tamaño de checkpoint inesperado: ' + name)
    with open(chosen, 'rb') as source:
        if source.read(4) != b'GGUF':
            raise RuntimeError('El archivo no tiene una cabecera GGUF válida: ' + name)
    return chosen


def context_for_alias(alias):
    return {'qwen-research':8192,'qwen-cyber-27b':32768,'qwen-coder-eval-27b':32768,'qwen-coder-eval':16384,'qwen-coder':16384}.get(alias,4096)


def prepare_chat():
    global message, model_names
    import requests
    command([sys.executable, '-m', 'pip', 'install', '-q', 'openai-whisper', 'pypdf'])
    message = 'Instalando Ollama y el conector de Cloudflare'
    validated_ollama = '0.40.11' if RUN_CONFIG.get('profile') in ('coding_eval_27b','cyber') else None
    if validated_ollama:
        os.environ['OLLAMA_VERSION'] = validated_ollama
    if not shutil.which('ollama') or validated_ollama:
        if not shutil.which('zstd'):
            command(['apt-get', 'update', '-qq'])
            command(['apt-get', 'install', '-y', '-qq', 'zstd'])
        command(['curl', '-fsSL', 'https://ollama.com/install.sh', '-o', '/kaggle/working/install-ollama.sh'])
        command(['sh', '/kaggle/working/install-ollama.sh'])
    os.environ['OLLAMA_HOST'] = '127.0.0.1:11434'
    os.environ['OLLAMA_MAX_LOADED_MODELS'] = '1'
    os.environ['OLLAMA_NUM_PARALLEL'] = '1'
    os.environ['JARVIS_ACCESS_KEY'] = RUN_CONFIG['key']
    ollama_log = open('/kaggle/working/ollama.log', 'w')
    processes.append(subprocess.Popen(['ollama', 'serve'], stdout=ollama_log, stderr=subprocess.STDOUT, start_new_session=True))
    wait_http('http://127.0.0.1:11434/api/tags')
    if validated_ollama and requests.get('http://127.0.0.1:11434/api/version', timeout=10).json().get('version') != validated_ollama:
        raise RuntimeError('La versión de Ollama no coincide con la validada para 27B')
    message = 'Registrando el especialista seleccionado'
    files = glob.glob('/kaggle/input/**/*.gguf', recursive=True)
    specialist = {'coding': ('qwen-coder', 'coder'), 'coding_eval': ('qwen-coder-eval', 'qwen'), 'coding_eval_14b': ('qwen-coder-reference', 'coder'), 'coding_eval_27b': ('qwen-coder-eval-27b', 'qwen'), 'browser': ('hermes-agent', 'hermes'), 'chat': ('qwen-chat', 'qwen'), 'research': ('qwen-research', 'qwen'), 'cyber': ('qwen-cyber-27b', 'qwen')}[RUN_CONFIG.get('profile', 'chat')]
    for alias, pattern in [specialist]:
        if RUN_CONFIG.get('checkpoint'):
            chosen = select_gguf_checkpoint(files, RUN_CONFIG['checkpoint'])
        else:
            candidates = [p for p in files if pattern in p.lower() and (not re.search(r'-\d{5}-of-\d{5}\.gguf$', p) or '-00001-of-' in p)]
            if not candidates:
                continue
            chosen = min(candidates, key=os.path.getsize)
        print('Checkpoint seleccionado:', Path(chosen).name, os.path.getsize(chosen), 'bytes', flush=True)
        modelfile = Path('/kaggle/working/Modelfile-' + alias)
        context = context_for_alias(alias)
        modelfile.write_text('FROM "' + chosen + '"\nPARAMETER num_ctx ' + str(context) + '\nPARAMETER temperature 0.2\n')
        if alias == 'whiterabbit-cyber':
            # Canonical Ollama ChatML, matching upstream DeepHat message delimiters.
            template = '{{- range .Messages }}<|im_start|>{{ .Role }}\n{{ .Content }}<|im_end|>\n{{ end }}<|im_start|>assistant\n'
            with modelfile.open('a') as out:
                out.write('TEMPLATE """' + template + '"""\nPARAMETER stop "<|im_start|>"\nPARAMETER stop "<|im_end|>"\n')
        command(['ollama', 'create', alias, '-f', str(modelfile)], timeout=900)
        if RUN_CONFIG.get('checkpoint'):
            info = requests.post('http://127.0.0.1:11434/api/show', json={'model':alias}, timeout=20)
            info.raise_for_status()
            details = info.json().get('details', {})
            selected = {'filename':Path(chosen).name,'bytes':os.path.getsize(chosen),'alias':alias,'context':context,'details':{k:details.get(k) for k in ('parameter_size','quantization_level','family')},'template':'chatml' if alias == 'whiterabbit-cyber' else 'automatic'}
            import json
            Path('/kaggle/working/selected-model.json').write_text(json.dumps(selected,indent=2))
            print('Modelo verificado:', json.dumps(selected), flush=True)
    model_names = [m['name'] for m in requests.get('http://127.0.0.1:11434/api/tags', timeout=10).json().get('models', [])]
    if not model_names:
        raise RuntimeError('No se encontraron modelos GGUF compatibles en los datasets vinculados')
    message = 'Cargando el especialista en GPU para la primera consulta'
    preferred = next((name for name in model_names if name.split(':')[0] == 'qwen-coder'), model_names[0])
    evaluation = RUN_CONFIG.get('profile') in ('coding_eval', 'coding_eval_14b', 'coding_eval_27b','cyber','research')
    warm_body = {'model':preferred,'stream':False,'keep_alive':'15m','options':{'num_predict':32 if evaluation else 8,'temperature':0}}
    if evaluation:
        warm_body.update({'messages':[{'role':'user','content':'Responde únicamente: listo.'}]})
        if RUN_CONFIG.get('profile') in ('coding_eval','coding_eval_27b','cyber','research'):
            warm_body['think'] = False
    else:
        warm_body['prompt'] = 'Responde únicamente: listo.'
    warmed = requests.post('http://127.0.0.1:11434/api/' + ('chat' if evaluation else 'generate'), json=warm_body, timeout=(10,300))
    warmed.raise_for_status()
    warm_data = warmed.json()
    warm_content = warm_data.get('message',{}).get('content','') if evaluation else warm_data.get('response','')
    if warm_data.get('error') or not str(warm_content).strip():
        raise RuntimeError('El modelo no pudo cargarse en memoria o completar la inferencia de calentamiento')
    check_stop()

    if evaluation:
        import json
        runtime = {'ollamaVersion':requests.get('http://127.0.0.1:11434/api/version',timeout=10).json().get('version')}
        active = requests.get('http://127.0.0.1:11434/api/ps',timeout=10).json().get('models',[])
        runtime['models'] = [{k:m.get(k) for k in ('name','size','size_vram','context_length')} for m in active]
        try:
            gpu = subprocess.run(['nvidia-smi','--query-gpu=name,memory.total,memory.used','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=10,check=True)
            runtime['gpuSnapshot'] = gpu.stdout.strip().splitlines()
        except (OSError,subprocess.SubprocessError):
            runtime['gpuSnapshot'] = None
        Path('/kaggle/working/model-runtime.json').write_text(json.dumps(runtime,indent=2))

    # Download and validate the speech model before exposing the tunnel. Loading
    # it for the first time inside a request can make a quick tunnel return 502.
    message = 'Preparando el modelo de voz para dictado'
    command([
        sys.executable, '-c',
        "import whisper; whisper.load_model('base', device='cpu')",
    ], timeout=900)
    check_stop()
    Path('/kaggle/working/router_server.py').write_text(ROUTER_SOURCE)
    # The permanent frontend is hosted in Cloudflare; only the protected API is used here.
    Path('/kaggle/working/index.html').write_text('<!doctype html><title>JARVIS engine</title>JARVIS engine')
    return 'router_server:app'


try:
    threading.Thread(target=report_loop, daemon=True).start()
    check_bootstrap_network()
    command([sys.executable, '-m', 'pip', 'install', '-q', 'requests', 'fastapi', 'uvicorn'])
    import requests
    profile = RUN_CONFIG.get('profile', 'chat')
    os.environ['JARVIS_PROFILE'] = profile
    os.environ['JARVIS_ACCESS_KEY'] = RUN_CONFIG['key']
    cloudflared = Path('/kaggle/working/cloudflared')
    command(['curl', '-fLsS', '--retry', '4', '--retry-all-errors', '--retry-delay', '3', '--connect-timeout', '15', '--max-time', '90', 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64', '-o', str(cloudflared)], timeout=540)
    cloudflared.chmod(0o700)
    if profile in ('chat', 'coding', 'coding_eval', 'coding_eval_14b', 'coding_eval_27b', 'browser', 'research', 'cyber'):
        server = prepare_chat()
    else:
        message = 'Preparando MusicGen Small' if profile == 'music' else 'Preparando FLUX para imágenes' if profile == 'image' else ('Preparando LTX-2.5 con audio' if profile == 'video_ltx' else 'Preparando Wan para video')
        Path('/kaggle/working/media_engine.py').write_text(MEDIA_SOURCE)
        sys.path.insert(0, '/kaggle/working')
        from media_engine import prepare
        model_names = prepare(command, processes, check_stop, report_stage)
        server = 'media_engine:app'
    router_log = open('/kaggle/working/router.log', 'w')
    processes.append(subprocess.Popen([sys.executable, '-m', 'uvicorn', server, '--host', '127.0.0.1', '--port', '8000'], cwd='/kaggle/working', stdout=router_log, stderr=subprocess.STDOUT, start_new_session=True))
    headers = {'Authorization': 'Bearer ' + RUN_CONFIG['key']}
    wait_http('http://127.0.0.1:8000/health', timeout=300 if profile == 'music' else 90, headers=headers)
    message = 'Conectando Kaggle con tu aplicación'
    tunnel_log = open('/kaggle/working/cloudflared.log', 'w')
    processes.append(subprocess.Popen([str(cloudflared), 'tunnel', '--url', 'http://127.0.0.1:8000', '--no-autoupdate'], stdout=tunnel_log, stderr=subprocess.STDOUT, start_new_session=True))
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        check_stop()
        match = re.search(r'https://[-a-z0-9]+\.trycloudflare\.com', Path('/kaggle/working/cloudflared.log').read_text())
        if match:
            public_url = match.group(0)
            break
        stop_event.wait(2)
    if not public_url:
        raise RuntimeError('Cloudflare no devolvió la dirección del túnel')
    wait_http(public_url + '/health', headers=headers)
    # Ready means installed, registered and reachable; first inference can still load weights.
    ready_since = time.monotonic()
    phase = 'ready'
    message = 'Modelos registrados y servidor conectado'
    registration_deadline = time.monotonic() + 180
    while time.monotonic() < registration_deadline:
        check_stop()
        try:
            heartbeat()
            check_stop()
            break
        except requests.RequestException as exc:
            code = getattr(getattr(exc, 'response', None), 'status_code', None)
            detail = ''
            if getattr(exc, 'response', None) is not None:
                try: detail = str(exc.response.json().get('detail', ''))[:250]
                except ValueError: pass
            print('Esperando el registro del túnel en Cloudflare; HTTP:', code, detail, flush=True)
            stop_event.wait(5)
    else:
        raise RuntimeError('El túnel respondió en Kaggle pero Cloudflare no pudo registrarlo a tiempo')
    print('JARVIS preparado. Vuelve a tu aplicación para conversar.', flush=True)
    while not stop_event.wait(5):
        if time.monotonic() - ready_since > RUN_CONFIG.get('maxSessionSeconds',3600):
            break
        if any(p.poll() is not None for p in processes):
            raise RuntimeError('Terminó uno de los servicios de la sesión')
except InterruptedError:
    pass
except Exception as exc:
    phase = 'error'
    message = 'Error de preparación: ' + type(exc).__name__ + '. Consulta los registros de Kaggle.'
    try:
        heartbeat('error')
    except Exception:
        pass
    raise
finally:
    stop_event.set()
    for process in reversed(processes):
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    for process in reversed(processes):
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    if phase != 'error':
        try:
            heartbeat('off')
        except Exception:
            pass
