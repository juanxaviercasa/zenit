"""Exercise the actual extractor without loading inference dependencies."""
import ast
import io
from pathlib import Path
import re
import unittest
import zipfile

source = ast.parse((Path(__file__).parent.parent/'router_server.py').read_text())
function = next(node for node in source.body if isinstance(node, ast.FunctionDef) and node.name == 'extract_document')
namespace = {'io': io, 're': re}
exec(compile(ast.Module(body=[function], type_ignores=[]), 'document-extractor', 'exec'), namespace)
extract = namespace['extract_document']


class PresentationTests(unittest.TestCase):
    def pptx(self, slides):
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as archive:
            for number, xml in slides:
                archive.writestr('ppt/slides/slide'+str(number)+'.xml', xml)
        return data.getvalue()

    def test_slide_order_and_text(self):
        def slide(text):
            return '<a:root xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:t>'+text+'</a:t></a:root>'
        result = extract(self.pptx([(10, slide('Ten')), (2, slide('Two'))]), 'pptx')['text']
        self.assertLess(result.index('Two'), result.index('Ten'))
        self.assertIn('[Diapositiva 1]', result)

    def test_rejects_xml_entities(self):
        with self.assertRaises(ValueError):
            extract(self.pptx([(1, '<!DOCTYPE a><a/>')]), 'pptx')
