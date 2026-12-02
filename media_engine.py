"""Private media adapter. Only fixed workflows are accepted; never client code."""
import asyncio
import glob
import json
import os
import re
import secrets
import signal
import shutil
import subprocess
import sys
import time
from pathlib import Path

import requests
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

ROOT = Path('/kaggle/working')
PROFILE = os.environ.get('JARVIS_PROFILE', 'image')
COMFY = 'http://127.0.0.1:8188'
jobs = {}
tasks = set()
lock = asyncio.Lock()
app = FastAPI()
VIDEO_PRESETS = {
    'standard': {'width': 1280, 'height': 704, 'frames': 49, 'steps': 20},
}


def stage_video_checkpoint(source, target_dir=Path('/kaggle/temp/jarvis-wan-cache')):
    """Read a large network-mounted checkpoint sequentially before mmap loading."""
    source = Path(source)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir/source.name
    size = source.stat().st_size
    if target.is_file() and target.stat().st_size == size:
        return target
    if shutil.disk_usage(target_dir).free < size + 1024**3:
        raise RuntimeError('Falta espacio temporal para preparar el codificador Wan')
    pending = target.with_suffix(target.suffix + '.partial')
    copied, last = 0, -1
    try:
        with source.open('rb') as reader, pending.open('wb') as writer:
            while chunk := reader.read(64*1024**2):
                writer.write(chunk)
                copied += len(chunk)
                part = copied//(512*1024**2)
                if part != last:
                    print(f'JARVIS lectura codificador: {copied}/{size} bytes', flush=True)
                    last = part
        if copied != size:
            raise RuntimeError('Lectura incompleta del codificador Wan')
        pending.replace(target)
    finally:
        pending.unlink(missing_ok=True)
    return target


@app.middleware('http')
async def authorize(request: Request, call_next):
    import hmac
    key = os.environ.get('JARVIS_ACCESS_KEY', '')
    if not key or not hmac.compare_digest(request.headers.get('authorization', ''), 'Bearer ' + key):
        return JSONResponse({'detail': 'Acceso no autorizado'}, status_code=401)
    response = await call_next(request)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


def find_file(pattern):
    matches = sorted(glob.glob('/kaggle/input/**/' + pattern, recursive=True))
    if not matches:
        raise RuntimeError('Falta un componente del dataset: ' + pattern)
    return Path(matches[0])


def flux_workflow(prompt, seed, size):
    def node(kind, **inputs):
        return {'class_type': kind, 'inputs': inputs}
    return {
        '1': node('UnetLoaderGGUF', unet_name='flux1-schnell-Q4_K_S.gguf'),
        '2': node('DualCLIPLoader', clip_name1='clip_l.safetensors', clip_name2='t5xxl_fp16.safetensors', type='flux', device='default'),
        '3': node('VAELoader', vae_name='ae.safetensors'),
        '4': node('CLIPTextEncode', text=prompt, clip=['2', 0]),
        '5': node('ConditioningZeroOut', conditioning=['4', 0]),
        '6': node('EmptySD3LatentImage', width=size, height=size, batch_size=1),
        '7': node('KSampler', model=['1', 0], positive=['4', 0], negative=['5', 0], latent_image=['6', 0], seed=seed, steps=4, cfg=1.0, sampler_name='euler', scheduler='simple', denoise=1.0),
        '8': node('VAEDecode', samples=['7', 0], vae=['3', 0]),
        '9': node('SaveImage', images=['8', 0], filename_prefix='jarvis'),
    }


def generate_image(job):
    job['_logOffset'] = (ROOT / 'comfy.log').stat().st_size
    job['stage'] = 'Cargando codificadores de texto'
    response = requests.post(COMFY + '/prompt', json={'prompt': flux_workflow(job['prompt'], job['seed'], job['size'])}, timeout=30)
    response.raise_for_status()
    result = response.json()
    if result.get('node_errors') or not result.get('prompt_id'):
        raise RuntimeError('El motor rechazó el flujo FLUX. Revisa los registros de Kaggle.')
    prompt_id = result['prompt_id']
    deadline = time.monotonic() + 1200
    trace_at = time.monotonic() + 90
    traced = False
    while time.monotonic() < deadline:
        update_flux_progress(job)
        if not traced and time.monotonic() > trace_at:
            # The bootstrap registers this signal in ComfyUI. It records Python
            # stack frames only, without returning logs or prompts to the client.
            pid = os.environ.get('JARVIS_COMFY_PID')
            if pid:
                os.kill(int(pid), signal.SIGUSR1)
            traced = True
        response = requests.get(COMFY + '/history/' + prompt_id, timeout=20)
        response.raise_for_status()
        record = response.json().get(prompt_id)
        if record:
            if record.get('status', {}).get('status_str') == 'error':
                details = record.get('status', {}).get('messages', [])
                error_type = next((data.get('exception_type', '') for kind, data in details if kind == 'execution_error'), '')
                raise RuntimeError('FLUX no pudo generar (' + error_type[:80] + '). Revisa memoria disponible y comfy.log.')
            images = record.get('outputs', {}).get('9', {}).get('images', [])
            if images:
                image = images[0]
                response = requests.get(COMFY + '/view', params=image, timeout=60)
                response.raise_for_status()
                target = ROOT / ('jarvis-' + job['id'] + '.png')
                target.write_bytes(response.content)
                return target
            if record.get('status', {}).get('completed'):
                raise RuntimeError('El motor terminó sin una imagen de salida.')
        time.sleep(2)
    requests.post(COMFY + '/interrupt', timeout=10)
    raise RuntimeError('La imagen superó el límite de 20 minutos.')


def update_flux_progress(job):
    try:
        log = ROOT / 'comfy.log'
        with log.open('rb') as source:
            source.seek(max(job.get('_logOffset', 0), log.stat().st_size - 16000))
            tail = source.read(16000).decode('utf8', errors='replace')
        # Return fixed labels, never log contents, filesystem paths or user prompts.
        steps = re.findall(r'(\d+)%[^\r\n]*?(\d+)/(\d+)\s*\[', tail)
        if steps:
            percent, step, total = map(int, steps[-1])
            job.update(progress=min(100, percent), stage=f'Generando: paso {step} de {total}')
        elif 'Requested to load Flux' in tail or 'model_type FLUX' in tail:
            job['stage'] = 'Cargando el modelo '+('LTX-2.5' if PROFILE == 'video_ltx' else 'Wan' if PROFILE == 'video' else 'FLUX')+' en GPU'
        elif 'Requested to load' in tail:
            job['stage'] = 'Preparando los modelos en GPU'
    except OSError:
        pass


async def run_job(job):
    async with lock:
        job['status'] = 'running'
        try:
            path = await asyncio.to_thread(generate_music if PROFILE == 'music' else generate_image if PROFILE == 'image' else generate_video, job)
            job.update(status='completed', path=str(path), progress=100, stage='Completado')
        except Exception as exc:
            job.update(status='error', error=str(exc)[:300])
        job.pop('prompt', None)


def public_job(job):
    return {k: v for k, v in job.items() if k not in ('path', 'prompt') and not k.startswith('_')}


@app.on_event('startup')
async def load_process_models():
    # The bootstrap and uvicorn are different processes. Load weights in the
    # serving process, never rely on globals created by the bootstrap.
    if PROFILE == 'music':
        await asyncio.to_thread(load_music)


@app.get('/health')
def health():
    if PROFILE == 'music' and globals().get('_music_model') is None:
        return JSONResponse({'detail':'MusicGen todavía no está cargado'},status_code=503)
    if PROFILE in ('image', 'video', 'video_ltx'):
        try:
            requests.get(COMFY + '/system_stats', timeout=10).raise_for_status()
        except requests.RequestException:
            return JSONResponse({'detail': 'El motor de imágenes no responde'}, status_code=503)
    return {'status': 'ok', 'models': ['musicgen-small' if PROFILE == 'music' else 'flux-schnell' if PROFILE == 'image' else ('ltx-2.5-distilled-q4-audio-video' if PROFILE == 'video_ltx' else 'wan22-ti2v-5b')], 'busy': any(j.get('status') in ('queued','running') for j in jobs.values())}


@app.post('/v1/media/jobs')
async def create_job(request: Request):
    raw = await request.body()
    if len(raw) > 20000:
        return JSONResponse({'detail': 'Petición demasiado grande'}, status_code=413)
    try:
        body = json.loads(raw)
        prompt = body['prompt'].strip()
        if not prompt or len(prompt) > (500 if PROFILE == 'music' else 4000):
            raise ValueError()
        duration = music_duration(body.get('duration',5)) if PROFILE == 'music' else None
        size = int(body.get('size', 512))
        if size not in (512, 768):
            raise ValueError()
        seed = int(body.get('seed', secrets.randbelow(2**32)))
        preset = body.get('preset', 'standard')
        if preset not in VIDEO_PRESETS:
            raise ValueError()
        if not 0 <= seed < 2**32:
            raise ValueError()
    except (ValueError, KeyError, TypeError, AttributeError):
        return JSONResponse({'detail': 'Descripción, tamaño o semilla inválidos'}, status_code=400)
    if any(j['status'] in ('queued', 'running') for j in jobs.values()):
        return JSONResponse({'detail': 'Ya hay una generación en curso'}, status_code=429)
    if len(jobs) >= 20:
        return JSONResponse({'detail': 'Límite de 20 generaciones por sesión. Descarga los resultados y reinicia la IA.'}, status_code=429)
    job = {'id': secrets.token_hex(16), 'kind': 'video' if PROFILE == 'video_ltx' else PROFILE, 'status': 'queued', 'prompt': prompt, 'seed': seed, 'size': size, 'createdAt': int(time.time()*1000)}
    if PROFILE == 'music':
        job.update(duration=duration,model='musicgen-small',audio=True)
    if PROFILE == 'video_ltx':
        job.update(preset=preset,width=640,height=384,frames=97,steps=11,fps=24,audio=True,model='ltx-2.5-distilled-q4-audio-video')
    if PROFILE == 'video':
        job.update(preset=preset,fps=24,audio=False, **VIDEO_PRESETS[preset])
    jobs[job['id']] = job
    task = asyncio.create_task(run_job(job))
    tasks.add(task)
    task.add_done_callback(tasks.discard)
    return JSONResponse(public_job(job), status_code=202)


@app.get('/v1/media/jobs/{job_id}')
def get_job(job_id: str):
    job = jobs.get(job_id)
    return public_job(job) if job else JSONResponse({'detail': 'Trabajo no disponible en esta sesión'}, status_code=404)


@app.get('/v1/media/jobs/{job_id}/result')
def result(job_id: str):
    job = jobs.get(job_id)
    if not job or job['status'] != 'completed':
        return JSONResponse({'detail': 'El resultado todavía no está disponible'}, status_code=404)
    return FileResponse(job['path'], media_type='audio/wav' if PROFILE == 'music' else 'image/png' if PROFILE == 'image' else 'video/mp4',
                        filename='jarvis-' + job_id + ('.wav' if PROFILE == 'music' else '.png' if PROFILE == 'image' else '.mp4'))


def convert_t5():
    """Convert one tensor at a time on GPU; keep the original dataset read-only."""
    import torch
    from safetensors import safe_open
    from safetensors.torch import save_file
    torch.set_num_threads(4)
    cache = Path('/kaggle/temp/jarvis-flux-cache')
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / 't5xxl_fp16.safetensors'
    if target.is_file():
        return
    converted = {}
    with safe_open(str(find_file('t5xxl_fp8_e4m3fn.safetensors')), framework='pt', device='cpu') as source:
        keys = list(source.keys())
        for i, key in enumerate(keys):
            weight = source.get_tensor(key)
            if weight.is_floating_point():
                weight = weight.to('cuda').to(torch.float16).to('cpu')
            converted[key] = weight.contiguous()
            if i % 25 == 0 or i == len(keys) - 1:
                print(f'Preparando T5: {i + 1}/{len(keys)} tensores', flush=True)
    save_file(converted, str(target))
    print('T5 FP16 comprobado y preparado en caché temporal.', flush=True)


def prepare(command, processes, check_stop, report=None):
    """Called by the bootstrap; all third-party engines listen on loopback only."""
    report = report or (lambda text: None)
    if PROFILE == 'music':
        report('Preparando MusicGen Small: librerías y checkpoint local')
        command([sys.executable,'-m','pip','install','-q','transformers==4.46.3','sentencepiece==0.2.1','soundfile==0.13.1'])
        check_stop()
        report('Cargando MusicGen Small; no se descargan pesos adicionales')
        music_checkpoint()
        return ['musicgen-small']
    if PROFILE == 'image':
        report('Imágenes: obteniendo componentes (etapa 1 de 5)')
        comfy = ROOT / 'ComfyUI'
        command(['git', 'clone', 'https://github.com/comfyanonymous/ComfyUI.git', str(comfy)])
        command(['git', '-C', str(comfy), 'checkout', '7cebca52227c63b4180ceed448cbd7ad22903b6d'])
        command(['git', 'clone', 'https://github.com/city96/ComfyUI-GGUF.git', str(comfy / 'custom_nodes/ComfyUI-GGUF')])
        command(['git', '-C', str(comfy / 'custom_nodes/ComfyUI-GGUF'), 'checkout', '6ea2651e7df66d7585f6ffee804b20e92fb38b8a'])
        report('Imágenes: instalando dependencias (etapa 2 de 5)')
        command([sys.executable, '-m', 'pip', 'install', '-q', '-r', str(comfy / 'requirements.txt'), '-r', str(comfy / 'custom_nodes/ComfyUI-GGUF/requirements.txt')], timeout=900)
        report('Imágenes: comprobando ComfyUI antes de convertir pesos (etapa 2 de 5)')
        os.environ['OMP_NUM_THREADS'] = '4'
        os.environ['MKL_NUM_THREADS'] = '4'
        preflight = "import os,runpy; os.chdir('/kaggle/working/ComfyUI'); runpy.run_path('main.py',run_name='__main__')"
        command([sys.executable, '-c', preflight, '--quick-test-for-ci', '--disable-dynamic-vram', '--disable-pinned-memory', '--fp16-text-enc', '--disable-auto-launch', '--preview-method', 'none'], timeout=180)
        report('Imágenes: convirtiendo codificador T5 (etapa 3 de 5)')
        command([sys.executable, '-c', "import sys; sys.path.insert(0, '/kaggle/working'); from media_engine import convert_t5; convert_t5()"], timeout=600)
        for folder, name in [('unet', 'flux1-schnell-Q4_K_S.gguf'), ('text_encoders', 'clip_l.safetensors'), ('text_encoders', 't5xxl_fp16.safetensors'), ('vae', 'ae.safetensors')]:
            target = comfy / 'models' / folder / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.symlink_to(Path('/kaggle/temp/jarvis-flux-cache') / name if name == 't5xxl_fp16.safetensors' else find_file(name))
        report('Imágenes: iniciando ComfyUI (etapa 4 de 5)')
        log = open(ROOT / 'comfy.log', 'w')
        os.environ['OMP_NUM_THREADS'] = '4'
        os.environ['MKL_NUM_THREADS'] = '4'
        launch = "import faulthandler,signal,sys,runpy; faulthandler.register(signal.SIGUSR1, file=sys.stderr, all_threads=True); runpy.run_path('main.py',run_name='__main__')"
        processes.append(subprocess.Popen([sys.executable, '-c', launch, '--listen', '127.0.0.1', '--port', '8188', '--disable-dynamic-vram', '--disable-pinned-memory', '--fp16-text-enc', '--disable-auto-launch', '--preview-method', 'none'], cwd=comfy, stdout=log, stderr=subprocess.STDOUT, start_new_session=True))
        os.environ['JARVIS_COMFY_PID'] = str(processes[-1].pid)
        report('Imágenes: comprobando nodos (etapa 5 de 5)')
        for _ in range(180):
            check_stop()
            if processes[-1].poll() is not None:
                print((ROOT / 'comfy.log').read_text(errors='replace')[-6000:], flush=True)
                raise RuntimeError('ComfyUI no pudo iniciar. Consulta comfy.log')
            try:
                response = requests.get(COMFY + '/object_info', timeout=5)
                response.raise_for_status()
                info = response.json()
                required = {node['class_type'] for node in flux_workflow('test', 1, 512).values()}
                if not required.issubset(info):
                    raise RuntimeError('Faltan nodos de ComfyUI: ' + ', '.join(required - set(info)))
                return ['flux-schnell']
            except requests.RequestException:
                time.sleep(2)
        raise RuntimeError('ComfyUI no respondió durante el arranque')
    if PROFILE == 'video_ltx':
        return prepare_ltx(command, processes, check_stop, report)
    return prepare_wan_reference(command, processes, check_stop, report)

# API graph transcribed from Comfy-Org/workflow_templates at
# 67984637eefcd4825dcf5c134e39034785be1682/templates/video_wan2_2_5B_ti2v.json.
# Only the prompt, seed, output prefix and documented length control vary.
def wan_reference_workflow(prompt, seed, frames=49):
    def n(kind, **inputs): return {'class_type': kind, 'inputs': inputs}
    return {
        '37': n('UNETLoader', unet_name='wan2.2_ti2v_5B_fp16.safetensors', weight_dtype='default'),
        '38': n('CLIPLoader', clip_name='umt5_xxl_fp8_e4m3fn_scaled.safetensors', type='wan', device='default'),
        '39': n('VAELoader', vae_name='wan2.2_vae.safetensors'),
        '6': n('CLIPTextEncode', clip=['38', 0], text=prompt),
        '7': n('CLIPTextEncode', clip=['38', 0], text='色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，JPEG压缩残留，丑陋的，残缺的，多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，手指融合，静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走'),
        '48': n('ModelSamplingSD3', model=['37', 0], shift=8.0),
        '55': n('Wan22ImageToVideoLatent', vae=['39', 0], width=1280, height=704, length=frames, batch_size=1),
        '3': n('KSampler', model=['48', 0], positive=['6', 0], negative=['7', 0], latent_image=['55', 0], seed=seed, steps=20, cfg=5.0, sampler_name='uni_pc', scheduler='simple', denoise=1.0),
        '8': n('VAEDecode', samples=['3', 0], vae=['39', 0]),
        '57': n('CreateVideo', images=['8', 0], fps=24.0),
        '58': n('SaveVideo', video=['57', 0], filename_prefix='video/jarvis', format='auto', codec='auto'),
    }


def prepare_wan_reference(command, processes, check_stop, report):
    comfy = ROOT/'ComfyUI'
    command(['git', 'clone', 'https://github.com/Comfy-Org/ComfyUI.git', str(comfy)])
    command(['git', '-C', str(comfy), 'checkout', '7cebca52227c63b4180ceed448cbd7ad22903b6d'])
    report('Video: instalando ComfyUI nativo, sin parches de Wan')
    command([sys.executable, '-m', 'pip', 'install', '-q', '-r', str(comfy/'requirements.txt')], timeout=900)
    models = [
        ('diffusion_models','wan2.2_ti2v_5B_fp16.safetensors',9999658848,'456f901338bd9eadbded3828b819109a9b68e8a525ca5cf8d0049a69fcfeca1e'),
        ('text_encoders','umt5_xxl_fp8_e4m3fn_scaled.safetensors',6735906897,'c3355d30191f1f066b26d93fba017ae9809dce6c627dda5f6a66eaa651204f68'),
        ('vae','wan2.2_vae.safetensors',1409400960,'e40321bd36b9709991dae2530eb4ac303dd168276980d3e9bc4b6e2b75fed156'),
    ]
    cache = Path('/kaggle/temp/jarvis-wan-reference');cache.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(cache).free < sum(item[2] for item in models)+1024**3:
        raise RuntimeError('Falta espacio para los pesos de referencia Wan')
    import hashlib
    for index,(folder,name,size,digest) in enumerate(models):
        check_stop();report(f'Video: descargando componente oficial {index+1}/3')
        target=cache/name
        url='https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/ee6f4a40737a995bf5818954cfce6d59443b0f04/split_files/'+folder+'/'+name
        command(['curl','-fL','--retry','2','--connect-timeout','30',url,'-o',str(target)],timeout=900)
        if target.stat().st_size != size: raise RuntimeError('Tamaño incorrecto del componente oficial Wan')
        hasher=hashlib.sha256()
        with target.open('rb') as stream:
            while chunk:=stream.read(16*1024**2):check_stop();hasher.update(chunk)
        if hasher.hexdigest()!=digest:raise RuntimeError('SHA256 incorrecto del componente oficial Wan')
        destination=comfy/'models'/folder/name;destination.parent.mkdir(parents=True,exist_ok=True);destination.symlink_to(target)
        print(f'JARVIS componente oficial Wan verificado: {index+1}/3',flush=True)
    report('Video: iniciando flujo nativo ComfyUI con descarga de memoria a RAM')
    os.environ['OMP_NUM_THREADS']='4';os.environ['MKL_NUM_THREADS']='4'
    log=open(ROOT/'comfy.log','w')
    launch="import runpy; runpy.run_path('main.py',run_name='__main__')"
    processes.append(subprocess.Popen([sys.executable,'-c',launch,'--listen','127.0.0.1','--port','8188','--lowvram','--disable-auto-launch','--preview-method','none'],cwd=comfy,stdout=log,stderr=subprocess.STDOUT,start_new_session=True))
    for _ in range(180):
        check_stop()
        if processes[-1].poll() is not None:
            print((ROOT/'comfy.log').read_text(errors='replace')[-6000:],flush=True)
            raise RuntimeError('ComfyUI Wan terminó antes de iniciar')
        try:
            r=requests.get(COMFY+'/object_info',timeout=5);r.raise_for_status();info=r.json()
            required={n['class_type'] for n in wan_reference_workflow('test',1).values()}
            if not required.issubset(info):raise RuntimeError('Faltan nodos oficiales Wan: '+', '.join(required-set(info)))
            return ['wan22-ti2v-5b-comfy-reference']
        except requests.RequestException:time.sleep(2)
    raise RuntimeError('ComfyUI Wan no respondió')


def generate_video(job):
    ltx=PROFILE == 'video_ltx'
    graph=ltx_workflow(job['prompt'],job['seed']) if ltx else wan_reference_workflow(job['prompt'],job['seed'],49)
    if not ltx:job.update(width=1280,height=704,frames=49,steps=20,reference='Comfy-Org workflow 67984637',stage='Flujo oficial: cargando modelos y codificando texto')
    job['_logOffset']=(ROOT/'comfy.log').stat().st_size
    r=requests.post(COMFY+'/prompt',json={'prompt':graph},timeout=30);r.raise_for_status();submitted=r.json()
    if submitted.get('node_errors') or not submitted.get('prompt_id'):
        print('JARVIS nodos rechazados:',json.dumps(submitted.get('node_errors',{}))[:4000],flush=True)
        raise RuntimeError('ComfyUI rechazó el flujo de video antes de generar')
    prompt_id=submitted['prompt_id'];deadline=time.monotonic()+1500
    while time.monotonic()<deadline:
        update_flux_progress(job)
        r=requests.get(COMFY+'/history/'+prompt_id,timeout=20);r.raise_for_status();record=r.json().get(prompt_id)
        if record:
            if record.get('status',{}).get('status_str')=='error':
                kind=next((data.get('exception_type','') for event,data in record.get('status',{}).get('messages',[]) if event=='execution_error'),'')
                raise RuntimeError('El flujo de video falló ('+kind[:80]+'). Consulta comfy.log')
            output=record.get('outputs',{}).get('75' if ltx else '58',{})
            for item in output.get('images',[])+output.get('videos',[]):
                if str(item.get('filename','')).endswith('.mp4'):
                    r=requests.get(COMFY+'/view',params={k:item[k] for k in ['filename','subfolder','type'] if k in item},timeout=90);r.raise_for_status()
                    target=ROOT/('jarvis-'+job['id']+'.mp4');target.write_bytes(r.content);return target
            if record.get('status',{}).get('completed'):raise RuntimeError('El flujo oficial terminó sin MP4')
        time.sleep(2)
    requests.post(COMFY+'/interrupt',timeout=10)
    raise RuntimeError('El flujo de video superó 25 minutos')
