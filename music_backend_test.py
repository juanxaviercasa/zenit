import json,tempfile,unittest
from pathlib import Path
from music_backend import music_duration,music_checkpoint
class MusicTests(unittest.TestCase):
 def test_bounded_duration(self):
  for value in [3,5,10]:self.assertEqual(music_duration(value),value)
  for value in [True,None,'5',0,600,float('nan')]:
   with self.assertRaises(ValueError):music_duration(value)
 def test_requires_one_complete_musicgen(self):
  with tempfile.TemporaryDirectory() as root:
   with self.assertRaises(RuntimeError):music_checkpoint(root)
   a=Path(root)/'music';a.mkdir();(a/'config.json').write_text(json.dumps({'model_type':'musicgen'}))
   with self.assertRaises(RuntimeError):music_checkpoint(root)
   (a/'model.safetensors').write_bytes(b'fixture');self.assertEqual(music_checkpoint(root),a)
   b=Path(root)/'other';b.mkdir();(b/'config.json').write_text('{"model_type":"musicgen"}');(b/'model.safetensors').write_bytes(b'fixture')
   with self.assertRaises(RuntimeError):music_checkpoint(root)

 def test_cpu_music_has_longer_bootstrap_health_window(self):
  import ast
  tree=ast.parse(Path(__file__).with_name('kaggle_runner.py').read_text())
  call=next(n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='wait_http' and n.args and isinstance(n.args[0],ast.Constant) and n.args[0].value=='http://127.0.0.1:8000/health')
  setting=next(k.value for k in call.keywords if k.arg=='timeout')
  for profile,expected in [('music',300),('coding_eval_27b',90)]:self.assertEqual(eval(compile(ast.Expression(setting),'timeout','eval'),{'profile':profile}),expected)
