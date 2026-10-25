import os
import unittest
from unittest.mock import patch, Mock
os.environ.setdefault('JARVIS_ACCESS_KEY', 'local-test-only')
import router_server as router

TOOLS = [{'type':'function','function':{'name':'ejecutar','parameters':{'type':'object'}}}]
class ToolCompatibilityTest(unittest.TestCase):
    def test_imported_model_envelope_becomes_openai_tool_call(self):
        response=Mock();response.json.return_value={'message':{'content':'<tools>{"name":"ejecutar","arguments":{"codigo":"2+3"}}</tools>'}}
        with patch.object(router,'available_models',return_value=['qwen-coder:latest']), patch.object(router.requests,'post',return_value=response) as post:
            result=router.generate({'messages':[{'role':'user','content':'Calcula'}],'tools':TOOLS,'max_tokens':128})
        self.assertEqual(result['choices'][0]['finish_reason'],'tool_calls')
        self.assertEqual(result['choices'][0]['message']['tool_calls'][0]['function']['arguments'],'{"codigo": "2+3"}')
        self.assertEqual(post.call_args.kwargs['json']['options']['num_predict'],128)
    def test_examples_malformed_and_undeclared_tools_remain_text(self):
        for text in ['Ejemplo: <tools>{"name":"ejecutar"}</tools>', '<tools>{"name":"borrar","arguments":{}}</tools>', '<tools>{"name":"ejecutar","arguments":"codigo"}</tools>', '<tools>invalid</tools>']:
            self.assertEqual(router.textual_tool_calls(text,TOOLS),[])
        self.assertEqual(router.textual_tool_calls('<tools>{"name":"ejecutar","arguments":{}}</tools>',[]),[])

    def test_truncated_output_never_becomes_an_executable_tool_and_reports_usage(self):
        response=Mock();response.json.return_value={'message':{'content':'{"name":"ejecutar","arguments":{"codigo":"partial"}}'},'done_reason':'length','prompt_eval_count':120,'eval_count':64}
        with patch.object(router,'available_models',return_value=['qwen-coder-eval-27b:latest']),patch.object(router.requests,'post',return_value=response):
            result=router.generate({'messages':[{'role':'user','content':'Calcula'}],'tools':TOOLS})
        choice=result['choices'][0]
        self.assertEqual(choice['finish_reason'],'length')
        self.assertNotIn('tool_calls',choice['message'])
        self.assertEqual(result['usage'],{'prompt_tokens':120,'completion_tokens':64,'total_tokens':184})

class CyberProfileTest(unittest.TestCase):
    def test_specialist_uses_evidence_instructions_and_lower_temperature(self):
        response=Mock();response.json.return_value={'message':{'content':'{"argv":["pwd"],"cwd":".","timeout":30}'}}
        messages=[{'role':'user','content':'Prepara pwd'}]
        with patch.object(router,'available_models',return_value=['whiterabbit-cyber:latest']),patch.object(router.requests,'post',return_value=response) as post:
            router.generate({'messages':messages,'max_tokens':80})
        payload=post.call_args.kwargs['json'];self.assertEqual(payload['options']['temperature'],0.1)
        self.assertIn('evidencia',payload['messages'][0]['content']);self.assertEqual(messages,[{'role':'user','content':'Prepara pwd'}])

    def test_unvalidated_native_tools_are_not_forwarded(self):
        with patch.object(router,'available_models',return_value=['whiterabbit-cyber:latest']),patch.object(router.requests,'post') as post:
            with self.assertRaisesRegex(ValueError,'todavía no están validadas'):
                router.generate({'messages':[{'role':'user','content':'Revisa'}],'tools':TOOLS})
            post.assert_not_called()

class CandidateProfileTest(unittest.TestCase):
    def test_multiple_system_messages_become_one_initial_message(self):
        original=[{'role':'system','content':'Primera'},{'role':'user','content':'Objetivo'},{'role':'developer','content':'Segunda'}]
        result=router.normalize_system_messages(original)
        self.assertEqual(result,[{'role':'system','content':'Primera\n\nSegunda'},{'role':'user','content':'Objetivo'}])
        self.assertEqual(original[2]['role'],'developer')
    def test_local_command_contract_merges_injected_and_client_system_roles(self):
        response=Mock();response.json.return_value={'message':{'content':'{"argv":["pwd"],"cwd":".","timeout":30}'}}
        with patch.object(router,'available_models',return_value=['qwen-coder-eval:latest']),patch.object(router.requests,'post',return_value=response) as post:
            router.generate({'jarvis_task':'local_command','messages':[{'role':'system','content':'Reglas del conector'},{'role':'user','content':'Consulta el directorio actual'}]})
        sent=post.call_args.kwargs['json']['messages']
        self.assertEqual([m['role'] for m in sent],['system','user'])
        self.assertIn('Reglas del conector',sent[0]['content'])
        self.assertIn('No inventes rutas',sent[0]['content'])

    def test_candidate_uses_chat_thinking_switch_without_affecting_reference(self):
        for name,thinking in [('qwen-coder-eval:latest',False),('qwen-coder-eval-27b:latest',False),('qwen-coder-reference:latest',None)]:
            response=Mock();response.json.return_value={'message':{'content':'def answer(): return 42'}}
            with patch.object(router,'available_models',return_value=[name]),patch.object(router.requests,'post',return_value=response) as post:
                router.generate({'messages':[{'role':'user','content':'Escribe una función'}]})
            payload=post.call_args.kwargs['json']
            self.assertEqual(payload.get('think'),thinking)
            self.assertEqual(payload['options']['temperature'],0.2)

if __name__=='__main__':unittest.main()
