"""Bounded search against the administrator's existing private SearXNG.
Result links are returned, never fetched by this adapter.
"""
import ipaddress
import json
import os
from html.parser import HTMLParser
from urllib.parse import urlsplit, urlunsplit
import httpx

class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True); self.parts=[]; self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'):self.skip+=1
    def handle_endtag(self,tag):
        if tag in ('script','style') and self.skip:self.skip-=1
    def handle_data(self,data):
        if not self.skip:self.parts.append(data)

def plain(value,limit):
    parser=Text();parser.feed(str(value or '')[:12000]);return ' '.join(' '.join(parser.parts).split())[:limit]

def result_url(value):
    try:
        u=urlsplit(str(value));host=u.hostname
        if u.scheme not in ('https','http') or not host or u.username or u.password or u.port not in (None,80,443):return None
        if host.lower() in ('localhost','localhost.localdomain') or host.lower().endswith(('.local','.internal')):return None
        try:
            if not ipaddress.ip_address(host).is_global:return None
        except ValueError:pass
        return urlunsplit((u.scheme,u.netloc,u.path,u.query,''))[:2000]
    except (ValueError,TypeError):return None

OFFICIAL_DOMAINS={'Samsung':['samsung.com'],'Motorola':['motorola.com','lenovo.com'],'Nokia / HMD':['hmd.com','nokia.com'],'Google / Pixel':['google.com','android.com'],'Apple / iPhone':['apple.com']}

def normalize(data,allowed_domains=None):
    sources=[];seen=set()
    for item in data.get('results',[])[:50]:
        if not isinstance(item,dict):continue
        url=result_url(item.get('url'));title=plain(item.get('title'),220)
        if not url or not title or url in seen:continue
        host=urlsplit(url).hostname.lower()
        if allowed_domains and not any(host==domain or host.endswith('.'+domain) for domain in allowed_domains):continue
        seen.add(url);sources.append({'id':'S'+str(len(sources)+1),'title':title,'url':url,'snippet':plain(item.get('content'),1000),'pageOpened':False})
        if len(sources)==5:break
    return sources

async def search(query,brand=None):
    if not isinstance(query,str) or not 2<=len(query.strip())<=300 or any(ord(c)<32 for c in query):raise ValueError('Escribe una búsqueda de 2 a 300 caracteres, sin saltos de línea.')
    if brand is not None and brand not in OFFICIAL_DOMAINS:raise ValueError('Marca desconocida.')
    domains=OFFICIAL_DOMAINS.get(brand);engine_query=query.strip()
    if domains:engine_query='site:'+domains[0]+' '+engine_query
    origin=os.environ.get('JARVIS_SEARCH_URL','').rstrip('/')
    if not origin:raise RuntimeError('El buscador no está configurado.')
    async with httpx.AsyncClient(timeout=20,follow_redirects=False,trust_env=False) as client:
        async with client.stream('GET',origin+'/search',params={'q':engine_query,'format':'json','safesearch':1}) as response:
            response.raise_for_status();chunks=[];size=0
            async for part in response.aiter_bytes():
                size+=len(part)
                if size>1000000:raise RuntimeError('La respuesta del buscador supera el límite.')
                chunks.append(part)
    data=json.loads(b''.join(chunks));sources=normalize(data,domains)
    return {'query':query.strip(),'sources':sources,'partial':bool(data.get('unresponsive_engines')),'brand':brand,'notice':('Fuentes limitadas a dominios oficiales de '+brand+'. ' if brand else '')+'Extractos del buscador. Las páginas no se han abierto ni verificado completas.'}
