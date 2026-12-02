import ast,unittest
from pathlib import Path
class ContextTests(unittest.TestCase):
 def test_agent_and_model_context_agree_and_meet_sdk_minimum(self):
  root=Path(__file__).resolve().parent.parent;tree=ast.parse((root/'oracle/task_runner.py').read_text());call=next(n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='LLM');setting=next(k.value for k in call.keywords if k.arg=='max_input_tokens');runner=ast.parse((root/'kaggle_runner.py').read_text());fn=next(n for n in runner.body if isinstance(n,ast.FunctionDef) and n.name=='context_for_alias');scope={};exec(compile(ast.Module(body=[fn],type_ignores=[]),'<context>','exec'),scope)
  for alias in ['qwen-coder','qwen-coder-eval','qwen-coder-eval-27b']:
   configured=eval(compile(ast.Expression(setting),'<agent>','eval'),{'model':alias+':latest'});self.assertGreaterEqual(configured,16384);self.assertEqual(configured,scope['context_for_alias'](alias))
