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

if __name__=='__main__':unittest.main()
