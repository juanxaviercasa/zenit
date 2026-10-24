"""Bounded text extraction. Input and output are passed through a short-lived process."""
import io
import re
import json
import sys

def extract_document(raw, kind):
    """Bounded text extraction. No macros, external relationships or document code."""
    if kind == 'pdf':
        from pypdf import PdfReader
        if not raw.startswith(b'%PDF-'):
            raise ValueError('El archivo no tiene un encabezado PDF válido.')
        reader = PdfReader(io.BytesIO(raw), strict=False)
        if reader.is_encrypted and not reader.decrypt(''):
            raise ValueError('El PDF está protegido con contraseña.')
        if len(reader.pages) > 100:
            raise ValueError('El PDF supera el límite de 100 páginas.')
        parts = []
        for number, page in enumerate(reader.pages):
            parts.append(f'[Página {number+1}]\n' + (page.extract_text() or ''))
            if sum(map(len, parts)) > 60000:
                break
        text = '\n\n'.join(parts)
        if not any((part.split('\n', 1)[-1]).strip() for part in parts):
            raise ValueError('El PDF no contiene texto extraíble. Los escaneos necesitan OCR, todavía no conectado.')
    elif kind in ('docx', 'pptx'):
        import zipfile
        import xml.etree.ElementTree as ET
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries = archive.infolist()
            if len(entries) > 2000 or sum(info.file_size for info in entries) > 30000000:
                raise ValueError('El documento contiene demasiados datos descomprimidos.')
            names = ['word/document.xml'] if kind == 'docx' else sorted(
                [name for name in archive.namelist() if re.fullmatch(r'ppt/slides/slide[0-9]+\.xml', name)],
                key=lambda name: int(re.search(r'slide([0-9]+)', name).group(1)))
            if len(names) > 100:
                raise ValueError('La presentación supera 100 diapositivas.')
            parts = []
            for number, name in enumerate(names):
                data = archive.read(name)
                if b'<!DOCTYPE' in data or b'<!ENTITY' in data:
                    raise ValueError('El documento contiene XML no permitido.')
                root = ET.fromstring(data)
                if kind == 'docx':
                    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
                    parts.append('\n'.join(''.join(p.itertext()) for p in root.findall('.//w:p', ns)))
                else:
                    ns = {'a': 'http://schemas.openxmlformats.org/drawingml/2006/main'}
                    parts.append('[Diapositiva '+str(number+1)+']\n'+'\n'.join(p.text or '' for p in root.findall('.//a:t', ns)))
            text = '\n\n'.join(parts)
    else:
        raise ValueError('Formato de documento no permitido.')
    if not text.strip():
        raise ValueError('El documento no contiene texto extraíble.')
    return {'text': text[:60000], 'truncated': len(text) > 60000, 'characters': min(len(text), 60000)}

if __name__ == "__main__":
    print(json.dumps(extract_document(sys.stdin.buffer.read(), sys.argv[1])))
