import unittest
from types import SimpleNamespace
from unittest.mock import patch
import task_runner

class DeliveryTest(unittest.TestCase):
    def test_only_valid_container_id_can_be_used(self):
        with patch.object(task_runner.subprocess,'run') as run:
            for bad in [None, 'other-container', 'a;touch /tmp/x']:
                with self.assertRaises(RuntimeError):
                    task_runner.collect_workspace_ownership(SimpleNamespace(_container_id=bad))
            run.assert_not_called()
    def test_fixed_workspace_no_shell_and_matching_bridge_identity(self):
        with patch.object(task_runner.subprocess,'run') as run:
            task_runner.collect_workspace_ownership(SimpleNamespace(_container_id='a'*64))
        args=run.call_args.args[0]
        self.assertEqual(args[:5],['docker','exec','--user','0','a'*64])
        self.assertIn("os.walk('/workspace',followlinks=False)",args[7])
        self.assertFalse(run.call_args.kwargs.get('shell',False))
        self.assertEqual(args[-2:],[str(task_runner.os.getuid()),str(task_runner.os.getgid())])
if __name__=='__main__':unittest.main()
