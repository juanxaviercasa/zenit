import ast,json,sys,subprocess,tempfile,pathlib,re
report=[]
checks={
'stable_unique': '''assert stable_unique([])==[]
a=[3,1,3,2,1]; assert stable_unique(a)==[3,1,2] and a==[3,1,3,2,1]
assert stable_unique(['a','b','a','c'])==['a','b','c']
assert stable_unique([0,0,-1,-1])==[0,-1]
''',
'merge_intervals': '''assert merge_intervals([])==[]
a=[[5,7],[1,3],[3,5]]; assert merge_intervals(a)==[[1,7]], 'incorrect merge result'; assert a==[[5,7],[1,3],[3,5]], 'input list was mutated'
assert merge_intervals([[1,10],[2,3],[12,14]])==[[1,10],[12,14]]
assert merge_intervals([[-4,-2],[-2,0],[4,4]])==[[-4,0],[4,4]]
''',
'parse_ports': '''assert parse_ports('')==[] and parse_ports('  ')==[]
assert parse_ports('80,443,8000-8002,80')==[80,443,8000,8001,8002]
assert parse_ports(' 3 - 5 , 1 , 5 ')==[1,3,4,5]
assert parse_ports('1,65535')==[1,65535]
for bad in ['0','65536','3-1','1,,2',',80','80,','abc','1-2-3','-1','2.5']:
 try: parse_ports(bad)
 except ValueError: pass
 else: raise AssertionError('invalid input accepted: '+bad)
'''}
for item in json.load(open(sys.argv[1])):
 text=item['answer'];blocks=re.findall(r'```(?:python)?\s*\n(.*?)```',text,re.S);code=blocks[0] if blocks else text
 try:
  tree=ast.parse(code)
  if any(not isinstance(n,ast.FunctionDef) or n.decorator_list for n in tree.body):raise ValueError('Only function definitions accepted')
  for n in ast.walk(tree):
   if isinstance(n,(ast.Import,ast.ImportFrom,ast.Global,ast.Nonlocal)) or isinstance(n,ast.Name) and n.id.startswith('__') or isinstance(n,ast.Attribute) and n.attr not in {'append','extend','sort','copy','get','items','strip','lower','replace','split','join','isdigit','isdecimal','update','add','fromkeys','isspace','keys','values','count','index','pop','remove','insert','discard','lstrip','rstrip'}:raise ValueError('Unsupported capability in generated code')
  runner="import resource\nresource.setrlimit(resource.RLIMIT_CPU,(3,3))\nresource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))\nb={'len':len,'range':range,'list':list,'dict':dict,'set':set,'tuple':tuple,'sorted':sorted,'enumerate':enumerate,'zip':zip,'map':map,'filter':filter,'sum':sum,'min':min,'max':max,'int':int,'str':str,'isinstance':isinstance,'any':any,'all':all,'bool':bool,'ValueError':ValueError,'AssertionError':AssertionError}\ng={'__builtins__':b}\nexec(compile("+repr(code)+",'<candidate>','exec'),g)\nexec(compile("+repr(checks[item['id']])+",'<checks>','exec'),g)\n"
  with tempfile.TemporaryDirectory() as d:
   r=subprocess.run([sys.executable,'-I','-c',runner],cwd=d,env={'PATH':'/usr/bin:/bin'},capture_output=True,text=True,timeout=5)
  report.append({'id':item['id'],'passed':r.returncode==0,'detail':r.stderr[-600:]})
 except Exception as e:report.append({'id':item['id'],'passed':False,'detail':str(e)})
print(json.dumps(report,indent=2))
