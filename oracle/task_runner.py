"""Bounded subprocess adapters. No keys in command-line arguments or results."""
import asyncio
import base64
import json
import os
import platform
from pathlib import Path
import secrets
import re
import ipaddress
from urllib.parse import urlparse
import signal
import sys


def emit(kind, text):
    print(json.dumps({'type': kind, 'text': str(text)}), flush=True)


def stop(*_):
    raise KeyboardInterrupt()


signal.signal(signal.SIGTERM, stop)


async def execute(job):
    model = job.get('model') or os.environ.get('JARVIS_MODEL', 'jarvis-auto-router')
    base = os.environ['JARVIS_LLM_BASE_URL']
    key = os.environ['JARVIS_LLM_TOKEN']
    if job['kind'] == 'browser':
        from browser_use import Agent, Browser, ChatOpenAI
        targets = re.findall(r'https?://[^\s<>"\]]+', job['prompt'])
        domains = []
        for target in targets:
            host = urlparse(target).hostname or ''
            if '.' not in host or host.endswith(('.local', '.internal')):
                raise ValueError('Usa una dirección pública para la tarea de navegador')
            try:
                address = ipaddress.ip_address(host)
            except ValueError:
                address = None
            if address and not address.is_global:
                raise ValueError('No se permite navegar a redes internas')
            domains.append(host)
        browser = Browser(headless=True, enable_default_extensions=False,
                          **({'allowed_domains': domains} if domains else {}))
        agent = Agent(task=job['prompt'], llm=ChatOpenAI(model=model, base_url=base, api_key=key),
                      browser=browser, use_vision=False, max_actions_per_step=3)
        try:
            async def capture():
                try:
                    page = await browser.get_current_page()
                    if page:
                        image = await page.screenshot(format='jpeg', quality=55)
                        folder = Path(os.environ['JARVIS_DATA_DIR'])/'screens'
                        folder.mkdir(exist_ok=True)
                        target = folder/(job['id']+'.jpg')
                        tmp = target.with_suffix('.tmp')
                        tmp.write_bytes(base64.b64decode(image))
                        tmp.replace(target)
                        emit('browser_view', json.dumps({'url': await page.get_url()}))
                except Exception:
                    emit('step', 'Captura no disponible en este paso')
            async def step(current_agent):
                await capture()
                emit('step', 'Navegador · paso ' + str(current_agent.state.n_steps))
            await browser.start()
            if targets:
                page = await browser.must_get_current_page()
                await page.goto(targets[0])
            await capture()
            result = await agent.run(max_steps=20, on_step_end=step)
            await capture()
            if result.is_successful() is False:
                raise RuntimeError('El navegador no pudo completar la tarea')
            emit('result', result.final_result() or 'El agente terminó sin un resultado textual.')
        finally:
            await browser.kill()
    elif job['kind'] == 'coding':
        from pydantic import SecretStr
        from openhands.sdk import LLM, Conversation
        from openhands.tools.preset.default import get_default_agent
        from openhands.workspace import DockerWorkspace
        llm = LLM(usage_id='jarvis', model='openai/'+model, base_url=base, api_key=SecretStr(key),
                  max_output_tokens=1024, timeout=120, retry_max_wait=10, retry_min_wait=2,
                  caching_prompt=False)
        image = os.environ.get('OPENHANDS_IMAGE', 'ghcr.io/openhands/agent-server:1.58.1-python')
        emit('step', 'Creando un contenedor independiente para esta tarea')
        project = Path(os.environ['JARVIS_DATA_DIR'])/'workspaces'/job['id']
        project.mkdir(parents=True, exist_ok=True)
        project.chmod(0o777)  # Shared only with this container; no host secrets mounted.
        os.environ['SESSION_API_KEY'] = secrets.token_hex(32)
        arch = 'linux/arm64' if platform.machine().lower() in ('aarch64', 'arm64') else 'linux/amd64'
        with DockerWorkspace(server_image=image, platform=arch, volumes=[str(project)+':/workspace']) as workspace:
            def event_callback(event):
                emit('step', 'Programación · ' + type(event).__name__)
            conversation = Conversation(agent=get_default_agent(llm=llm, cli_mode=True),
                                        workspace=workspace, callbacks=[event_callback],
                                        max_iteration_per_run=30)
            conversation.send_message(job['prompt'])
            conversation.run()
            emit('result', '\n'.join(str(event) for event in list(conversation.state.events)[-3:])[:60000])
    else:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=key, base_url=base, timeout=120)
        emit('step', 'Descomponiendo el objetivo en pasos verificables')
        result = await client.chat.completions.create(model=model, messages=[
            {'role': 'system', 'content': 'Eres el planificador de JARVIS. Produce un plan concreto en español, '
             'con pasos, herramientas necesarias, dependencias y criterios de comprobación. No afirmes haber ejecutado acciones.'},
            {'role': 'user', 'content': job['prompt']}])
        emit('result', result.choices[0].message.content)


if __name__ == '__main__':
    asyncio.run(execute(json.load(sys.stdin)))
