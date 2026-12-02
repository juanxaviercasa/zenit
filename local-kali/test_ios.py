import unittest
from unittest.mock import patch
import mobile_diagnostics as mobile
class IOSTests(unittest.TestCase):
 def test_scan_never_pairs_or_exposes_identifier(self):
  identifier='a'*40
  with patch.object(mobile,'ios_tool',side_effect=lambda x:x),patch.object(mobile,'call',side_effect=[identifier+'\n','SUCCESS']) as call:
   devices=mobile.ios_devices()
   self.assertEqual(devices[0]['state'],'device')
   self.assertEqual(call.call_args_list[1].args[1],['-u',identifier,'validate'])
 def test_untrusted_diagnosis_never_reads(self):
  with patch.object(mobile,'call') as call:
   with self.assertRaises(ValueError):mobile.diagnose_ios({'state':'trust_required'})
   call.assert_not_called()
 def test_only_technical_keys(self):
  with patch.object(mobile,'ios_tool',side_effect=lambda x:x),patch.object(mobile,'call',side_effect=['SUCCESS','iPhone15,2','18.1','22B83']) as call:
   report=mobile.diagnose_ios({'state':'device','serial':'a'*40,'ref':'a'*12})
   self.assertEqual(report['fields']['ios'],'18.1')
   self.assertNotIn('serial',report)
   self.assertEqual([c.args[1][-1] for c in call.call_args_list[1:]],['ProductType','ProductVersion','BuildVersion'])
