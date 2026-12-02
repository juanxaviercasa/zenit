import ast,pathlib,json
root=pathlib.Path(__file__).resolve().parents[3];code=(root/'outputs/coder14-deduplicate.py').read_text()
if len(code)>4000:raise ValueError('Código demasiado largo')
tree=ast.parse(code);allowed=(ast.Module,ast.FunctionDef,ast.arguments,ast.arg,ast.Return,ast.Call,ast.Name,ast.Load)
for node in ast.walk(tree):
 if not isinstance(node,allowed):raise ValueError('Nodo no permitido: '+type(node).__name__)
 if isinstance(node,ast.Call) and (not isinstance(node.func,ast.Name) or node.func.id not in ('sorted','set')):raise ValueError('Llamada no permitida')
 if isinstance(node,ast.FunctionDef) and (node.name!='deduplicate' or node.decorator_list or node.returns or len(node.args.args)!=1 or node.args.defaults):raise ValueError('Definición no permitida')
 if isinstance(node,ast.Name) and node.id not in ('sorted','set','values'):raise ValueError('Nombre no permitido')
namespace={'__builtins__':{'sorted':sorted,'set':set}};exec(compile(tree,'generated-pure-function','exec'),namespace)
cases=[([],[]),([3,1,3,2],[1,2,3]),([-1,0,-1],[-1,0]),(['b','a','b'],['a','b'])]
for source,expected in cases:assert namespace['deduplicate'](source)==expected
(root/'outputs/coder14-functional-result.json').write_text(json.dumps({'passed':True,'cases':len(cases),'scope':'Función pura restringida por AST, no valida proyectos completos.'},indent=2));print('4 casos funcionales aprobados')
