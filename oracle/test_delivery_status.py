import unittest
from delivery_status import delivery_failure
class StatusTests(unittest.TestCase):
 def test_only_fixed_codes_are_public(self):
  self.assertIn('sin crear archivos',delivery_failure('no_files'))
  self.assertIn('contexto',delivery_failure('context_too_small').lower())
  for value in ['Bearer private-token','RuntimeError: private',None]:self.assertIsNone(delivery_failure(value))
