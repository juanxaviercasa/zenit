"""Opt-in inference only: fixed loopback Ollama, no tool execution or remote URLs."""
import json
import urllib.request
import pathlib

def validate_messages(messages):
    if not isinstance(messages,list) or not 1<=len(messages)<=40:
        raise ValueError('Admite de 1 a 40 mensajes')
    total=0
    for m in messages:
        if not isinstance(m,dict) or m.get('role') not in ('system','user','assistant') or not isinstance(m.get('content'),str):raise ValueError('Mensaje inválido')
        total+=len(m['content'])
    if total>16000:raise ValueError('Contexto local limitado a 16000 caracteres')
    return [{'role':m['role'],'content':m['content']} for m in messages]

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('Ollama no debe redirigir consultas')

def chat(messages,model):
    if not isinstance(model,str) or not model or len(model)>120 or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.:/' for c in model):raise ValueError('Modelo inválido')
    validated=validate_messages(messages)
    try:
        profile_file=pathlib.Path.home()/'.config/jarvis/profile.json'
        if profile_file.stat().st_size>8000:raise ValueError('Perfil demasiado grande')
        profile=json.loads(profile_file.read_text());name=profile.get('preferredName')
        if not isinstance(name,str) or len(name)>60:raise ValueError('Nombre inválido')
        catalog=json.loads(pathlib.Path(__file__).with_name('personas.json').read_text())
        persona=next((p for p in catalog if p['id']==profile.get('assistantId')),catalog[0])
        identity=('Perfil de asesoría inspirado en '+persona['name']+'. No eres esa persona ni representas sus opiniones reales. ') if persona['simulation'] else 'Te llamas Sofía. '
        hint=identity+persona['focus']+' El usuario prefiere '+json.dumps(name,ensure_ascii=False)+', docente de matemáticas y desarrollador web. Sé cercano, claro y práctico; usa su nombre con naturalidad. No inventes recuerdos ni acciones realizadas.'
        validated=[{'role':'system','content':hint}]+validated
    except (OSError,ValueError,TypeError):pass
    body={'model':model,'messages':validated,'stream':False,'keep_alive':'5m','options':{'num_ctx':4096,'num_predict':768,'temperature':0.3}}
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    req=urllib.request.Request('http://127.0.0.1:11434/api/chat',data=json.dumps(body).encode(),headers={'Content-Type':'application/json'},method='POST')
    with opener.open(req,timeout=180) as response:
        raw=response.read(100001)
    if len(raw)>100000:raise ValueError('Respuesta local demasiado grande')
    result=json.loads(raw);content=result.get('message',{}).get('content')
    if not isinstance(content,str) or not content.strip():raise ValueError('El modelo no devolvió texto')
    return {'content':content[:24000],'model':model,'evalCount':result.get('eval_count'),'evalDuration':result.get('eval_duration')}
