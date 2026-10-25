"""Optional private Quick Tunnel, re-registering its URL after each restart.

Uses the official Cloudflare image. HTTP endpoints still require the shared key.
For sustained production use replace this with a named Cloudflare Tunnel.
"""
import asyncio
import contextlib
import os
import re

import httpx


async def main():
    app = os.environ.get('JARVIS_APP_ORIGIN', 'https://jarvis.forjavia.site')
    key = os.environ['AGENT_BRIDGE_TOKEN']
    process = await asyncio.create_subprocess_exec(
        '/usr/bin/docker', 'run', '--rm', '--name', 'jarvis-agents-tunnel', '--network', 'host',
        'cloudflare/cloudflared:2026.10.0', 'tunnel', '--no-autoupdate', '--url', 'http://127.0.0.1:8788',
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    heartbeat = None

    async def register(origin):
        async with httpx.AsyncClient(timeout=20, follow_redirects=False) as client:
            while True:
                try:
                    health = await client.get('http://127.0.0.1:8788/health', headers={'Authorization':'Bearer '+key})
                    health.raise_for_status()
                    busy = health.json().get('activeTasks',0) > 0
                    response = await client.post(app+'/api/internal/agents/heartbeat',
                        headers={'Authorization': 'Bearer '+key}, json={'origin': origin,'busy':busy})
                    print('Oracle registration HTTP', response.status_code, flush=True)
                except httpx.HTTPError:
                    print('Oracle registration temporarily unavailable', flush=True)
                await asyncio.sleep(30)

    try:
        while line := await process.stdout.readline():
            match = re.search(r'https://[a-z0-9-]+\.trycloudflare\.com', line.decode(errors='replace'))
            if match and heartbeat is None:
                heartbeat = asyncio.create_task(register(match.group()))
                print('Tunnel started; registering privately with JARVIS', flush=True)
        await process.wait()
        raise RuntimeError('Tunnel process ended')
    finally:
        if heartbeat:
            heartbeat.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await heartbeat


if __name__ == '__main__':
    asyncio.run(main())
