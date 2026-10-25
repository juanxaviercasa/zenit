import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).parent))
from project_checks import load_plan, verify, run_verified, save_report


class ChecksTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.ws = Mock(_container_id='a'*64)

    def plan(self, value=None):
        (self.root/'JARVIS_CHECKS.json').write_text(json.dumps(value or {'commands': [['node', '--test', 'test.mjs']], 'protected': ['test.mjs']}))
        (self.root/'test.mjs').write_text('test')
        return load_plan(self.root)

    def test_no_plan_means_no_new_execution(self):
        self.assertIsNone(load_plan(self.root))
        c=Mock(); self.assertIsNone(run_verified(c,self.ws,self.root,None,Mock()))
        c.run.assert_called_once(); c.send_message.assert_not_called()

    def test_invalid_commands(self):
        for argv in [['bash','-c','true'], ['npm','install'], ['node',None], [], ['python','bad\x00']]:
            with self.subTest(argv=argv), self.assertRaises(ValueError): self.plan({'commands':[argv]})

    def test_traversal_and_symlinks(self):
        with self.assertRaises(ValueError): self.plan({'commands':[['node','test.mjs']],'protected':['../escape']})
        (self.root/'link').symlink_to(self.root/'test.mjs')
        with self.assertRaises(ValueError): self.plan({'commands':[['node','test.mjs']],'protected':['link']})

    def test_integrity_prevents_execution(self):
        plan=self.plan(); (self.root/'test.mjs').write_text('modified')
        with patch('project_checks.subprocess.run') as run:
            report=verify(self.ws,self.root,plan)
        self.assertFalse(report['passed']); self.assertEqual(report['integrityError'],'test.mjs'); run.assert_not_called()

    def test_real_exit_code_and_bounded_output(self):
        plan=self.plan()
        def fake(argv, **kw):
            self.assertEqual(argv[:7],['docker','exec','--user','openhands','--workdir','/workspace','a'*64])
            self.assertIn('timeout',argv); self.assertEqual(kw['timeout'],100)
            kw['stdout'].write(b'x'*13000)
            return Mock(returncode=1)
        with patch('project_checks.subprocess.run',side_effect=fake): report=verify(self.ws,self.root,plan)
        self.assertFalse(report['passed']); self.assertEqual(len(report['checks'][0]['output']),12000); self.assertTrue(report['checks'][0]['truncated'])

    def test_one_correction_only(self):
        c=Mock(); emit=Mock()
        for second in [True,False]:
            c.reset_mock()
            with patch('project_checks.verify',side_effect=[{'passed':False,'checks':[]},{'passed':second,'checks':[]}]):
                result=run_verified(c,self.ws,self.root,self.plan(),emit)
            self.assertEqual(c.run.call_count,2); c.send_message.assert_called_once(); self.assertEqual(result['passed'],second)

    def test_rejects_changes_during_test_execution(self):
        plan=self.plan()
        def fake(*args, **kw):
            (self.root/'test.mjs').write_text('changed while testing')
            return Mock(returncode=0)
        with patch('project_checks.subprocess.run',side_effect=fake): report=verify(self.ws,self.root,plan)
        self.assertFalse(report['passed']); self.assertEqual(report['integrityError'],'test.mjs')

    def test_modified_test_is_not_sent_back_for_repair(self):
        c=Mock()
        with patch('project_checks.verify',return_value={'passed':False,'integrityError':'test.mjs','checks':[]}):
            run_verified(c,self.ws,self.root,self.plan(),Mock())
        c.run.assert_called_once(); c.send_message.assert_not_called()

    def test_report_does_not_follow_agent_symlink(self):
        outside=self.root/'original.txt'; outside.write_text('preserve')
        target=self.root/'JARVIS_CHECK_RESULTS.json'; target.symlink_to(outside)
        save_report(self.root, {'passed': True})
        self.assertEqual(outside.read_text(),'preserve')
        self.assertFalse(target.is_symlink())
        self.assertTrue(json.loads(target.read_text())['passed'])
