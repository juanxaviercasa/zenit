import ast,unittest,subprocess,sys
from pathlib import Path
from unittest.mock import Mock
class BootstrapNetworkTests(unittest.TestCase):
 def helper(self,run,stop=None):
  source=Path(__file__).with_name('kaggle_runner.py').read_text();tree=ast.parse(source);fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='check_bootstrap_network');event=Mock();env={'RUN_CONFIG':{'callback':'https://jarvis.example/api/testing/internal/heartbeat'},'report_stage':Mock(),'check_stop':stop or Mock(),'subprocess':Mock(run=run,TimeoutExpired=subprocess.TimeoutExpired),'sys':sys,'stop_event':event};exec(compile(ast.Module(body=[fn],type_ignores=[]),'<bootstrap>','exec'),env);return env['check_bootstrap_network'],event
 def test_success_does_not_retry(self):
  run=Mock(return_value=Mock(returncode=0));fn,event=self.helper(run);fn();self.assertEqual(run.call_count,2);event.wait.assert_not_called();self.assertEqual(run.call_args.kwargs['timeout'],6)
 def test_dns_failure_is_bounded_and_does_not_change_resolvers(self):
  run=Mock(return_value=Mock(returncode=1));fn,event=self.helper(run)
  with self.assertRaisesRegex(RuntimeError,'DNS de Kaggle'):fn()
  self.assertEqual(run.call_count,4);event.wait.assert_called_once_with(2)
  for call in run.call_args_list:self.assertIn('socket.getaddrinfo',call.args[0][2]);self.assertNotIn('shell',call.kwargs)
 def test_timeout_fails_closed(self):
  fn,_=self.helper(Mock(side_effect=subprocess.TimeoutExpired('dns',6)))
  with self.assertRaisesRegex(RuntimeError,'antes de descargar'):fn()
 def test_stop_is_respected(self):
  run=Mock();fn,_=self.helper(run,Mock(side_effect=InterruptedError()))
  with self.assertRaises(InterruptedError):fn()
  run.assert_not_called()
