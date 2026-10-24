"""Authenticated Oracle control plane; model requests stay behind the Worker.

No uploaded SSH keys, arbitrary shell endpoints or Docker socket HTTP proxy.
"""
import asyncio
import contextlib
import hmac
import importlib.metadata
from functools import lru_cache
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import time
import uuid
import zipfile

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import JSONResponse, FileResponse

TOKEN = os.environ.get('AGENT_BRIDGE_TOKEN', '')
if len(TOKEN) < 32:
    raise RuntimeError('AGENT_BRIDGE_TOKEN debe tener al menos 32 caracteres')
ROOT = Path(os.environ.get('JARVIS_DATA_DIR', '/var/lib/jarvis'))
ROOT.mkdir(parents=True, exist_ok=True)
DB = ROOT / 'tasks.sqlite3'
ACTIVE = {}
LIMIT = asyncio.Semaphore(1)
app = FastAPI(title='JARVIS Oracle agents', docs_url=None, redoc_url=None, openapi_url=None)


def database():
    db = sqlite3.connect(DB)
    db.execute('CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
    return db


def save(job):
    with contextlib.closing(database()) as db:
        with db:
            db.execute('INSERT OR REPLACE INTO tasks VALUES (?,?)', (job['id'], json.dumps(job)))


def load(job_id):
    with contextlib.closing(database()) as db:
        row = db.execute('SELECT payload FROM tasks WHERE id=?', (job_id,)).fetchone()
    return json.loads(row[0]) if row else None


def all_jobs():
    with contextlib.closing(database()) as db:
        return [json.loads(row[0]) for row in db.execute('SELECT payload FROM tasks ORDER BY rowid DESC LIMIT 100')]


@contextlib.asynccontextmanager
async def lifespan(_):
    for job in all_jobs():
        if job['status'] in ('queued', 'running'):
            job.update(status='interrupted', stage='El servidor se reinició; revisa lo realizado antes de repetir.')
            save(job)
    yield
    for task in list(ACTIVE.values()):
        task.cancel()
    await asyncio.gather(*list(ACTIVE.values()), return_exceptions=True)


app.router.lifespan_context = lifespan


@app.middleware('http')
async def auth(request, next_handler):
    if not hmac.compare_digest(request.headers.get('authorization', ''), 'Bearer ' + TOKEN):
        return JSONResponse({'detail': 'No autorizado'}, status_code=401)
    if int(request.headers.get('content-length', '0') or 0) > 100000:
        return JSONResponse({'detail': 'Petición demasiado grande'}, status_code=413)
    response = await next_handler(request)
    response.headers['Cache-Control'] = 'no-store'
    return response


async def body(request):
    raw = await request.body()
    if len(raw) > 100000:
        raise ValueError('Petición demasiado grande')
    return json.loads(raw)


@app.get('/health')
async def health():
    versions = await asyncio.to_thread(installed_versions)
    return {'status': 'ok', 'versions': versions, 'modelConfigured': bool(os.environ.get('JARVIS_LLM_BASE_URL')),
            'voiceEnabled': os.environ.get('VOICE_ENABLED') == '1',
            'codingEnabled': os.environ.get('CODING_ENABLED') == '1'}


@lru_cache(maxsize=1)
def installed_versions():
    versions = {}
    for name in ('pipecat-ai', 'mem0ai'):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = None
    for name, setting in [('browser-use', 'JARVIS_BROWSER_PYTHON'), ('openhands-sdk', 'JARVIS_CODING_PYTHON')]:
        try:
            result = subprocess.run([os.environ[setting], '-c',
                'import importlib.metadata; print(importlib.metadata.version('+repr(name)+'))'],
                capture_output=True, text=True, timeout=5, check=True)
            versions[name] = result.stdout.strip()
        except (KeyError, OSError, subprocess.SubprocessError):
            versions[name] = None
    return versions


@app.get('/v1/tasks')
async def tasks():
    return {'tasks': all_jobs()}


@app.post('/v1/tasks')
async def create(request: Request):
    try:
        b = await body(request)
        kind, prompt = b.get('kind'), b.get('prompt')
        model = b.get('model', 'auto')
        if model not in ('auto', 'hermes-agent:latest', 'qwen-coder:latest'):
            raise ValueError('Modelo no permitido')
        selected_model = ('qwen-coder:latest' if kind == 'coding' else 'hermes-agent:latest') if model == 'auto' else model
        if kind not in ('plan', 'browser', 'coding') or not isinstance(prompt, str) or not 1 <= len(prompt.strip()) <= 10000:
            raise ValueError('Tipo o descripción de tarea inválido')
        if kind in ('browser', 'coding') and b.get('confirmed') is not True:
            raise ValueError('Confirma que autorizas las acciones de esta tarea')
        if kind == 'coding' and os.environ.get('CODING_ENABLED') != '1':
            return JSONResponse({'detail': 'Activa el entorno Docker de programación en Oracle'}, status_code=503)
        if len(ACTIVE) >= 4:
            return JSONResponse({'detail': 'Hay cuatro tareas en cola; espera o cancela una'}, status_code=429)
        job = {'id': str(uuid.uuid4()), 'kind': kind, 'prompt': prompt.strip(), 'status': 'queued',
               'model': selected_model, 'routingReason': 'Modelo según tipo de tarea' if model == 'auto' else 'Elegido por el usuario',
               'stage': 'En cola', 'createdAt': int(time.time()*1000), 'events': [], 'result': None}
        save(job)
        task = asyncio.create_task(run(job))
        ACTIVE[job['id']] = task
        task.add_done_callback(lambda _: ACTIVE.pop(job['id'], None))
        return JSONResponse(job, status_code=202)
    except (ValueError, TypeError, AttributeError):
        return JSONResponse({'detail': 'Petición de tarea inválida'}, status_code=400)


@app.get('/v1/tasks/{job_id}')
async def detail(job_id: str):
    return load(job_id) or JSONResponse({'detail': 'Tarea desconocida'}, status_code=404)


@app.post('/v1/tasks/{job_id}/cancel')
async def cancel(job_id: str):
    task = ACTIVE.get(job_id)
    if task:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        job = load(job_id)
        if job and job['status'] in ('queued', 'running'):
            job.update(status='cancelled', stage='Cancelada antes de ejecutar')
            save(job)
    return load(job_id) or JSONResponse({'detail': 'Tarea desconocida'}, status_code=404)


@app.get('/v1/tasks/{job_id}/artifact')
async def artifact(job_id: str):
    job = load(job_id)
    if not job or not job.get('artifact'):
        return JSONResponse({'detail': 'No hay un proyecto descargable para esta tarea'}, status_code=404)
    return FileResponse(ROOT/'artifacts'/(job['id']+'.zip'), media_type='application/zip', filename='jarvis-project.zip')


def archive_workspace(job):
    source = ROOT/'workspaces'/job['id']
    if not source.is_dir():
        return False
    files, total = [], 0
    for folder, dirs, names in os.walk(source, followlinks=False):
        dirs[:] = [d for d in dirs if d not in ('.git', 'node_modules', '.venv', '__pycache__') and not (Path(folder)/d).is_symlink()]
        for name in names:
            file = Path(folder)/name
            if file.is_symlink() or not file.is_file():
                continue
            size = file.stat().st_size
            if total+size > 20000000 or len(files) >= 1000:
                continue
            total += size
            files.append(file)
    if not files:
        return False
    target = ROOT/'artifacts'
    target.mkdir(exist_ok=True)
    with zipfile.ZipFile(target/(job['id']+'.zip'), 'w', zipfile.ZIP_DEFLATED) as output:
        for file in files:
            output.write(file, file.relative_to(source))
    return True


async def run(job):
    process = None
    log = None
    try:
        async with LIMIT:
            job.update(status='running', stage='Preparando ' + job['kind'], startedAt=int(time.time()*1000))
            save(job)
            interpreter = {'browser': os.environ.get('JARVIS_BROWSER_PYTHON'),
                           'coding': os.environ.get('JARVIS_CODING_PYTHON')}.get(job['kind']) or sys.executable
            (ROOT/'logs').mkdir(exist_ok=True)
            log = (ROOT/'logs'/(job['id']+'.log')).open('ab')
            process = await asyncio.create_subprocess_exec(
                interpreter, str(Path(__file__).with_name('task_runner.py')),
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                stderr=log, start_new_session=True)
            process.stdin.write(json.dumps(job).encode())
            await process.stdin.drain()
            process.stdin.close()
            async with asyncio.timeout(900):
                while line := await process.stdout.readline():
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    if event.get('type') == 'result':
                        job['result'] = str(event.get('text', ''))[:60000]
                    elif event.get('type') == 'step':
                        job['stage'] = str(event.get('text', ''))[:500]
                        job['events'] = (job['events'] + [{'text': job['stage'], 'time': int(time.time()*1000)}])[-100:]
                    save(job)
                await process.wait()
            if process.returncode != 0 or job['result'] is None:
                raise RuntimeError('El agente no terminó correctamente; revisa el modelo y los servicios de Oracle.')
            if job['kind'] == 'coding':
                job['artifact'] = await asyncio.to_thread(archive_workspace, job)
            job.update(status='completed' if job['kind']=='plan' else 'review',
                       stage='Completada' if job['kind']=='plan' else 'Resultado del agente listo: verifica que cumple el objetivo.')
    except asyncio.CancelledError:
        job.update(status='cancelled', stage='Cancelada. Revisa las acciones ya realizadas.')
    except TimeoutError:
        job.update(status='error', stage='La tarea superó 15 minutos y se detuvo.')
    except Exception:
        job.update(status='error', stage='El agente falló. Comprueba dependencias, Docker y que Kaggle esté encendido en conversación.')
    finally:
        if process and process.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGTERM)
            try:
                await asyncio.wait_for(process.wait(), 15)
            except TimeoutError:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
                await process.wait()
        job['finishedAt'] = int(time.time()*1000)
        job['metrics'] = {'queueMs': max(0, job.get('startedAt', job['finishedAt'])-job['createdAt']),
                          'durationMs': max(0, job['finishedAt']-job.get('startedAt', job['finishedAt'])),
                          'reportedSteps': len(job.get('events', []))}
        save(job)
        if log:
            log.close()


MEMORY = None
MEMORY_LOCK = asyncio.Lock()


def memory():
    global MEMORY
    if MEMORY is None:
        from mem0 import Memory
        MEMORY = Memory.from_config({
            'llm': {'provider': 'openai', 'config': {'model': os.environ.get('JARVIS_MODEL', 'jarvis-auto-router'),
                'api_key': os.environ['JARVIS_LLM_TOKEN'], 'openai_base_url': os.environ['JARVIS_LLM_BASE_URL']}},
            'embedder': {'provider': 'huggingface', 'config': {'model': 'sentence-transformers/all-MiniLM-L6-v2'}},
            'vector_store': {'provider': 'qdrant', 'config': {'path': str(ROOT/'vectors'), 'embedding_model_dims': 384}},
            'history_db_path': str(ROOT/'memory.sqlite3')})
    return MEMORY


@app.post('/v1/memory')
@app.post('/v1/memory/search')
async def semantic_memory(request: Request):
    try:
        b = await body(request)
        text = b.get('text', '')
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 2000:
            raise ValueError()
        async with MEMORY_LOCK:
            if request.url.path.endswith('/search'):
                return await asyncio.to_thread(lambda: memory().search(text, filters={'user_id': 'personal'}, limit=5))
            # Explicit memories only; no automatic extraction of conversation secrets.
            return await asyncio.to_thread(lambda: memory().add(text, user_id='personal', infer=False))
    except (ValueError, TypeError):
        return JSONResponse({'detail': 'Texto de memoria inválido'}, status_code=400)
    except Exception:
        return JSONResponse({'detail': 'La memoria semántica no está disponible'}, status_code=503)


@app.post('/v1/voice/offer')
async def offer(request: Request):
    if os.environ.get('VOICE_ENABLED') != '1':
        return JSONResponse({'detail': 'La voz en tiempo real todavía no está activada en Oracle'}, status_code=503)
    try:
        from voice import accept_offer
        return await accept_offer(await body(request))
    except Exception:
        return JSONResponse({'detail': 'No se pudo iniciar la voz. Comprueba Pipecat, modelos de audio y la red WebRTC.'}, status_code=503)


@app.websocket('/v1/voice/ws')
async def voice_websocket(websocket: WebSocket):
    if not hmac.compare_digest(websocket.headers.get('authorization', ''), 'Bearer '+TOKEN):
        await websocket.close(code=1008)
        return
    from voice import run_websocket, SESSIONS
    if os.environ.get('VOICE_ENABLED') != '1' or SESSIONS:
        await websocket.close(code=1013)
        return
    await websocket.accept()
    task = asyncio.current_task()
    SESSIONS.add(task)
    try:
        await run_websocket(websocket)
    finally:
        SESSIONS.discard(task)
