import ast
import unittest
from pathlib import Path

class DeliveryBranchTest(unittest.TestCase):
 def test_failure_is_only_inside_missing_delivery_branch(self):
  tree=ast.parse(Path(__file__).with_name('task_runner.py').read_text())
  matches=[n for n in ast.walk(tree) if isinstance(n,ast.If) and ast.unparse(n.test)=='not has_deliverable()' and any(isinstance(x,ast.Raise) for x in n.body)]
  self.assertEqual(len(matches),1)
  branch=matches[0]
  module=ast.Module(body=[branch],type_ignores=[])
  for exists in (True,False):
   events=[]
   env={'has_deliverable':lambda:exists,'emit':lambda *args:events.append(args)}
   if exists:exec(compile(module,'delivery','exec'),env);self.assertEqual(events,[])
   else:
    with self.assertRaises(RuntimeError):exec(compile(module,'delivery','exec'),env)
    self.assertEqual(events,[('delivery_error','no_files')])
