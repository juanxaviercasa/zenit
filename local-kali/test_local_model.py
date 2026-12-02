import unittest
from local_model import validate_messages,NoRedirect
class LocalModelTests(unittest.TestCase):
 def test_context_is_bounded_and_not_tools(self):
  self.assertEqual(validate_messages([{'role':'user','content':'hola','tools':['x']}]),[{'role':'user','content':'hola'}])
  for value in [[],[{'role':'tool','content':'run'}],[{'role':'user','content':'x'*16001}]]:
   with self.assertRaises(ValueError):validate_messages(value)
 def test_redirects_are_rejected(self):
  with self.assertRaises(ValueError):NoRedirect().redirect_request(None,None,302,'',{},'http://other')
