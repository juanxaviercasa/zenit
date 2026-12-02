import ast,tempfile,unittest
from pathlib import Path
class GuardTests(unittest.TestCase):
 def test_real_files_required(self):
  tree=ast.parse(Path(__file__).with_name('task_runner.py').read_text());fn=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='has_deliverable')
  with tempfile.TemporaryDirectory() as directory:
   project=Path(directory);namespace={'project':project};exec(compile(ast.Module(body=[fn],type_ignores=[]),'<guard>','exec'),namespace);check=namespace['has_deliverable'];self.assertFalse(check());(project/'README.md').write_text('plan');self.assertFalse(check());(project/'.git').mkdir();(project/'.git'/'config').write_text('metadata');self.assertFalse(check());(project/'app.py').write_text('print(1)');self.assertTrue(check())
