import asyncio
import json
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch, AsyncMock, Mock

import httpx


class AgentTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {'AGENT_BRIDGE_TOKEN': 't'*40, 'JARVIS_DATA_DIR': self.tmp.name})
        self.env.start()
        spec = importlib.util.spec_from_file_location('test_agents', Path(__file__).with_name('app.py'))
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=self.module.app), base_url='http://agents',
                                       headers={'Authorization': 'Bearer '+'t'*40})

    async def asyncTearDown(self):
        for task in list(self.module.ACTIVE.values()):
            task.cancel()
        await asyncio.gather(*list(self.module.ACTIVE.values()), return_exceptions=True)
        await self.client.aclose()
        self.env.stop()
        self.tmp.cleanup()

    async def test_research_search_is_authenticated_and_returns_sources(self):
        expected={'query':'Python docs','sources':[{'id':'S1','url':'https://docs.python.org','title':'Python','snippet':'Docs','pageOpened':False}]}
        with patch('web_search.search',new=AsyncMock(return_value=expected)) as mocked:
            unauthorized=await self.client.post('/v1/research/search',json={'query':'Python docs'},headers={'Authorization':'Bearer invalid'})
            self.assertEqual(unauthorized.status_code,401);mocked.assert_not_called()
            response=await self.client.post('/v1/research/search',json={'query':'Python docs'})
            self.assertEqual(response.status_code,200);self.assertEqual(response.json(),expected);mocked.assert_awaited_once_with('Python docs')
            invalid=await self.client.post('/v1/research/search',json=[])
            self.assertEqual(invalid.status_code,400)

    async def test_auth_and_disabled_voice(self):
        self.assertEqual((await self.client.get('/health', headers={'Authorization': 'wrong'})).status_code, 401)
        self.assertEqual((await self.client.get('/health')).status_code, 200)
        self.assertEqual((await self.client.post('/v1/voice/offer', json={})).status_code, 503)

    async def test_confirmation_and_no_arbitrary_shell(self):
        self.assertEqual((await self.client.post('/v1/tasks', json={'kind': 'shell', 'prompt': 'whoami'})).status_code, 400)
        self.assertEqual((await self.client.post('/v1/tasks', json={'kind': 'browser', 'prompt': 'Read a page'})).status_code, 400)
        self.assertEqual((await self.client.post('/v1/tasks', json={'kind': 'coding', 'prompt': 'Fix bug', 'confirmed': True})).status_code, 503)

    async def test_queue_and_cancellation_persist(self):
        async def waiting(job):
            try:
                await asyncio.sleep(100)
            except asyncio.CancelledError:
                job.update(status='cancelled', stage='Cancelled')
                self.module.save(job)
        with patch.object(self.module, 'run', waiting):
            response = await self.client.post('/v1/tasks', json={'kind': 'plan', 'prompt': 'Organizar un proyecto'})
            self.assertEqual(response.status_code, 202)
            job = response.json()
            await asyncio.sleep(0)
            self.assertEqual(len((await self.client.get('/v1/tasks')).json()['tasks']), 1)
            result = await self.client.post('/v1/tasks/'+job['id']+'/cancel')
            self.assertEqual(result.json()['status'], 'cancelled')
            self.assertEqual(self.module.load(job['id'])['prompt'], 'Organizar un proyecto')

    async def test_editor_rejects_escape_symlinks_and_running_jobs(self):
        job = {'id': 'editor-test', 'kind': 'coding', 'status': 'review'}
        self.module.save(job)
        base = '/v1/tasks/editor-test'
        root = Path(self.tmp.name)/'workspaces'/'editor-test'
        root.mkdir(parents=True)
        (root/'escape').symlink_to('/tmp')
        for path in ['../outside', '/tmp/outside', 'escape/outside', '.git/config']:
            result = await self.client.put(base+'/file', json={'path': path, 'text': 'bad'})
            self.assertEqual(result.status_code, 400, path)
        result = await self.client.put(base+'/file', json={'path': 'src/main.py', 'text': 'print(1)\n'})
        self.assertEqual(result.status_code, 200)
        content = await self.client.get(base+'/file', params={'path': 'src/main.py'})
        self.assertEqual(content.json()['text'], 'print(1)\n')
        changes = (await self.client.get(base+'/changes')).json()['changes']
        self.assertIn('+print(1)', changes[0]['diff'])
        self.assertTrue(self.module.load(job['id'])['artifact'])
        job['status'] = 'running'
        self.module.save(job)
        self.assertEqual((await self.client.put(base+'/file', json={'path': 'src/main.py', 'text': 'x'})).status_code, 409)

    async def test_browser_screen_is_private_and_missing_screen_is_explicit(self):
        self.module.save({'id': 'browser-test', 'kind': 'browser', 'status': 'review'})
        self.assertEqual((await self.client.get('/v1/tasks/browser-test/screen')).status_code, 404)
        folder = Path(self.tmp.name)/'screens'
        folder.mkdir()
        (folder/'browser-test.jpg').write_bytes(b'jpeg-test')
        result = await self.client.get('/v1/tasks/browser-test/screen')
        self.assertEqual(result.headers['content-type'], 'image/jpeg')
        self.assertEqual(result.headers['cache-control'], 'no-store')
        self.assertEqual((await self.client.get('/v1/tasks/browser-test/screen', headers={'Authorization': 'wrong'})).status_code, 401)

    async def test_model_routing_and_reject_unknown_model(self):
        async def waiting(job):
            await asyncio.sleep(100)
        with patch.object(self.module, 'run', waiting):
            for kind, expected in [('plan', 'qwen-chat:latest'), ('browser', 'qwen-coder-eval-27b:latest')]:
                response = await self.client.post('/v1/tasks', json={'kind': kind, 'prompt': 'Test', 'confirmed': True})
                self.assertEqual(response.status_code, 202)
                self.assertEqual(response.json()['model'], expected)
            response = await self.client.post('/v1/tasks', json={'kind': 'plan', 'prompt': 'Test', 'model': 'qwen-coder:latest'})
            self.assertEqual(response.json()['model'], 'qwen-coder:latest')
            # Explicit heavy candidates must remain selected, never revert to 14B.
            for candidate in ('qwen-coder-eval:latest', 'qwen-coder-eval-27b:latest'):
                response = await self.client.post('/v1/tasks', json={'kind': 'plan', 'prompt': 'Test', 'model': candidate})
                self.assertEqual(response.status_code, 202)
                self.assertEqual(response.json()['model'], candidate)
                await self.client.post('/v1/tasks/'+response.json()['id']+'/cancel')
            response = await self.client.post('/v1/tasks', json={'kind': 'plan', 'prompt': 'Test', 'model': 'unknown-paid-api'})
            self.assertEqual(response.status_code, 400)

    async def test_restart_marks_interrupted_tasks_without_replaying(self):
        self.module.save({'id': 'old-job', 'status': 'running'})
        async with self.module.lifespan(self.module.app):
            self.assertEqual(self.module.load('old-job')['status'], 'interrupted')

    async def test_source_export_excludes_symlinks_and_dependencies(self):
        root = Path(self.tmp.name)/'workspaces'/'export-test'
        root.mkdir(parents=True)
        (root/'main.py').write_text('print("hello")')
        (root/'outside').symlink_to('/etc/passwd')
        (root/'node_modules').mkdir()
        (root/'node_modules'/'dependency.js').write_text('not exported')
        (root/'conversations').mkdir()
        (root/'conversations'/'runtime.json').write_text('runtime state, not source')
        self.assertTrue(self.module.archive_workspace({'id': 'export-test'}))
        with zipfile.ZipFile(Path(self.tmp.name)/'artifacts'/'export-test.zip') as archive:
            self.assertEqual(archive.namelist(), ['main.py'])


    async def test_incomplete_browser_keeps_partial_result_and_error(self):
        process = Mock()
        process.returncode = 1
        process.stdin.drain = AsyncMock()
        process.wait = AsyncMock(return_value=1)
        process.stdout.readline = AsyncMock(side_effect=[
            b'{"type":"browser_view","text":"{\\"url\\":\\"https://example.com/a\\"}"}\n',
            b'{"type":"browser_view","text":"{\\"url\\":\\"https://example.com/b\\"}"}\n',
            b'{"type":"result","text":"RESULTADO PARCIAL: una pagina verificada"}\n',
            b'{"type":"incomplete","text":"no se verifico todo"}\n', b''])
        job = {'id': 'partial-browser', 'createdAt': 0, 'kind': 'browser', 'prompt': 'read docs', 'events': [], 'result': None}
        with patch.object(self.module.asyncio, 'create_subprocess_exec', AsyncMock(return_value=process)):
            await self.module.run(job)
        saved = self.module.load(job['id'])
        self.assertEqual(saved['status'], 'error')
        self.assertTrue(saved['incomplete'])
        self.assertIn('RESULTADO PARCIAL', saved['result'])
        self.assertIn('no verificó todo', saved['stage'])
        self.assertEqual(saved['visitedUrls'], ['https://example.com/a', 'https://example.com/b'])

    async def test_failed_checks_override_a_positive_summary_and_exit_zero(self):
        root = Path(self.tmp.name)/'workspaces'/'failed-checks'
        root.mkdir(parents=True)
        (root/'work.py').write_text('preserved work')
        process = Mock(returncode=0)
        process.stdin.drain = AsyncMock()
        process.wait = AsyncMock(return_value=0)
        report = {'passed': False, 'checks': [{'argv': ['python', '-m', 'unittest'], 'exitCode': 1, 'output': 'FAILED (failures=1)'}]}
        process.stdout.readline = AsyncMock(side_effect=[
            (json.dumps({'type': 'verification', 'text': json.dumps(report)})+'\n').encode(),
            b'{"type":"result","text":"Todo aprobado, lo dice el modelo"}\n', b''])
        job = {'id': 'failed-checks', 'createdAt': 0, 'kind': 'coding', 'prompt': 'fix', 'events': [], 'result': None}
        with patch.object(self.module.asyncio, 'create_subprocess_exec', AsyncMock(return_value=process)):
            await self.module.run(job)
        saved = self.module.load(job['id'])
        self.assertEqual(saved['status'], 'error')
        self.assertIn('FAILED (failures=1)', saved['result'])
        self.assertNotIn('Todo aprobado', saved['result'])
        self.assertIn('Comprobaciones no aprobadas', saved['stage'])
        self.assertEqual(saved['changesSummary']['modified'], 0)
        self.assertTrue(saved['artifact'])
        with zipfile.ZipFile(Path(self.tmp.name)/'artifacts'/'failed-checks.zip') as z:
            self.assertEqual(z.read('work.py'), b'preserved work')

    async def test_changed_files_are_measured_independently(self):
        root = Path(self.tmp.name)/'workspaces'/'delta'
        root.mkdir(parents=True)
        (root/'a.py').write_text('old')
        (root/'delete.py').write_text('delete')
        (root/'outside').symlink_to('/etc/passwd')
        before = self.module.project_snapshot(root)
        self.assertNotIn('outside', before)
        (root/'a.py').write_text('new')
        (root/'delete.py').unlink()
        (root/'add.py').write_text('add')
        (root/'JARVIS_CHECK_RESULTS.json').write_text('{}')
        delta = self.module.project_delta(before, self.module.project_snapshot(root))
        self.assertEqual((delta['added'],delta['modified'],delta['deleted']),(1,1,1))

    async def test_cancelled_coding_retains_downloadable_work(self):
        root=Path(self.tmp.name)/'workspaces'/'cancel-with-work'
        root.mkdir(parents=True)
        (root/'main.py').write_text('work before cancellation')
        process=Mock(returncode=0)
        process.stdin.drain=AsyncMock()
        process.stdout.readline=AsyncMock(side_effect=asyncio.CancelledError())
        job={'id':'cancel-with-work','createdAt':0,'kind':'coding','prompt':'test','events':[],'result':None}
        with patch.object(self.module.asyncio,'create_subprocess_exec',AsyncMock(return_value=process)):
            await self.module.run(job)
        saved=self.module.load(job['id'])
        self.assertEqual(saved['status'],'cancelled')
        self.assertTrue(saved['artifact'])
        with zipfile.ZipFile(Path(self.tmp.name)/'artifacts'/'cancel-with-work.zip') as z:
            self.assertEqual(z.read('main.py'),b'work before cancellation')

    async def test_heavy_coding_budget_and_health_activity(self):
        self.assertEqual(self.module.task_timeout_seconds({'kind':'coding','model':'qwen-coder-eval-27b:latest'}),1800)
        self.assertEqual(self.module.task_timeout_seconds({'kind':'coding','model':'qwen-coder:latest'}),900)
        self.assertEqual(self.module.task_timeout_seconds({'kind':'browser','model':'qwen-coder-eval-27b:latest'}),900)
        health=await self.client.get('/health')
        self.assertEqual(health.status_code,200)
        self.assertEqual(health.json()['activeTasks'],0)
        self.assertEqual(health.json()['activeVoiceSessions'],0)


if __name__ == '__main__':
    unittest.main()
