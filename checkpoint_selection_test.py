import ast,os,tempfile,unittest
from pathlib import Path
module=ast.parse(Path('kaggle_runner.py').read_text());function=next(n for n in module.body if isinstance(n,ast.FunctionDef) and n.name=='select_gguf_checkpoint')
namespace={'Path':Path,'os':os};exec(compile(ast.Module(body=[function],type_ignores=[]),'checkpoint','exec'),namespace);choose=namespace['select_gguf_checkpoint']
class SelectionTest(unittest.TestCase):
 def test_pinned_variant_and_header(self):
  with tempfile.TemporaryDirectory() as folder:
   wanted=Path(folder)/'v3-7b.gguf';wanted.write_bytes(b'GGUFtest');larger=Path(folder)/'v3-33b.gguf';larger.write_bytes(b'GGUFother')
   config={'filename':wanted.name,'bytes':8};self.assertEqual(choose([str(larger),str(wanted)],config),str(wanted))
   with self.assertRaisesRegex(RuntimeError,'Falta'):choose([str(larger)],config)
   with self.assertRaisesRegex(RuntimeError,'Tamaño'):choose([str(wanted)],{**config,'bytes':9})
   wanted.write_bytes(b'HTMLtest')
   with self.assertRaisesRegex(RuntimeError,'cabecera'):choose([str(wanted)],config)
 def test_no_path_override(self):
  with self.assertRaises(ValueError):choose([],{'filename':'../file.gguf','bytes':1})
class ContextBudgetTest(unittest.TestCase):
 def test_profile_contexts_are_bounded_and_independent(self):
  fn=next(n for n in module.body if isinstance(n,ast.FunctionDef) and n.name=='context_for_alias')
  ns={};exec(compile(ast.Module(body=[fn],type_ignores=[]),'context','exec'),ns);context=ns['context_for_alias']
  self.assertEqual(context('qwen-coder-eval-27b'),32768)
  self.assertEqual(context('qwen-cyber-27b'),32768)
  self.assertEqual(context('qwen-coder-eval'),16384)
  self.assertEqual(context('qwen-coder'),8192)
  self.assertEqual(context('hermes-agent'),4096)
if __name__=='__main__':unittest.main()
