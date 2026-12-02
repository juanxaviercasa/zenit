#!/usr/bin/env python3
"""Install standalone Google platform-tools, retaining adb and its libraries only."""
import hashlib,io,json,os,platform,subprocess,urllib.request,zipfile
from pathlib import Path,PurePosixPath

def main():
    system=platform.system();name={'Linux':'linux','Windows':'windows','Darwin':'darwin'}.get(system)
    if not name:raise SystemExit('Sistema no compatible con este instalador.')
    url='https://dl.google.com/android/repository/platform-tools-latest-'+name+'.zip'
    request=urllib.request.Request(url,headers={'User-Agent':'JARVIS-Mobile-Installer/1'})
    chunks=[];size=0
    with urllib.request.urlopen(request,timeout=45) as response:
        while True:
            chunk=response.read(1024*1024)
            if not chunk:break
            size+=len(chunk)
            if size>40000000:raise SystemExit('La descarga supera el límite de 40 MB.')
            chunks.append(chunk)
    raw=b''.join(chunks);root=Path(__file__).with_name('tools');root.mkdir(mode=0o700,exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for member in archive.infolist():
            path=PurePosixPath(member.filename)
            if path.is_absolute() or '..' in path.parts or not path.parts or path.parts[0]!='platform-tools':raise SystemExit('Ruta inesperada en el paquete oficial.')
            allowed=path.name in ('adb','adb.exe','AdbWinApi.dll','AdbWinUsbApi.dll','source.properties','NOTICE.txt') or path.name.endswith(('.so','.dylib'))
            if member.is_dir() or not allowed:continue
            if member.file_size>25000000:raise SystemExit('Archivo inesperadamente grande.')
            target=root/Path(*path.parts);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(archive.read(member));target.chmod(0o755 if path.name=='adb' else 0o644)
    executable=root/'platform-tools'/('adb.exe' if system=='Windows' else 'adb')
    version=subprocess.run([str(executable),'version'],capture_output=True,text=True,timeout=10,check=True).stdout.strip()
    (root/'mobile-tools.json').write_text(json.dumps({'source':url,'archiveSha256':hashlib.sha256(raw).hexdigest(),'version':version},indent=2))
    print(version);print('Solo herramientas de conexión; Android Studio no se instaló.')
if __name__=='__main__':main()
