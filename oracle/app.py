from delivery_status import delivery_failure
"""Authenticated Oracle control plane; model requests stay behind the Worker.

No uploaded SSH keys, arbitrary shell endpoints or Docker socket HTTP proxy.
"""
import asyncio
import contextlib
import difflib
import shutil
import hmac
import hashlib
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
    limit = 8000000 if request.url.path == '/v1/documents/extract' else 100000
    if int(request.headers.get('content-length', '0') or 0) > limit:
        return JSONResponse({'detail': 'Petición demasiado grande'}, status_code=413)
    response = await next_handler(request)
    response.headers['Cache-Control'] = 'no-store'
    return response


async def body(request):
    raw = await request.body()
    if len(raw) > 100000:
        raise ValueError('Petición demasiado grande')
    return json.loads(raw)


@app.post('/v1/research/search')
async def research_search(request: Request):
    from web_search import search
    try:
        data=await body(request)
        if not isinstance(data,dict):raise ValueError('Consulta inválida')
        return await search(data.get('query'),data['brand']) if data.get('brand') else await search(data.get('query'))
    except (ValueError,TypeError):
        return JSONResponse({'detail':'Búsqueda inválida: usa de 2 a 300 caracteres.'},status_code=400)
    except Exception:
        return JSONResponse({'detail':'El buscador no pudo completar la consulta. No se inventaron resultados.'},status_code=503)


@app.post('/v1/documents/extract')
async def document_extract(request: Request):
    kinds = {'application/pdf': 'pdf',
             'application/vnd.openxmlformats-officedocument.wordprocessingml.document': 'docx',
             'application/vnd.openxmlformats-officedocument.presentationml.presentation': 'pptx'}
    kind = kinds.get(request.headers.get('content-type', '').split(';')[0])
    raw = await request.body()
    if not kind or not raw or len(raw) > 8000000:
        return JSONResponse({'detail': 'Formato o tamaño de documento inválido'}, status_code=400)
    def extract():
        result = subprocess.run([sys.executable, str(Path(__file__).with_name('document_reader.py')), kind],
                                input=raw, capture_output=True, timeout=30)
        if result.returncode != 0:
            raise ValueError('Documento ilegible, protegido o sin texto extraíble. Los escaneos necesitan OCR.')
        return json.loads(result.stdout)
    try:
        return await asyncio.to_thread(extract)
    except (ValueError, subprocess.TimeoutExpired):
        return JSONResponse({'detail': 'No se pudo extraer el texto del documento dentro de los límites permitidos.'}, status_code=400)


@app.get('/health')
async def health():
    versions = await asyncio.to_thread(installed_versions)
    return {'status': 'ok', 'versions': versions, 'modelConfigured': bool(os.environ.get('JARVIS_LLM_BASE_URL')),
            'voiceEnabled': os.environ.get('VOICE_ENABLED') == '1',
            'codingEnabled': os.environ.get('CODING_ENABLED') == '1',
            'activeVoiceSessions': sum(not task.done() for task in getattr(sys.modules.get('voice'), 'SESSIONS', [])),
            'activeTasks': sum(not task.done() for task in ACTIVE.values())}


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


def task_timeout_seconds(job):
    return 1800 if job.get('kind') == 'coding' and job.get('model') == 'qwen-coder-eval-27b:latest' else 900


@app.get('/v1/tasks')
async def tasks():
    return {'tasks': all_jobs()}


@app.post('/v1/tasks')
async def create(request: Request):
    try:
        b = await body(request)
        kind, prompt = b.get('kind'), b.get('prompt')
        model = b.get('model', 'auto')
        if model not in ('auto', 'hermes-agent:latest', 'qwen-coder:latest', 'qwen-coder-eval:latest', 'qwen-coder-eval-27b:latest', 'qwen-chat:latest'):
            raise ValueError('Modelo no permitido')
        if kind == 'browser' and model not in ('auto', 'hermes-agent:latest', 'qwen-coder-eval-27b:latest'):
            raise ValueError('Modelo de navegador no permitido')
        selected_model = ({'coding': 'qwen-coder:latest', 'browser': 'qwen-coder-eval-27b:latest'}.get(kind, 'qwen-chat:latest')) if model == 'auto' else model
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
        base_id = b.get('baseTask')
        if base_id:
            previous = load(str(base_id))
            if not previous or previous['kind'] != 'coding' or previous['status'] in ('running', 'queued') or kind != 'coding':
                raise ValueError('Proyecto no disponible para continuar')
            source = ROOT/'workspaces'/previous['id']
            target = ROOT/'workspaces'/job['id']
            target.mkdir(parents=True, exist_ok=True)
            for file in project_paths(source):
                dest = target/file.relative_to(source)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(file, dest)
            job['baseTask'] = previous['id']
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


def project_paths(root):
    files, total = [], 0
    if not root.is_dir():
        return files
    for folder, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = [d for d in dirs if d not in ('.git', 'node_modules', '.venv', '__pycache__', 'conversations') and not (Path(folder)/d).is_symlink()]
        for name in sorted(names):
            file = Path(folder)/name
            if file.is_symlink() or not file.is_file():
                continue
            size = file.stat().st_size
            if size > 2000000 or total+size > 20000000 or len(files) >= 1000:
                continue
            total += size
            files.append(file)
    return files


def project_snapshot(root):
    return {str(file.relative_to(root)): hashlib.sha256(file.read_bytes()).hexdigest()
            for file in project_paths(root) if file.name != 'JARVIS_CHECK_RESULTS.json'}


def project_delta(before, after):
    return {'added': len(after.keys()-before.keys()), 'deleted': len(before.keys()-after.keys()),
            'modified': sum(before[name] != after[name] for name in before.keys() & after.keys()),
            'scope': 'Hasta 1000 archivos y 20 MB; excluye dependencias y resultados internos.'}


def safe_project_file(job_id, name):
    root = ROOT/'workspaces'/job_id
    part = Path(name)
    if not name or part.is_absolute() or any(p in ('.', '..', '.git', 'node_modules', '.venv', 'conversations') for p in part.parts) or len(name) > 250:
        raise ValueError('Ruta no permitida')
    path = root/part
    current = root
    if root.is_symlink():
        raise ValueError('Proyecto no permitido')
    for piece in part.parts:
        current = current/piece
        if current.is_symlink():
            raise ValueError('No se permiten enlaces simbólicos')
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError('Ruta fuera del proyecto')
    return path


def editable_job(job_id):
    job = load(job_id)
    if not job or job['kind'] != 'coding':
        raise ValueError('Proyecto desconocido')
    return job


@app.get('/v1/tasks/{job_id}/files')
async def project_files(job_id: str):
    try:
        editable_job(job_id)
        root = ROOT/'workspaces'/job_id
        return {'files': [{'path': str(p.relative_to(root)), 'size': p.stat().st_size} for p in project_paths(root)]}
    except ValueError as e:
        return JSONResponse({'detail': str(e)}, status_code=400)


@app.get('/v1/tasks/{job_id}/file')
async def read_project_file(job_id: str, path: str):
    try:
        editable_job(job_id)
        file = safe_project_file(job_id, path)
        if not file.is_file() or file.stat().st_size > 80000:
            raise ValueError('Solo se pueden editar archivos de texto de hasta 80 KB')
        text = file.read_text(encoding='utf-8')
        if '\x00' in text:
            raise ValueError('Archivo binario')
        return {'path': path, 'text': text}
    except (ValueError, OSError) as e:
        return JSONResponse({'detail': str(e) if isinstance(e, ValueError) else 'No se pudo leer el archivo'}, status_code=400)


@app.put('/v1/tasks/{job_id}/file')
async def write_project_file(job_id: str, request: Request):
    try:
        job = editable_job(job_id)
        if job['status'] in ('queued', 'running'):
            return JSONResponse({'detail': 'Espera o cancela el agente antes de editar'}, status_code=409)
        b = await body(request)
        if not isinstance(b.get('text'), str) or len(b['text'].encode()) > 80000 or '\x00' in b['text']:
            raise ValueError('Texto demasiado grande o inválido')
        file = safe_project_file(job_id, b.get('path', ''))
        root = ROOT/'workspaces'/job_id
        snapshot = ROOT/'baselines'/job_id
        if not snapshot.exists():
            snapshot.mkdir(parents=True)
            for previous in project_paths(root):
                dest = snapshot/previous.relative_to(root)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(previous, dest)
        if len(project_paths(root)) >= 1000 or sum(p.stat().st_size for p in project_paths(root)) + len(b['text'].encode()) > 20000000:
            raise ValueError('Proyecto demasiado grande')
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(b['text'])
        job['artifact'] = await asyncio.to_thread(archive_workspace, job)
        save(job)
        return {'ok': True}
    except (ValueError, OSError, TypeError) as e:
        return JSONResponse({'detail': str(e) if isinstance(e, ValueError) else 'No se pudo guardar el archivo'}, status_code=400)


@app.get('/v1/tasks/{job_id}/changes')
async def project_changes(job_id: str):
    try:
        job = editable_job(job_id)
        root = ROOT/'workspaces'/job_id
        baseline = ROOT/'baselines'/job_id
        if not baseline.exists() and job.get('baseTask'):
            baseline = ROOT/'workspaces'/job['baseTask']
        result = []
        for file in project_paths(root):
            if file.stat().st_size > 80000:
                continue
            try:
                name = str(file.relative_to(root))
                old = baseline/name
                before = old.read_text() if old.is_file() and not old.is_symlink() and old.stat().st_size <= 80000 else ''
                after = file.read_text()
                if '\x00' in after or before == after:
                    continue
                patch = ''.join(difflib.unified_diff(before.splitlines(True), after.splitlines(True), fromfile='a/'+name, tofile='b/'+name))
                result.append({'path': name, 'diff': patch[:30000]})
                if len(result) >= 50:
                    break
            except (UnicodeError, OSError):
                continue
        return {'changes': result, 'note': 'Hasta 50 archivos de texto; compara con el estado previo a editar o con la tarea de origen.'}
    except ValueError as e:
        return JSONResponse({'detail': str(e)}, status_code=400)


@app.get('/v1/tasks/{job_id}/screen')
async def browser_screen(job_id: str):
    job = load(job_id)
    file = ROOT/'screens'/(job_id+'.jpg')
    if not job or job['kind'] != 'browser' or not file.is_file():
        return JSONResponse({'detail': 'Todavía no hay captura del navegador'}, status_code=404)
    return FileResponse(file, media_type='image/jpeg', headers={'Cache-Control': 'no-store'})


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
        dirs[:] = [d for d in dirs if d not in ('.git', 'node_modules', '.venv', '__pycache__', 'conversations') and not (Path(folder)/d).is_symlink()]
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
    baseline = None
    try:
        async with LIMIT:
            job.update(status='running', stage='Preparando ' + job['kind'], startedAt=int(time.time()*1000))
            save(job)
            if job['kind'] == 'coding':
                baseline = await asyncio.to_thread(project_snapshot, ROOT/'workspaces'/job['id'])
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
            async with asyncio.timeout(task_timeout_seconds(job)):
                while line := await process.stdout.readline():
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(event, dict):
                        continue
                    if event.get('type') == 'result':
                        if job.get('verification', {}).get('passed') is not False:
                            job['result'] = str(event.get('text', ''))[:60000]
                        if job['kind'] == 'browser' and job.get('visitedUrls'):
                            job['result'] += '\n\nPáginas abiertas registradas por JARVIS:\n' + '\n'.join(job['visitedUrls'])
                    elif event.get('type') == 'delivery_error':
                        label = delivery_failure(event.get('text'))
                        if label: job['deliveryError'] = label
                    elif event.get('type') == 'incomplete':
                        job['incomplete'] = True
                    elif event.get('type') == 'verification':
                        verification = json.loads(event.get('text', '{}'))
                        job['verification'] = verification
                        if verification.get('passed') is False:
                            job['result'] = 'Comprobaciones independientes NO aprobadas.\n' + '\n'.join(
                                'Comando: '+json.dumps(check.get('argv', []))+' · salida '+str(check.get('exitCode'))+'\n'+str(check.get('output', ''))[-12000:]
                                for check in verification.get('checks', [])[:4])
                    elif event.get('type') == 'browser_view':
                        try:
                            view = json.loads(event.get('text', '{}'))
                            job['browser'] = {'url': str(view.get('url', ''))[:2000], 'updatedAt': int(time.time()*1000)}
                            url = job['browser']['url']
                            visited = job.get('visitedUrls', [])
                            if url.startswith(('https://', 'http://')) and url not in visited:
                                job['visitedUrls'] = (visited + [url])[-20:]
                        except (ValueError, TypeError):
                            pass
                    elif event.get('type') == 'step':
                        job['stage'] = str(event.get('text', ''))[:500]
                        job['events'] = (job['events'] + [{'text': job['stage'], 'time': int(time.time()*1000)}])[-100:]
                    save(job)
                await process.wait()
            if process.returncode != 0 or job['result'] is None or job.get('verification', {}).get('passed') is False:
                raise RuntimeError('El agente no terminó correctamente; revisa el modelo y los servicios de Oracle.')
            if job['kind'] == 'coding':
                job['artifact'] = await asyncio.to_thread(archive_workspace, job)
            job.update(status='completed' if job['kind']=='plan' else 'review',
                       stage='Completada' if job['kind']=='plan' else 'Resultado del agente listo: verifica que cumple el objetivo.')
    except asyncio.CancelledError:
        job.update(status='cancelled', stage='Cancelada. Revisa las acciones ya realizadas.')
    except TimeoutError:
        job.update(status='error', stage='La tarea superó '+str(task_timeout_seconds(job)//60)+' minutos y se detuvo.')
    except Exception as error:
        if log:
            log.write(('ControllerError: '+type(error).__name__+': '+str(error)[:500]+'\n').encode())
        job.update(status='error', stage=('Comprobaciones no aprobadas. Revisa el informe; los archivos se conservaron.' if job.get('verification', {}).get('passed') is False else 'El navegador no verificó todo el objetivo. Revisa el resultado parcial.' if job.get('incomplete') else job.get('deliveryError') or 'El agente falló. Revisa el registro y el estado del motor.'))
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
        if baseline is not None:
            with contextlib.suppress(OSError):
                job['changesSummary'] = project_delta(baseline, await asyncio.to_thread(project_snapshot, ROOT/'workspaces'/job['id']))
                delta = job['changesSummary']
                job['result'] = (job.get('result') or '') + '\n\nCambios registrados por JARVIS: '+str(delta['added'])+' añadidos, '+str(delta['modified'])+' modificados, '+str(delta['deleted'])+' eliminados. '+delta['scope']
        if job['kind'] == 'coding' and not job.get('artifact'):
            try:
                job['artifact'] = await asyncio.to_thread(archive_workspace, job)
            except OSError:
                job['archiveError'] = True
                job['result'] = (job.get('result') or '') + '\nNo se pudo preparar el ZIP. Los archivos permanecen en el espacio de trabajo.'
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
