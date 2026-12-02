#!/usr/bin/env python3
"""Outbound-only JARVIS connector. Session policy with local approval fallback."""
import argparse
import getpass
import json
import os
from pathlib import Path
import re
import selectors
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

MAX_OUTPUT = 6_000
MAX_RESPONSE = 100_000
BLOCKED = {'sh', 'bash', 'zsh', 'fish', 'dash', 'ksh', 'sudo', 'su', 'pkexec',
           'doas', 'env', 'xargs', 'nohup', 'setsid'}
SECRET = re.compile(r'(?i)(?:KGAT_[A-Za-z0-9_-]+|gh[pousr]_[A-Za-z0-9_]+|'
                    r'Bearer\s+[A-Za-z0-9._~-]+|GOCSPX-[A-Za-z0-9_-]+)')


def redact(value, token=''):
    text = str(value)
    if token:
        text = text.replace(token, '[REDACTADO]')
    return SECRET.sub('[REDACTADO]', text)


def validate_origin(value):
    url = urllib.parse.urlsplit(value)
    if (url.scheme != 'https' or not url.hostname or url.username or url.password
            or url.query or url.fragment or url.path not in ('', '/') or url.port not in (None, 443)):
        raise ValueError('El servidor debe ser un origen HTTPS sin ruta, credenciales ni parámetros.')
    return 'https://' + url.netloc.rstrip('/')


def validate_job(job, root):
    if not isinstance(job, dict) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', str(job.get('id', ''))):
        raise ValueError('Identificador de tarea inválido.')
    argv = job.get('argv')
    if (not isinstance(argv, list) or not 1 <= len(argv) <= 80
            or any(not isinstance(x, str) or not x or '\0' in x or len(x) > 4000 for x in argv)):
        raise ValueError('Se requiere argv como lista de argumentos no vacíos.')
    executable = Path(argv[0]).name
    if executable in BLOCKED:
        raise ValueError('No se aceptan shells, elevación de permisos ni envoltorios de ejecución.')
    # All metacharacters are literal arguments, never parsed by a shell.
    if argv[0]=='jarvis-mobile-diagnostics':
        valid=(len(argv)==2 and argv[1] in ('scan','scan-ios')) or (len(argv)==3 and argv[1] in ('diagnose','diagnose-ios','pair-ios') and re.fullmatch(r'[a-f0-9]{12}',argv[2]))
        if not valid:raise ValueError('Solo se permiten detección y diagnóstico móvil de lectura.')
        module=Path(__file__).with_name('mobile_diagnostics.py')
        if not module.is_file():raise ValueError('Falta actualizar el módulo móvil del conector.')
        argv=[sys.executable,str(module),*argv[1:]]
    resolved = shutil.which(argv[0])
    if not resolved:
        raise ValueError('El programa solicitado no está instalado o no está en PATH.')
    if Path(resolved).resolve().name in BLOCKED:
        raise ValueError('El ejecutable resuelve a un shell o elevador de permisos.')
    cwd_value = job.get('cwd', str(root))
    if not isinstance(cwd_value, str) or not cwd_value:
        raise ValueError('Directorio de trabajo inválido.')
    cwd = Path(cwd_value)
    cwd = (cwd if cwd.is_absolute() else root / cwd).resolve(strict=True)
    if not cwd.is_dir() or not cwd.is_relative_to(root):
        raise ValueError('El directorio debe estar dentro de la raíz local autorizada.')
    timeout = job.get('timeout', 60)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 1 <= timeout <= 300:
        raise ValueError('El límite de ejecución debe estar entre 1 y 300 segundos.')
    return [resolved, *argv[1:]], cwd, float(timeout)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


class Client:
    def __init__(self, origin, token, local_model=None):
        self.local_model=local_model
        self.origin, self.token = validate_origin(origin), token
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def request(self, route, body=None):
        if route not in ('poll', 'result','inference/poll','inference/result','inference/heartbeat'):
            raise ValueError('Ruta local desconocida.')
        request = urllib.request.Request(self.origin + '/api/local/agent/' + route,
            data=None if body is None else json.dumps(body).encode(),
            headers={'Authorization': 'Bearer ' + self.token, 'Origin': self.origin,
                     'X-Jarvis-Agent': 'local-kali/4', 'X-Jarvis-Local-Model':'enabled' if self.local_model else 'disabled', 'User-Agent': 'JARVIS-Local/1', 'Content-Type': 'application/json'},
            method='GET' if body is None else 'POST')
        try:
            with self.opener.open(request, timeout=20) as response:
                raw = response.read(MAX_RESPONSE + 1)
                if len(raw) > MAX_RESPONSE:
                    raise ValueError('La respuesta del servidor supera el límite.')
                return {} if not raw else json.loads(raw)
        except urllib.error.HTTPError as error:
            if error.code in (401, 403):
                raise PermissionError('El emparejamiento venció, fue revocado o no es válido.') from None
            raise RuntimeError('El servidor devolvió HTTP ' + str(error.code)) from None
        except urllib.error.URLError:
            raise RuntimeError('No se pudo conectar al servidor HTTPS.') from None


def audit(path, record):
    # No command text, arguments or command output in the durable local audit.
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError('El registro no puede ser un enlace simbólico.')
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW, 0o600)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, 'a') as file:
            file.write(json.dumps(record, ensure_ascii=False) + '\n')
    except BaseException:
        # fdopen owns the descriptor once constructed.
        raise


def execute(argv, cwd, timeout):
    """Bound execution time and output without buffering unlimited subprocess data."""
    started = time.monotonic()
    env = {key: os.environ[key] for key in ('PATH', 'LANG', 'LC_ALL', 'TERM') if key in os.environ}
    env['HOME'] = str(cwd)
    process = subprocess.Popen(argv, cwd=cwd, shell=False, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, start_new_session=True)
    streams = selectors.DefaultSelector()
    output = {'stdout': bytearray(), 'stderr': bytearray()}
    streams.register(process.stdout, selectors.EVENT_READ, 'stdout')
    streams.register(process.stderr, selectors.EVENT_READ, 'stderr')
    status, limited = 'completed', False
    try:
        while streams.get_map():
            if time.monotonic() - started >= timeout:
                status = 'timeout'
                break
            for key, _ in streams.select(timeout=0.2):
                chunk = os.read(key.fileobj.fileno(), 8192)
                if not chunk:
                    streams.unregister(key.fileobj)
                    continue
                buffer = output[key.data]
                remaining = MAX_OUTPUT - len(buffer)
                buffer.extend(chunk[:remaining])
                if len(chunk) > remaining:
                    status, limited = 'error', True
                    break
            if limited:
                break
        if status != 'completed':
            # Descendants must not continue after cancellation/output limits.
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        try:
            remaining = 3 if status != 'completed' else max(0.1, timeout - (time.monotonic() - started))
            exit_code = process.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            status = 'timeout'
            os.killpg(process.pid, signal.SIGKILL)
            exit_code = process.wait()
        if status == 'completed' and exit_code != 0:
            status = 'error'
        return {'status': status, 'exitCode': exit_code,
                'stdout': output['stdout'].decode('utf-8', errors='replace'),
                'stderr': output['stderr'].decode('utf-8', errors='replace'),
                'durationMs': int((time.monotonic()-started)*1000), 'outputLimited': limited}
    finally:
        streams.close()
        if process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
        process.stdout.close()
        process.stderr.close()


def requires_approval(job):
    policy = job.get('policy', {})
    if not isinstance(policy, dict) or not isinstance(policy.get('expiresAt'), (int, float)):
        return True
    if not time.time() * 1000 < policy['expiresAt'] <= time.time() * 1000 + 3601000:
        return True
    mode = policy.get('mode')
    if mode == 'full':
        return False
    # Exact metadata commands only. No paths, interpreters, network tools or arbitrary flags.
    routine = [['pwd'], ['uname', '-s'], ['uname', '-a'], ['whoami']]
    return not (mode == 'auto' and job.get('argv') in routine)


def process_job(job, root, token, approve=input):
    job_id = str(job.get('id', 'invalid')) if isinstance(job, dict) else 'invalid'
    try:
        argv, cwd, timeout = validate_job(job, root)
    except (ValueError, OSError) as error:
        return {'id': job_id, 'status': 'denied', 'exitCode': None, 'stdout': '',
                'stderr': str(error), 'durationMs': 0}
    print('\nJARVIS solicita ejecutar una orden en TU máquina:')
    print('  Directorio:', cwd)
    print('  Comando:', redact(shlex.join(argv), token))
    print('  Límite:', int(timeout), 's')
    print('  La salida se enviará a tu Worker de JARVIS. Revisa destinos, archivos y argumentos.')
    # The user approves the exact argv shown here. Silence is never consent.
    needed = requires_approval(job)
    answer = approve('Escribe EJECUTAR para aprobar; Enter rechaza: ') if needed else 'EJECUTAR'
    if not needed:
        print('Autorizado por la política de sesión:', job['policy']['mode'])
    if answer.strip() != 'EJECUTAR':
        return {'id': job_id, 'status': 'denied', 'exitCode': None,
                'stdout': '', 'stderr': 'La persona rechazó el comando localmente.', 'durationMs': 0}
    result = execute(argv, cwd, timeout)
    result.update(id=job_id, stdout=redact(result['stdout'], token), stderr=redact(result['stderr'], token))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--server', default='https://jarvis.forjavia.site')
    parser.add_argument('--root', required=True, help='Directorio local autorizado para trabajos')
    parser.add_argument('--token-file', help='Archivo privado 0600; si se omite pide el token sin eco')
    parser.add_argument('--audit', default='~/.local/state/jarvis-kali/audit.jsonl')
    parser.add_argument('--inference-only',action='store_true',help='Solo responde consultas locales; no recibe comandos de Kali')
    parser.add_argument('--local-model', default=None, help='Activa consultas de texto al modelo Ollama local instalado; no ejecuta herramientas')
    parser.add_argument('--poll-seconds', type=int, default=10)
    args = parser.parse_args()
    if os.geteuid() == 0:
        parser.error('Inicia el conector como usuario normal, nunca con sudo/root.')
    if not sys.stdin.isatty():
        parser.error('Se requiere una terminal interactiva para aprobar cada orden.')
    root = Path(args.root).expanduser().resolve(strict=True)
    if not root.is_dir():
        parser.error('--root debe ser un directorio existente.')
    if args.token_file:
        path = Path(args.token_file).expanduser()
        metadata = path.lstat()
        if (not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.getuid()
                or stat.S_IMODE(metadata.st_mode) & 0o077):
            parser.error('El token debe ser un archivo regular propio con permisos 0600.')
        token = path.read_text().strip()
    else:
        token = getpass.getpass('Token de emparejamiento de JARVIS (no se muestra): ').strip()
    if not 32 <= len(token) <= 512 or any(c.isspace() for c in token):
        parser.error('Token de emparejamiento inválido.')
    client, seen = Client(args.server, token, args.local_model), set()
    interval = min(60, max(5, args.poll_seconds))
    audit_path = Path(args.audit).expanduser()
    print('Conector saliente activo para', client.origin, '\nRaíz:', root)
    print('Política desde JARVIS: solicitar, aprobar rutinas o acceso completo por 1 hora.\nSi no hay autorización vigente, se pide aprobación aquí. Ctrl+C desconecta.')
    while True:
        try:
            if args.local_model:
                item=client.request('inference/poll').get('job')
                if item:
                    from local_model import chat
                    try:
                        from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
                        with ThreadPoolExecutor(max_workers=1) as pool:
                            pending=pool.submit(chat,item['messages'],args.local_model)
                            while True:
                                try:
                                    answer={'id':item['id'],'status':'completed',**pending.result(timeout=10)}
                                    break
                                except FutureTimeout:
                                    client.request('inference/heartbeat')
                    except Exception:answer={'id':item['id'],'status':'error'}
                    client.request('inference/result',answer)
            if args.inference_only:
                time.sleep(interval)
                continue
            data = client.request('poll')
            job = data.get('job') if isinstance(data, dict) else None
            if job:
                job_id = str(job.get('id', 'invalid'))
                if job_id in seen:
                    print('Trabajo duplicado ignorado. No se volverá a ejecutar.')
                    time.sleep(interval)
                    continue
                seen.add(job_id)
                try:
                    result = process_job(job, root, token)
                except (OSError, ValueError):
                    result = {'id': job_id, 'status': 'error', 'exitCode': None,
                              'stdout': '', 'stderr': 'No se pudo ejecutar el comando.', 'durationMs': 0}
                audit(audit_path, {'at': time.time(), 'id': job_id, 'status': result['status'],
                                  'exitCode': result['exitCode'], 'durationMs': result['durationMs']})
                client.request('result', result)
                print('Resultado entregado:', result['status'])
        except PermissionError as error:
            print(str(error), file=sys.stderr)
            return 1
        except (RuntimeError, ValueError, OSError):
            print('No se pudo completar la comunicación. No se repiten comandos ejecutados.', file=sys.stderr)
        time.sleep(interval)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        print('\nConector detenido. No se ejecutarán más órdenes.')
