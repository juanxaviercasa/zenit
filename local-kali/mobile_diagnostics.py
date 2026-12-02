#!/usr/bin/env python3
"""Fixed, read-only Android checks. Never flashes, unlocks, erases or removes apps."""
import argparse,hashlib,json,os,re,shutil,subprocess
from pathlib import Path

def adb_path():
    bundled=Path(__file__).with_name('tools')/'platform-tools'/('adb.exe' if os.name=='nt' else 'adb')
    return str(bundled) if bundled.is_file() else shutil.which('adb')

def call(adb,args):
    try:
        result=subprocess.run([adb,*args],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=8,check=False)
        if result.returncode:raise RuntimeError('No se pudo leer el celular. Comprueba el cable y la autorización USB.')
        return result.stdout[:24000]
    except (OSError,subprocess.TimeoutExpired):raise RuntimeError('La conexión no respondió. Comprueba el cable y vuelve a intentarlo.') from None

def ref(serial):return hashlib.sha256(serial.encode()).hexdigest()[:12]

def parse_devices(text):
    devices=[]
    for line in text.splitlines():
        parts=line.split()
        if len(parts)<2 or line.startswith(('List of devices','*')):continue
        serial,state=parts[:2];info=dict(p.split(':',1) for p in parts[2:] if ':' in p)
        devices.append({'serial':serial,'ref':ref(serial),'state':'no_permissions' if state=='no' else state,'model':info.get('model','Android').replace('_',' ')[:120]})
        if len(devices)>=30:break
    return devices

def diagnose(adb,device):
    if device['state']!='device':raise ValueError('El teléfono debe estar encendido y autorizar la depuración USB.')
    prefix=['-s',device['serial'],'shell'];fields={
      'brand':'ro.product.manufacturer','model':'ro.product.model','device':'ro.product.device',
      'android':'ro.build.version.release','securityPatch':'ro.build.version.security_patch',
      'build':'ro.build.display.id','verifiedBoot':'ro.boot.verifiedbootstate','bootLocked':'ro.boot.flash.locked'}
    result={'deviceRef':device['ref'],'kind':'read_only','fields':{}}
    for name,prop in fields.items():result['fields'][name]=call(adb,[*prefix,'getprop',prop]).strip()[:160]
    storage=call(adb,[*prefix,'df','-k','/data']).splitlines()
    if len(storage)>1:
        values=storage[-1].split()
        if len(values)>=5 and all(v.isdigit() for v in values[1:4]):result['storage']={'totalKiB':int(values[1]),'usedKiB':int(values[2]),'freeKiB':int(values[3])}
    battery={}
    for line in call(adb,[*prefix,'dumpsys','battery']).splitlines():
        key,sep,value=line.strip().partition(':')
        if sep and key in ('level','scale','temperature','status') and re.fullmatch(r'-?\d+',value.strip()):battery[key]=int(value)
    result['battery']=battery;result['notice']='Solo lectura. No se modificó el celular ni se hizo un análisis antivirus.'
    return result

def ios_tool(name):
    bundled=Path(__file__).with_name('tools')/'ios'/'usr'/'bin'/name
    tool=str(bundled) if bundled.is_file() else shutil.which(name)
    if not tool:raise RuntimeError('Faltan las herramientas de iPhone en este equipo.')
    return tool

def ios_devices():
    identifiers=call(ios_tool('idevice_id'),['-l']).splitlines()
    devices=[]
    for identifier in identifiers[:30]:
        if not re.fullmatch(r'[A-Fa-f0-9-]{16,64}',identifier):continue
        try:
            call(ios_tool('idevicepair'),['-u',identifier,'validate'])
            state='device'
        except RuntimeError:state='trust_required'
        devices.append({'serial':identifier,'ref':ref(identifier),'state':state,'model':'iPhone / iPad','platform':'ios'})
    return devices

def diagnose_ios(device):
    if device['state']!='device':raise ValueError('Desbloquea el iPhone y autoriza la confianza en este equipo antes de revisar.')
    # Validate again immediately before reading. Never pair automatically.
    call(ios_tool('idevicepair'),['-u',device['serial'],'validate'])
    fields={'brand':'Apple'}
    for name,key in [('model','ProductType'),('ios','ProductVersion'),('build','BuildVersion')]:
        fields[name]=call(ios_tool('ideviceinfo'),['-u',device['serial'],'-s','-k',key]).strip()[:160]
    return {'kind':'read_only','platform':'ios','deviceRef':device['ref'],'fields':fields,'notice':'Solo lectura de modelo y versión de iOS. No se consultaron fotos, mensajes ni cuentas; no es un análisis antivirus.'}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['scan','diagnose','scan-ios','diagnose-ios','pair-ios']);parser.add_argument('device_ref',nargs='?');args=parser.parse_args()
    if args.action.endswith('-ios'):
        try:
            devices=ios_devices()
            if args.action=='scan-ios':
                result={'kind':'scan','platform':'ios','devices':[{k:v for k,v in d.items() if k!='serial'} for d in devices]}
            else:
                matched=[d for d in devices if d['ref']==args.device_ref]
                if len(matched)!=1:raise ValueError('El iPhone ya no está conectado. Vuelve a detectarlo.')
                if args.action=='pair-ios':
                    call(ios_tool('idevicepair'),['-u',matched[0]['serial'],'pair'])
                    result={'kind':'paired','notice':'Confianza autorizada. Pulsa Detectar iPhone para continuar.'}
                else:result=diagnose_ios(matched[0])
            print(json.dumps(result,ensure_ascii=False));return 0
        except (ValueError,RuntimeError) as error:
            print(json.dumps({'error':str(error)},ensure_ascii=False));return 1
    adb=adb_path()
    if not adb:print(json.dumps({'error':'ADB no está instalado en este equipo. Instala las herramientas móviles de JARVIS.'},ensure_ascii=False));return 1
    try:
        devices=parse_devices(call(adb,['devices','-l']))
        if args.action=='scan':
            print(json.dumps({'kind':'scan','devices':[{k:v for k,v in d.items() if k!='serial'} for d in devices],'notice':'No se lee contenido personal. Autoriza la depuración USB en el teléfono si aparece pendiente.'},ensure_ascii=False));return 0
        if not re.fullmatch(r'[a-f0-9]{12}',args.device_ref or ''):raise ValueError('Referencia del dispositivo inválida.')
        matched=[d for d in devices if d['ref']==args.device_ref]
        if len(matched)!=1:raise ValueError('El celular seleccionado ya no está conectado. Vuelve a detectarlo.')
        print(json.dumps(diagnose(adb,matched[0]),ensure_ascii=False));return 0
    except (ValueError,RuntimeError) as error:print(json.dumps({'error':str(error)},ensure_ascii=False));return 1
if __name__=='__main__':raise SystemExit(main())
