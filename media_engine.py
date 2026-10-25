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
    'draft': {'width': 320, 'height': 192, 'frames': 9, 'steps': 8},
    'standard': {'width': 640, 'height': 384, 'frames': 49, 'steps': 50},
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
            job['stage'] = 'Cargando el modelo FLUX en GPU'
        elif 'Requested to load' in tail:
            job['stage'] = 'Preparando los modelos en GPU'
    except OSError:
        pass


def generate_video(job):
    settings = VIDEO_PRESETS[job.get('preset', 'standard')]
    checkpoint = find_file('Wan2.2_VAE.pth').parent
    target = ROOT / ('jarvis-' + job['id'] + '.mp4')
    launch = "import sys,faulthandler; faulthandler.dump_traceback_later(120, repeat=True); sys.path.insert(0, '/kaggle/working'); from media_engine import configure_wan; configure_wan(); import runpy; runpy.run_path('generate.py', run_name='__main__')"
    args = [sys.executable, '-c', launch, '--task', 'ti2v-5B', '--size', str(settings['width'])+'*'+str(settings['height']),
            '--ckpt_dir', str(checkpoint), '--offload_model', 'True', '--convert_model_dtype',
            '--t5_cpu', '--frame_num', str(settings['frames']), '--sample_steps', str(settings['steps']),
            '--base_seed', str(job['seed']), '--prompt', job['prompt'], '--save_file', str(target)]
    with open(ROOT / 'video-generation.log', 'w') as log:
        job['stage'] = 'Cargando Wan y preparando la descripción'
        process = subprocess.Popen(args, cwd=ROOT / 'Wan2.2', stdout=log, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 1500
            while process.poll() is None and time.monotonic() < deadline:
                update_video_progress(job)
                time.sleep(2)
            if process.poll() is None:
                raise TimeoutError()
            code = process.returncode
        except TimeoutError:
            process.kill()
            process.wait()
            raise RuntimeError('El video superó el límite de 25 minutos.')
    if code or not target.is_file():
        raise RuntimeError('Wan no pudo generar en esta T4. Consulta video-generation.log; puede faltar memoria.')
    return target


def update_video_progress(job):
    try:
        path = ROOT / 'video-generation.log'
        with path.open('rb') as source:
            source.seek(max(0, path.stat().st_size - 12000))
            tail = source.read(12000).decode('utf8', errors='replace')
        steps = re.findall(r'(\d+)%[^\r\n]*?(\d+)/(\d+)\s*\[', tail)
        parts = re.findall(r'JARVIS cargando checkpoint: parte (\d+)/(\d+)', tail)
        if steps:
            percent, step, total = map(int, steps[-1])
            if total == 3:
                job.pop('progress', None)
                job['stage'] = f'Cargando los pesos de Wan: parte {step} de {total}'
            else:
                job.update(progress=min(99, percent), stage=f'Video: paso {step} de {total}')
        elif parts:
            part, total = parts[-1]
            job['stage'] = f'Cargando los pesos de Wan: parte {part} de {total}'
        elif 'JARVIS lectura codificador:' in tail:
            counters = re.findall(r'JARVIS lectura codificador: (\d+)/(\d+) bytes', tail)
            done, total = map(int, counters[-1])
            job['stage'] = f'Preparando codificador: {done//1024**2}/{total//1024**2} MB leídos'
        elif 'Creating WanModel' in tail:
            job['stage'] = 'Cargando los pesos de Wan'
        elif 'Generating video' in tail:
            job['stage'] = 'Preparando los fotogramas'
    except OSError:
        pass


def t4_attention(q, k, v, q_lens=None, k_lens=None, dropout_p=0.,
                 softmax_scale=None, q_scale=None, causal=False,
                 window_size=(-1, -1), **unused):
    """Exact SDPA attention in bounded query blocks; no FlashAttention dependency."""
    import torch
    import torch.nn.functional as functional
    if window_size != (-1, -1) or causal:
        raise ValueError('Este adaptador Wan acepta únicamente atención global no causal')
    out_dtype = q.dtype
    dtype = torch.float16 if q.device.type == 'cuda' else torch.float32
    query = q.to(dtype).transpose(1, 2)
    key = k.to(dtype).transpose(1, 2)
    value = v.to(dtype).transpose(1, 2)
    if q_scale is not None:
        query = query * q_scale
    mask = None
    if k_lens is not None:
        mask = torch.arange(k.shape[1], device=k.device)[None, :] < k_lens.to(k.device)[:, None]
        mask = mask[:, None, None, :]
    output = torch.empty((q.shape[0], q.shape[2], q.shape[1], v.shape[-1]), device=q.device, dtype=dtype)
    for start in range(0, q.shape[1], 128):
        output[:, :, start:start+128] = functional.scaled_dot_product_attention(
            query[:, :, start:start+128], key, value, attn_mask=mask,
            dropout_p=dropout_p, is_causal=False, scale=softmax_scale)
    output = output.transpose(1, 2)
    if q_lens is not None:
        valid = torch.arange(q.shape[1], device=q.device)[None, :] < q_lens.to(q.device)[:, None]
        output = output * valid[:, :, None, None]
    return output.to(out_dtype)


def configure_wan():
    import torch
    import types
    # Installed FlashAttention wheels can target newer GPUs than Kaggle's T4.
    sys.modules['flash_attn'] = None
    sys.modules['flash_attn_interface'] = None
    sys.path.insert(0, str(ROOT / 'Wan2.2'))
    # Upstream's package initializer imports unrelated speech/avatar modes and
    # their optional video readers. Load only the selected TI2V implementation.
    package = types.ModuleType('wan')
    package.__path__ = [str(ROOT / 'Wan2.2/wan')]
    sys.modules['wan'] = package
    from wan.textimage2video import WanTI2V
    package.WanTI2V = WanTI2V
    import wan.modules.model as model_module
    import wan.modules.t5 as t5_module
    from wan.configs import WAN_CONFIGS, SIZE_CONFIGS, SUPPORTED_SIZES, MAX_AREA_CONFIGS
    model_module.flash_attention = t4_attention
    torch.set_num_threads(4)
    WAN_CONFIGS['ti2v-5B'].param_dtype = torch.float16
    if torch.cuda.device_count() >= 2:
        def load_t5(self, text_len, dtype=None, device=None, checkpoint_path=None, tokenizer_path=None, shard_fn=None):
            from accelerate import init_empty_weights
            from wan.modules.tokenizers import HuggingfaceTokenizer
            self.text_len, self.dtype = text_len, torch.float16
            self.device = torch.device('cuda:1')
            self.checkpoint_path, self.tokenizer_path = checkpoint_path, tokenizer_path
            print('JARVIS cargando codificador en la segunda T4.', flush=True)
            checkpoint_path = stage_video_checkpoint(checkpoint_path)
            print('JARVIS creando estructura del codificador en meta.', flush=True)
            with init_empty_weights():
                model = t5_module.umt5_xxl(encoder_only=True, return_tokenizer=False, dtype=torch.float16, device='meta').eval().requires_grad_(False)
            print('JARVIS leyendo índice local del codificador.', flush=True)
            weights = torch.load(checkpoint_path, map_location='cpu', mmap=True, weights_only=True)
            converted = {}
            for number, (key, value) in enumerate(weights.items()):
                converted[key] = value.to(device=self.device, dtype=torch.float16)
                if number % 100 == 0:
                    print(f'JARVIS codificador: {number+1}/{len(weights)} tensores', flush=True)
            model.load_state_dict(converted, assign=True)
            self.model = model
            self.tokenizer = HuggingfaceTokenizer(name=tokenizer_path, seq_len=text_len, clean='whitespace')
            print('JARVIS codificador listo en la segunda T4.', flush=True)
        original_encode = t5_module.T5EncoderModel.__call__
        def encode_t5(self, texts, device):
            print('JARVIS codificando descripción en GPU.', flush=True)
            with torch.no_grad():
                result = original_encode(self, texts, self.device)
            if not all(torch.isfinite(item).all() for item in result):
                raise RuntimeError('El codificador de Wan produjo valores no finitos en FP16')
            return [item.to(device) for item in result]
        t5_module.T5EncoderModel.__init__ = load_t5
        t5_module.T5EncoderModel.__call__ = encode_t5
    SIZE_CONFIGS['640*384'] = (640, 384)
    MAX_AREA_CONFIGS['640*384'] = 640 * 384
    SUPPORTED_SIZES['ti2v-5B'] = (*SUPPORTED_SIZES['ti2v-5B'], '640*384')
    SIZE_CONFIGS['320*192'] = (320, 192)
    MAX_AREA_CONFIGS['320*192'] = 320 * 192
    SUPPORTED_SIZES['ti2v-5B'] = (*SUPPORTED_SIZES['ti2v-5B'], '320*192')
    def load_model(cls, *args, **kwargs):
        from accelerate import init_empty_weights
        from safetensors import safe_open
        checkpoint = Path(args[0])
        config = cls.load_config(str(checkpoint))
        with init_empty_weights():
            model = cls.from_config(config)
        files = sorted(checkpoint.glob('diffusion_pytorch_model-*.safetensors'))
        if not files:
            raise RuntimeError('No se encontraron las partes del checkpoint Wan')
        # Diffusers' general loader stalls converting the mmap-backed BF16
        # checkpoint on this image. Convert bounded tensors on GPU explicitly.
        for index, path in enumerate(files):
            print(f'JARVIS cargando checkpoint: parte {index+1}/{len(files)}', flush=True)
            with safe_open(str(path), framework='pt', device='cuda:0') as source:
                state = {}
                keys = list(source.keys())
                for number, key in enumerate(keys):
                    weight = source.get_tensor(key)
                    state[key] = weight.to(torch.float16).cpu() if weight.is_floating_point() else weight.cpu()
                    if number % 100 == 0:
                        print(f'JARVIS tensores: {number+1}/{len(keys)}', flush=True)
                model.load_state_dict(state, strict=False, assign=True)
            del state
        if any(parameter.is_meta for parameter in model.parameters()):
            raise RuntimeError('El checkpoint Wan no contiene todos los pesos del modelo')
        torch.cuda.empty_cache()
        print('JARVIS checkpoint Wan cargado en FP16.', flush=True)
        return model
    model_module.WanModel.from_pretrained = classmethod(load_model)
    original_forward = model_module.WanModel.forward
    def finite_forward(self, *args, **kwargs):
        output = original_forward(self, *args, **kwargs)
        if not all(torch.isfinite(tensor).all() for tensor in output):
            raise RuntimeError('Wan produjo valores no finitos; la precisión actual no es válida en esta GPU')
        return output
    model_module.WanModel.forward = finite_forward

    # Verify chunk boundaries and padding before loading the large checkpoints.
    q, k, v = [torch.randn(2, n, 2, 16) for n in (260, 11, 11)]
    lengths = torch.tensor([11, 7])
    mask = (torch.arange(11)[None, :] < lengths[:, None])[:, None, None, :]
    expected = torch.nn.functional.scaled_dot_product_attention(q.transpose(1, 2), k.transpose(1, 2), v.transpose(1, 2), attn_mask=mask).transpose(1, 2)
    torch.testing.assert_close(t4_attention(q, k, v, k_lens=lengths), expected, rtol=1e-4, atol=1e-5)
    print('JARVIS Wan: atención por bloques comprobada; FP16 y 640x384 preparados.', flush=True)


async def run_job(job):
    async with lock:
        job['status'] = 'running'
        try:
            path = await asyncio.to_thread(generate_image if PROFILE == 'image' else generate_video, job)
            job.update(status='completed', path=str(path), progress=100, stage='Completado')
        except Exception as exc:
            job.update(status='error', error=str(exc)[:300])
        job.pop('prompt', None)


def public_job(job):
    return {k: v for k, v in job.items() if k not in ('path', 'prompt') and not k.startswith('_')}


@app.get('/health')
def health():
    if PROFILE == 'image':
        try:
            requests.get(COMFY + '/system_stats', timeout=10).raise_for_status()
        except requests.RequestException:
            return JSONResponse({'detail': 'El motor de imágenes no responde'}, status_code=503)
    return {'status': 'ok', 'models': ['flux-schnell' if PROFILE == 'image' else 'wan22-ti2v-5b'], 'busy': any(j.get('status') in ('queued','running') for j in jobs.values())}


@app.post('/v1/media/jobs')
async def create_job(request: Request):
    raw = await request.body()
    if len(raw) > 20000:
        return JSONResponse({'detail': 'Petición demasiado grande'}, status_code=413)
    try:
        body = json.loads(raw)
        prompt = body['prompt'].strip()
        if not prompt or len(prompt) > 4000:
            raise ValueError()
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
    job = {'id': secrets.token_hex(16), 'kind': PROFILE, 'status': 'queued', 'prompt': prompt, 'seed': seed, 'size': size, 'createdAt': int(time.time()*1000)}
    if PROFILE == 'video':
        job.update(preset=preset, **VIDEO_PRESETS[preset])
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
    return FileResponse(job['path'], media_type='image/png' if PROFILE == 'image' else 'video/mp4',
                        filename='jarvis-' + job_id + ('.png' if PROFILE == 'image' else '.mp4'))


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
    report('Video: obteniendo componentes de Wan (etapa 1 de 3)')
    wan = ROOT / 'Wan2.2'
    find_file('Wan2.2_VAE.pth')
    command(['git', 'clone', 'https://github.com/Wan-Video/Wan2.2.git', str(wan)])
    command(['git', '-C', str(wan), 'checkout', '1ea34ff48f87168174e12956e200b1d908b1c5ff'])
    # FlashAttention is optional; the native PyTorch attention path works on T4.
    requirements = (wan / 'requirements.txt').read_text().splitlines()
    filtered = ROOT / 'wan-requirements.txt'
    requirements = [line for line in requirements if not line.strip().startswith('flash_attn')]
    # Kaggle's current Python 3.13 image cannot install NumPy 1.x wheels.
    if sys.version_info >= (3, 13):
        requirements = ['numpy>=2.1' if line.strip().startswith('numpy') else line for line in requirements]
    filtered.write_text('\n'.join(requirements))
    report('Video: instalando dependencias (etapa 2 de 3)')
    command([sys.executable, '-m', 'pip', 'install', '-q', '-r', str(filtered)], timeout=900)
    report('Video: comprobando el adaptador de Wan (etapa 3 de 3)')
    command([sys.executable, '-c', "import sys; sys.path.insert(0, '/kaggle/working'); from media_engine import configure_wan; configure_wan()"], timeout=180)
    return ['wan22-ti2v-5b']
