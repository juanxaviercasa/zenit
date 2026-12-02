import os,json,unittest
from unittest.mock import patch,Mock
os.environ.setdefault('JARVIS_ACCESS_KEY','local-test-only')
import router_server as router

def response(value):
    r=Mock();r.json.return_value={'message':{'content':value}};return r

class CommandProposalTest(unittest.TestCase):
    def test_rejects_real_observed_regressions_and_invalid_contracts(self):
        cases=[{'question':'pwd'}, {'question':'uname -r'}, {'argv':['pwd'],'cwd':'/home/user/lab','timeout':30},
               {'argv':['ls','-la'],'cwd':'.','timeout':30},
               {'argv':['pwd','cwd','.'],'cwd':'.','timeout':30},
               {'argv':['bash','-c','pwd'],'cwd':'.','timeout':30},
               {'argv':['pwd'],'cwd':'.','timeout':True},
               {'argv':['pwd'],'cwd':'.','timeout':31},
               {'argv':['pwd'],'cwd':'.','timeout':30,'question':'extra'},
               {'argv':['pwd\n'],'cwd':'.','timeout':30},[]]
        for value in cases:
            with self.subTest(value=value),self.assertRaises((ValueError,TypeError)):
                router.validate_command_proposal(json.dumps(value),'Consulta el directorio actual')
    def test_accepts_direct_proposal_or_clarification(self):
        for value in [{'argv':['/bin/pwd'],'cwd':'.','timeout':30},{'question':'¿Cuál es el objetivo autorizado?'}]:
            self.assertEqual(router.validate_command_proposal(json.dumps(value),'Consulta el directorio actual'),value)
    def test_negated_listing_does_not_disable_pwd_validation(self):
        for goal in ['Consulta el directorio de trabajo actual, sin listar archivos','Muestra el directorio actual sin mostrar los archivos']:
            with self.assertRaises(ValueError):
                router.validate_command_proposal(json.dumps({'argv':['ls'],'cwd':'.','timeout':30}),goal)
            self.assertEqual(router.validate_command_proposal(json.dumps({'argv':['pwd'],'cwd':'.','timeout':30}),goal)['argv'],['pwd'])
    def test_listing_current_directory_is_not_misclassified_as_pwd(self):
        value={'argv':['ls','-la'],'cwd':'.','timeout':30}
        self.assertEqual(router.validate_command_proposal(json.dumps(value),'Muestra los archivos del directorio actual'),value)
    def test_repairs_once_with_structured_schema(self):
        invalid=json.dumps({'argv':['ls'],'cwd':'.','timeout':30})
        valid=json.dumps({'argv':['pwd'],'cwd':'.','timeout':30})
        body={'jarvis_task':'local_command','messages':[{'role':'user','content':'Consulta el directorio actual'}]}
        with patch.object(router,'available_models',return_value=['whiterabbit-cyber:latest']),patch.object(router.requests,'post',side_effect=[response(invalid),response(valid)]) as post:
            result=router.generate(body)
        self.assertEqual(json.loads(result['choices'][0]['message']['content'])['argv'],['pwd'])
        self.assertEqual(post.call_count,2)
        self.assertEqual(post.call_args.kwargs['json']['format'],router.COMMAND_SCHEMA)
        self.assertEqual(post.call_args.kwargs['json']['options']['temperature'],0)
        self.assertEqual(len(body['messages']),1)
    def test_fails_closed_after_second_invalid_answer(self):
        with patch.object(router,'available_models',return_value=['qwen-coder:latest']),patch.object(router.requests,'post',side_effect=[response('not json'),response('{}')]) as post:
            with self.assertRaisesRegex(ValueError,'no se envió ningún comando'):
                router.generate({'jarvis_task':'local_command','messages':[{'role':'user','content':'Consulta el directorio actual'}]})
        self.assertEqual(post.call_count,2)
    def test_normal_chat_not_forced_into_command_schema(self):
        with patch.object(router,'available_models',return_value=['qwen-coder:latest']),patch.object(router.requests,'post',return_value=response('Hola')) as post:
            router.generate({'messages':[{'role':'user','content':'Hola'}]})
        self.assertNotIn('format',post.call_args.kwargs['json'])

if __name__=='__main__':unittest.main()
