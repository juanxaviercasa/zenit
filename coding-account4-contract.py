import sys,unittest,random
sys.path.insert(0,'/workspace')
from ports import normalize_ports
class Contract(unittest.TestCase):
 def test_sorted_unique(self):self.assertEqual(normalize_ports([443,80,443,1,65535]),[1,80,443,65535])
 def test_tuple_empty(self):self.assertEqual(normalize_ports(()),[])
 def test_list_empty(self):self.assertEqual(normalize_ports([]),[])
 def test_no_mutation(self):
  data=[9,2,9];self.assertEqual(normalize_ports(data),[2,9]);self.assertEqual(data,[9,2,9])
 def test_invalid_container(self):
  for v in [None,{},'80',80,True,{80},iter([80])]:
   with self.subTest(v=type(v).__name__),self.assertRaises(ValueError):normalize_ports(v)
 def test_invalid_elements(self):
  for v in [True,False,0,-1,65536,1.0,'80',None,[],float('nan')]:
   with self.subTest(v=repr(v)),self.assertRaises(ValueError):normalize_ports([80,v])
 def test_random_inputs(self):
  r=random.Random(816)
  for _ in range(100):
   data=[r.randint(1,65535) for _ in range(r.randint(0,50))];self.assertEqual(normalize_ports(data),sorted(set(data)))
unittest.main()
