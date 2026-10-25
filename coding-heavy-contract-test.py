import unittest,sys,copy,io,csv,json,subprocess,random
from decimal import Decimal,ROUND_HALF_UP
from pathlib import Path
ROOT=Path(sys.argv[1]).resolve();sys.path.insert(0,str(ROOT));sys.argv=sys.argv[:1]
from money import to_cents
from stock import aggregate
from orders import quote
from csvio import parse_csv
from report import to_csv
class Contract(unittest.TestCase):
 def test_money_exact(self):
  for s,n in [('0',0),(' 001.05 ',105),('10.1',1010),('0.29',29),('9999999.99',999999999)]:self.assertEqual(to_cents(s),n)
 def test_money_rejects(self):
  for x in ['', '-1','+1','1e2','1.001','.5','1.','١',True,1,1.2,None,[]]:
   with self.subTest(x=x),self.assertRaises(ValueError):to_cents(x)
 def test_group_weighted_sorted_immutable(self):
  data=[{'sku':' Z ','quantity':2,'price_cents':125},{'sku':'A','quantity':0,'price_cents':1},{'sku':'Z','quantity':1,'price_cents':205}];before=copy.deepcopy(data)
  self.assertEqual(aggregate(data),[{'sku':'A','quantity':0,'subtotal_cents':0},{'sku':'Z','quantity':3,'subtotal_cents':455}]);self.assertEqual(data,before)
 def test_empty(self):self.assertEqual(aggregate([]),[])
 def test_bad_rows(self):
  for x in [None,{},'x',[None],[{}],[{'sku':' ','quantity':1,'price_cents':1}],[{'sku':1,'quantity':1,'price_cents':1}]]:
   with self.subTest(x=x),self.assertRaises(ValueError):aggregate(x)
 def test_integer_validation(self):
  for key in ['quantity','price_cents']:
   for x in [True,-1,1.5,'1',None]:
    data={'sku':'x','quantity':1,'price_cents':1};data[key]=x
    with self.subTest(key=key,x=x),self.assertRaises(ValueError):aggregate([data])
 def test_rounding(self):
  self.assertEqual(quote([{'sku':'x','quantity':1,'price_cents':1}],50,50),{'items':[{'sku':'x','quantity':1,'subtotal_cents':1}],'subtotal_cents':1,'discount_cents':0,'tax_cents':1,'total_cents':2})
 def test_percent_validation(self):
  for x in [True,-1,101,0.5,'5',None]:
   for key in ['discount','tax']:
    with self.subTest(x=x,key=key),self.assertRaises(ValueError):quote([],**{key:x})
 def test_many_totals(self):
  rng=random.Random(178)
  for _ in range(100):
   c,d,t=rng.randrange(10000),rng.randrange(101),rng.randrange(101)
   discounted=int((Decimal(c)*Decimal(100-d)/100).quantize(Decimal(1),rounding=ROUND_HALF_UP));tax=int((Decimal(discounted)*t/100).quantize(Decimal(1),rounding=ROUND_HALF_UP))
   q=quote([{'sku':'x','quantity':1,'price_cents':c}],d,t)
   self.assertEqual((q['subtotal_cents'],q['discount_cents'],q['tax_cents'],q['total_cents']),(c,c-discounted,tax,discounted+tax))
 def test_csv_reordered_quoted(self):
  self.assertEqual(parse_csv('price,sku,quantity\n 0.29 ,"A,blue", 2 \n'),[{'sku':'A,blue','quantity':2,'price_cents':29}])
 def test_csv_headers(self):
  self.assertEqual(parse_csv('sku,quantity,price\n'),[])
  for x in ['', 'sku,quantity\nx,1\n','sku,sku,price\nx,1,1\n','sku,quantity,price,extra\nx,1,1,2\n']:
   with self.subTest(x=x),self.assertRaises(ValueError):parse_csv(x)
 def test_csv_rows(self):
  for line in ['x,1','x,1,1,more','x,+1,1','x,-1,1','x,1.0,1','x,1,1.001',',1,1','x,1,-1','x,١,1']:
   with self.subTest(line=line),self.assertRaises(ValueError):parse_csv('sku,quantity,price\n'+line+'\n')
 def test_report_quotes(self):
  x=to_csv([{'sku':'A,blue','quantity':2,'price_cents':29},{'sku':'A,blue','quantity':1,'price_cents':30}])
  self.assertEqual(list(csv.reader(io.StringIO(x))),[['sku','quantity','subtotal_cents'],['A,blue','3','88']]);self.assertTrue(x.endswith('\n'));self.assertNotIn('\r',x)
 def test_report_empty(self):self.assertEqual(to_csv([]),'sku,quantity,subtotal_cents\n')
 def test_cli_success(self):
  p=subprocess.run([sys.executable,str(ROOT/'cli.py'),'--discount','50','--tax','50'],input='sku,quantity,price\nx,1,0.01\n',text=True,capture_output=True,timeout=10)
  self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(json.loads(p.stdout)['total_cents'],2)
 def test_cli_error(self):
  p=subprocess.run([sys.executable,str(ROOT/'cli.py')],input='sku,quantity,price\nx,-1,1\n',text=True,capture_output=True,timeout=10)
  self.assertNotEqual(p.returncode,0);self.assertTrue(p.stderr.strip());self.assertNotIn('Traceback',p.stderr)
 def test_import_cli(self):
  p=subprocess.run([sys.executable,'-c',"import cli; print('OK')"],cwd=ROOT,input='invalid',text=True,capture_output=True,timeout=10)
  self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(p.stdout.strip(),'OK')
unittest.main()
