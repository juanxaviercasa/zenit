import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('kali_agent', Path(__file__).with_name('agent.py'))
agent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(agent)


class ConnectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()

    def tearDown(self):
        self.temp.cleanup()

    def job(self, **extra):
        return {'id': 'test-job', 'argv': [sys.executable, '-c', 'print(4)'],
                'cwd': str(self.root), 'timeout': 5, **extra}

    def test_rejects_directory_escape_including_symlink(self):
        (self.root/'escape').symlink_to(self.root.parent, target_is_directory=True)
        for cwd in ('..', 'escape', str(self.root.parent)):
            with self.assertRaises(ValueError):
                agent.validate_job(self.job(cwd=cwd), self.root)

    def test_rejects_shell_elevation_and_invalid_argv(self):
        for argv in (['sh', '-c', 'echo hidden'], ['sudo', 'id'], 'id', [], ['id', '\0']):
            with self.assertRaises(ValueError):
                agent.validate_job(self.job(argv=argv), self.root)
        for timeout in (True, 0, 301, '5'):
            with self.assertRaises(ValueError):
                agent.validate_job(self.job(timeout=timeout), self.root)

    def test_local_denial_never_starts_subprocess(self):
        with patch.object(agent, 'execute') as execute:
            result = agent.process_job(self.job(), self.root, 'token', approve=lambda _: '')
            self.assertEqual(result['status'], 'denied')
            execute.assert_not_called()

    def test_exact_approval_runs_and_does_not_inherit_credentials(self):
        program = 'import os; print(os.getenv("LOCAL_AGENT_TOKEN", "ABSENT"))'
        with patch.dict(os.environ, {'LOCAL_AGENT_TOKEN': 'private-token'}):
            result = agent.process_job(self.job(argv=[sys.executable, '-c', program]), self.root,
                                       'private-token', approve=lambda _: 'EJECUTAR')
        self.assertEqual(result['status'], 'completed')
        self.assertEqual(result['stdout'].strip(), 'ABSENT')

    def test_timeout_and_output_limits_stop_process(self):
        self.assertEqual(agent.MAX_OUTPUT, 6000)
        timed = agent.execute([sys.executable, '-c', 'import time; time.sleep(10)'], self.root, .15)
        self.assertEqual(timed['status'], 'timeout')
        with patch.object(agent, 'MAX_OUTPUT', 100):
            limited = agent.execute([sys.executable, '-c', 'print("x"*1000)'], self.root, 3)
        self.assertTrue(limited['outputLimited'])
        self.assertEqual(len(limited['stdout']), 100)

    def test_worst_case_result_fits_worker_body_limit(self):
        payload = {'id': 'x'*80, 'status': 'error', 'exitCode': 1,
                   'stdout': '\0'*agent.MAX_OUTPUT, 'stderr': '\0'*agent.MAX_OUTPUT,
                   'durationMs': 300000, 'outputLimited': True}
        self.assertLess(len(json.dumps(payload).encode()), 100000)

    def test_https_and_no_redirect_policy(self):
        for origin in ('http://localhost', 'https://user:secret@example.com',
                       'https://example.com/path', 'https://example.com/?token=x'):
            with self.assertRaises(ValueError):
                agent.validate_origin(origin)
        self.assertIsNone(agent.NoRedirect().redirect_request(None, None, None, None, None, None))

    def test_audit_permissions_and_redaction(self):
        target = self.root/'audit.jsonl'
        agent.audit(target, {'id': 'test', 'status': 'denied'})
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(target.read_text())['id'], 'test')
        self.assertNotIn('private-token', agent.redact('output private-token', 'private-token'))
        self.assertNotIn('secret', agent.redact('Bearer secret'))


class PolicyTests(unittest.TestCase):
    def test_modes_and_expiry(self):
        import time
        def job(mode, argv, expires=None):
            return {'argv':argv, 'policy':{'mode':mode,'expiresAt':expires or time.time()*1000+60000}}
        self.assertTrue(agent.requires_approval({'argv':['pwd']}))
        self.assertFalse(agent.requires_approval(job('full',['python3','-c','print(1)'])))
        self.assertFalse(agent.requires_approval(job('auto',['pwd'])))
        self.assertTrue(agent.requires_approval(job('auto',['python3','-c','print(1)'])))
        self.assertTrue(agent.requires_approval(job('auto',['git','status','--short'])))
        self.assertTrue(agent.requires_approval(job('full',['pwd'],time.time()*1000-1)))
        self.assertTrue(agent.requires_approval(job('full',['pwd'],time.time()*1000+7200000)))

if __name__ == '__main__':
    unittest.main()

class MobileCommandTests(unittest.TestCase):
    def test_mobile_dispatch_is_fixed_and_rejects_write_actions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            argv,cwd,timeout=agent.validate_job({'id':'mobile','argv':['jarvis-mobile-diagnostics','scan'],'cwd':'.','timeout':30},root)
            self.assertEqual(Path(argv[1]).name,'mobile_diagnostics.py');self.assertEqual(argv[2:],["scan"])
            for args in [['flash'],['unlock'],['diagnose','x;reboot'],['scan','extra']]:
                with self.assertRaises(ValueError):agent.validate_job({'id':'mobile','argv':['jarvis-mobile-diagnostics',*args],'cwd':'.','timeout':30},root)
