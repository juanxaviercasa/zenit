"""Interfaz y API en el mismo servidor: la URL de Cloudflare se resuelve sola."""
import asyncio
import hmac
import os
import re
import tempfile
import time
from pathlib import Path

import requests
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

ACCESS_KEY = os.environ.get('JARVIS_ACCESS_KEY', '')
if not ACCESS_KEY:
    raise RuntimeError('Falta JARVIS_ACCESS_KEY; se impide publicar una API sin protección.')
OLLAMA_URL = os.environ.get('OLLAMA_URL', 'http://127.0.0.1:11434')
HTML_PATH = Path(__file__).with_name('index.html')
app = FastAPI(title='JARVIS Chat')
generation_lock = asyncio.Lock()
transcription_lock = asyncio.Lock()
whisper_model = None


@app.middleware('http')
async def authorize(request: Request, call_next):
    if request.url.path not in ('/', '/app', '/favicon.ico'):
        expected = 'Bearer ' + ACCESS_KEY
        if not hmac.compare_digest(request.headers.get('authorization', ''), expected):
            return JSONResponse({'detail': 'Acceso no autorizado'}, status_code=401)
    response = await call_next(request)
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Content-Security-Policy'] = (
        "default-src 'self'; script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline'; connect-src 'self'; "
        "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"
    )
    return response


@app.get('/')
@app.get('/app')
def interface():
    return FileResponse(HTML_PATH, media_type='text/html')


def available_models():
    response = requests.get(OLLAMA_URL + '/api/tags', timeout=10)
    response.raise_for_status()
    return [m['name'] for m in response.json().get('models', [])]


@app.get('/health')
def health():
    try:
        return {'status': 'ok', 'models': available_models()}
    except requests.RequestException:
        return JSONResponse({'detail': 'Ollama no está disponible'}, status_code=503)


@app.get('/v1/models')
def list_models():
    try:
        names = available_models()
    except requests.RequestException:
        return JSONResponse({'detail': 'No se puede conectar con Ollama'}, status_code=503)
    if not names:
        return JSONResponse({'detail': 'Ollama sigue preparando los modelos'}, status_code=503)
    names = ['jarvis-auto-router'] + names
    return {'object': 'list', 'data': [{'id': n, 'object': 'model'} for n in names]}


def select_model(prompt, requested, names):
    if requested not in ('auto', 'jarvis-auto-router'):
        for name in names:
            if requested == name or requested == name.split(':')[0]:
                return name
        raise ValueError('El modelo solicitado no está cargado en esta sesión')
    preferred = []
    if re.search(r'program|código|codigo|python|javascript|typescript|script|debug|error|refactor|\bapi\b|\bsql\b', prompt, re.I):
        preferred.append('qwen-coder')
    if re.search(r'razon|matem|paso a paso|analiza|cálculo|calculo|deducci', prompt, re.I):
        preferred.append('deepseek-r1')
    preferred += ['hermes-agent', 'qwen-coder', 'deepseek-r1']
    for prefix in preferred:
        for name in names:
            if name.split(':')[0] == prefix:
                return name
    return names[0]


def generate(body):
    names = available_models()
    if not names:
        raise ValueError('No hay modelos cargados')
    messages = body['messages']
    prompt = next(m['content'] for m in reversed(messages) if m['role'] == 'user')
    model = select_model(prompt, body.get('model', 'jarvis-auto-router'), names)
    response = requests.post(OLLAMA_URL + '/api/chat', json={
        'model': model, 'messages': messages, 'stream': False, 'keep_alive': '5m',
        'options': {'temperature': 0.2 if 'coder' in model else 0.7},
    }, timeout=(10, 110))
    response.raise_for_status()
    data = response.json()
    if data.get('error'):
        raise ValueError(str(data['error']))
    content = data.get('message', {}).get('content', '')
    if not content:
        raise ValueError('El modelo no devolvió contenido')
    return {'id': 'chatcmpl-' + str(time.time_ns()), 'object': 'chat.completion',
            'created': int(time.time()), 'model': model,
            'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': content},
                         'finish_reason': 'stop'}]}


@app.post('/v1/chat/completions')
async def chat(request: Request):
    if generation_lock.locked():
        return JSONResponse({'detail': 'Hay una generación en curso. Inténtalo al terminar.'}, status_code=429)
    try:
        raw = await request.body()
        if len(raw) > 1_000_000:
            return JSONResponse({'detail': 'La conversación es demasiado grande'}, status_code=413)
        import json
        body = json.loads(raw)
        if not isinstance(body, dict):
            raise ValueError('La petición debe ser un objeto JSON')
        if body.get('stream'):
            raise ValueError('Este túnel usa respuestas completas; envía stream=false')
        messages = body.get('messages')
        if not isinstance(messages, list) or not messages or len(messages) > 200:
            raise ValueError('Envía entre 1 y 200 mensajes')
        for message in messages:
            if (not isinstance(message, dict) or message.get('role') not in ('user', 'assistant', 'system')
                    or not isinstance(message.get('content'), str)):
                raise ValueError('Este servidor acepta mensajes de texto con rol user, assistant o system')
        if not any(m['role'] == 'user' for m in messages):
            raise ValueError('Falta un mensaje del usuario')
        async with generation_lock:
            return await asyncio.to_thread(generate, body)
    except ValueError as exc:
        return JSONResponse({'detail': str(exc)}, status_code=400)
    except requests.Timeout:
        return JSONResponse({'detail': 'El modelo agotó el tiempo de respuesta. Reduce la conversación o usa un modelo menor.'}, status_code=504)
    except requests.RequestException:
        return JSONResponse({'detail': 'Ollama no pudo completar la generación. Revisa el registro del notebook.'}, status_code=502)


def transcribe_audio(path):
    global whisper_model
    if whisper_model is None:
        from faster_whisper import WhisperModel
        # CTranslate2's CUDA runtime can terminate the whole router on mismatched
        # notebook drivers. CPU int8 is slower but keeps chat and transcription stable.
        whisper_model = WhisperModel('base', device='cpu', compute_type='int8')
    segments, _ = whisper_model.transcribe(path, language='es', vad_filter=True,
                                           beam_size=5, condition_on_previous_text=False)
    return ' '.join(segment.text.strip() for segment in segments if segment.text.strip()).strip()


@app.post('/v1/audio/transcriptions')
async def audio_transcription(request: Request):
    if transcription_lock.locked():
        return JSONResponse({'detail': 'Ya hay una transcripción en curso.'}, status_code=429)
    content_type = request.headers.get('content-type', '')
    if not content_type.startswith('audio/'):
        return JSONResponse({'detail': 'Envía una grabación de audio.'}, status_code=415)
    raw = await request.body()
    if not raw:
        return JSONResponse({'detail': 'La grabación está vacía.'}, status_code=400)
    if len(raw) > 8_000_000:
        return JSONResponse({'detail': 'La grabación supera el límite de 8 MB.'}, status_code=413)
    suffix = '.ogg' if 'ogg' in content_type else '.webm'
    path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as audio:
            audio.write(raw)
            path = audio.name
        async with transcription_lock:
            text = await asyncio.to_thread(transcribe_audio, path)
        if not text:
            return JSONResponse({'detail': 'No se detectó voz en la grabación.'}, status_code=422)
        return {'text': text}
    except Exception:
        return JSONResponse({'detail': 'Whisper no pudo transcribir el audio.'}, status_code=502)
    finally:
        if path:
            try:
                os.unlink(path)
            except OSError:
                pass
