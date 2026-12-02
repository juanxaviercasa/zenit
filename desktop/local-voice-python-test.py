import importlib.util,unittest
spec=importlib.util.spec_from_file_location('voice','local-voice.py');voice=importlib.util.module_from_spec(spec);spec.loader.exec_module(voice)
class VoiceValidation(unittest.TestCase):
 def test_reject_before_models(self):
  for value in [None,{}, {'kind':'speak','text':''},{'kind':'speak','text':'x'*3001},{'kind':'transcribe','audio':'!invalid!'}]:
   with self.assertRaises((ValueError,TypeError)):voice.run(value)
if __name__=='__main__':unittest.main()
