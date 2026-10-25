"""Preparation control-flow tests; no network requests or model weights."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import media_engine

class PreparationTest(unittest.TestCase):
    def test_startup_failure_stops_before_weight_conversion(self):
        commands, stages, processes = [], [], []
        def command(args, timeout=600):
            commands.append(args)
            if '--quick-test-for-ci' in args:
                import ast
                tree = ast.parse(args[2])
                imports = [alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names]
                self.assertNotIn('torch', imports, 'ComfyUI must configure CUDA allocator before importing torch')
                raise RuntimeError('synthetic ComfyUI startup failure')
        with tempfile.TemporaryDirectory() as root:
            with patch.object(media_engine, 'PROFILE', 'image'), patch.object(media_engine, 'ROOT', Path(root)):
                with self.assertRaisesRegex(RuntimeError, 'startup failure'):
                    media_engine.prepare(command, processes, lambda: None, stages.append)
        self.assertTrue(any('--quick-test-for-ci' in args for args in commands))
        self.assertFalse(any('convert_t5()' in str(args) for args in commands))
        self.assertFalse(processes)
        self.assertTrue(any('antes de convertir' in stage for stage in stages))

if __name__ == '__main__':
    unittest.main()
