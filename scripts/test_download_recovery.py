import unittest,tempfile,pathlib,subprocess,os
class Recovery(unittest.TestCase):
 def test_failed_transfer_retries_without_completion_and_validated_run_is_not_repeated(self):
  script=pathlib.Path(__file__).with_name('download-local-models-v2.sh').resolve()
  with tempfile.TemporaryDirectory() as directory:
   p=pathlib.Path(directory);tool=p/'ollama';node=p/'node'
   tool.write_text('#!/bin/sh\necho "$*" >> "$JARVIS_DOWNLOAD_STATE/calls"\nif [ ! -f "$JARVIS_DOWNLOAD_STATE/partial" ]; then echo progress > "$JARVIS_DOWNLOAD_STATE/partial"; exit 7; fi\n');node.write_text('#!/bin/sh\nexit 0\n');tool.chmod(0o755);node.chmod(0o755)
   env={**os.environ,'JARVIS_OLLAMA_BIN':str(tool),'JARVIS_NODE_BIN':str(node),'JARVIS_DOWNLOAD_STATE':str(p)}
   self.assertEqual(subprocess.run(['sh',str(script)],env=env).returncode,7);self.assertFalse((p/'downloads-validated').exists());self.assertTrue((p/'partial').exists())
   self.assertEqual(subprocess.run(['sh',str(script)],env=env).returncode,0);self.assertTrue((p/'downloads-validated').exists());calls=(p/'calls').read_text()
   self.assertEqual(subprocess.run(['sh',str(script)],env=env).returncode,0);self.assertEqual(calls,(p/'calls').read_text())
if __name__=='__main__':unittest.main()
