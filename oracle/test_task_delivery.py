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

class ReportTest(unittest.TestCase):
    def test_real_terminal_output_is_bounded_and_not_replaced_by_model_claims(self):
        result=task_runner.coding_result([
          {'kind':'ObservationEvent','observation':{'kind':'TerminalObservation','command':'python -m unittest','exit_code':1,'content':[{'type':'text','text':'x'*2000+'\nFAILED (failures=1)'}]}},
          {'kind':'ObservationEvent','observation':{'kind':'FinishObservation','content':[{'type':'text','text':'El modelo afirma que pasó'}]}}])
        self.assertIn('salida 1',result)
        self.assertIn('FAILED (failures=1)',result)
        self.assertNotIn('x'*1501,result)

    def test_report_uses_finish_and_real_command_without_sdk_configuration(self):
        events=[{'kind':'ActionEvent'}, {'kind':'ConversationStateUpdateEvent','value':{'api_key':'must-not-appear'}},
          {'kind':'ObservationEvent','observation':{'kind':'TerminalObservation','command':'python -m unittest','exit_code':0}},
          {'kind':'ObservationEvent','observation':{'kind':'FinishObservation','content':[{'type':'text','text':'Prueba completada'}]}}]
        result=task_runner.coding_result(events)
        self.assertIn('Prueba completada',result)
        self.assertIn('python -m unittest → salida 0',result)
        self.assertNotIn('must-not-appear',result)

if __name__=='__main__':unittest.main()
