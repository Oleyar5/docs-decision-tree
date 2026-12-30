"""Bounded original HTML observations and optional SDK acquisition."""
from __future__ import annotations
from datetime import datetime,timezone
import hashlib,json,os,re
from pathlib import Path
from urllib.parse import urlsplit
from bs4 import BeautifulSoup
from nstdata_ai_crawl import NstDataClient,ScrapeRequestDto
MAX_BYTES=2*1024*1024
MAX_PAGES=10
def read_bytes(path):
    with Path(path).open('rb') as stream:raw=stream.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError('input exceeds local 2 MiB cap')
    return raw
def read_json(path):return json.loads(read_bytes(path).decode('utf-8','strict'))
def dump(path,value):
    with Path(path).open('x',encoding='utf-8') as stream:json.dump(value,stream,ensure_ascii=True,allow_nan=False,indent=2);stream.write('\n')
def digest(raw):return hashlib.sha256(raw).hexdigest()
def output_dir(path):
    path=Path(path);path.mkdir(parents=True,exist_ok=False);return path
def public_url(value):
    if not isinstance(value,str) or len(value)>1000:raise ValueError('expected an explicit public URL')
    u=urlsplit(value)
    if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment or any(c.isspace() for c in value):raise ValueError('use an authorized public HTTPS URL without credentials, query or fragment')
    return value
def safe_file(root,relative):
    if not isinstance(relative,str) or Path(relative).is_absolute():raise ValueError('use a relative observation path')
    root=Path(root).resolve();path=(root/relative).resolve()
    if not path.is_relative_to(root):raise ValueError('observation path escapes the manifest directory')
    return path
def accepted_state(status,success,http_status,truncated):return status=='completed' and success is True and type(http_status) is int and 200<=http_status<300 and truncated is False
def load_pages(path):
    path=Path(path);m=read_json(path)
    if not isinstance(m,dict) or not isinstance(m.get('pages'),list) or not 1<=len(m['pages'])<=MAX_PAGES:raise ValueError('manifest needs 1 to 10 page observations')
    accepted=[];withheld=[]
    for page in m['pages']:
        if not isinstance(page,dict):raise ValueError('page observation must be an object')
        url=public_url(page.get('url'))
        if not accepted_state(page.get('task_status'),page.get('success'),page.get('http_status'),page.get('truncated')):
            withheld.append({'url':url,'reason':'failed, unknown, or truncated observation'});continue
        try:
            raw=read_bytes(safe_file(path.parent,page.get('html')))
            if not raw:raise ValueError('empty HTML')
            accepted.append({'url':url,'html':raw.decode('utf-8','strict'),'sha256':digest(raw)})
        except (OSError,ValueError) as exc:withheld.append({'url':url,'reason':type(exc).__name__+': HTML unavailable'})
    return m.get('origin','unspecified'),accepted,withheld
def one_text(node,selector):
    nodes=node.select(selector)
    if len(nodes)!=1:raise ValueError('expected one '+selector)
    value=nodes[0].get_text(' ',strip=True)
    if not value or len(value)>1000:raise ValueError('missing or oversized text field')
    return value
def capture_one(url,destination,client=None):
    public_url(url);out=output_dir(destination);owned=client is None
    settings={'formats':['html'],'onlyMainContent':False,'timeout':60000}
    report={'origin':'nstdata-collection','url':url,'request':settings,'status':'review','errors':[], 'captured_at':datetime.now(timezone.utc).isoformat()}
    page={'url':url,'html':'page.html','task_status':None,'success':None,'http_status':None,'truncated':None}
    try:
        if owned:
            key=os.environ.get('NSTDATA_API_KEY')
            if not key:raise ValueError('NSTDATA_API_KEY missing; no task submitted')
            client=NstDataClient(key,max_response_bytes=MAX_BYTES)
        result=client.submit_scrape_task_sync(ScrapeRequestDto(url=url,**settings));data=result.data
        code=getattr(getattr(data,'metadata',None),'statusCode',None);truncated=getattr(data,'truncated',None)
        page.update(task_status=result.status,success=result.success,http_status=code,truncated=truncated)
        report['task_id']=result.id
        if accepted_state(result.status,result.success,code,truncated):
            html=data.get_html()
            if not isinstance(html,str) or not html or len(html.encode('utf-8'))>MAX_BYTES:raise ValueError('missing or oversized HTML')
            (out/'page.html').write_text(html,encoding='utf-8');report['status']='accepted-observation';report['html_sha256']=digest(html.encode('utf-8'))
        else:report['errors'].append('failed, unknown, or truncated observation; no body accepted')
    except Exception as exc:report['errors'].append(type(exc).__name__+': capture incomplete; inspect before a new submission')
    finally:
        if owned and client is not None:client.close()
    dump(out/'capture.json',report);dump(out/'manifest.json',{'origin':'nstdata-collection','pages':[page]});return report
def script_json(value):return json.dumps(value,ensure_ascii=True,allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
