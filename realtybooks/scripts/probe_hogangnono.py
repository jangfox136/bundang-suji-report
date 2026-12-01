"""Inspect ordinary public neighborhood pages, retaining property links only."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from urllib.parse import urljoin,urlparse
import requests,json,re,time
from bs4 import BeautifulSoup
OUT=Path(__file__).resolve().parents[1]/'data'/'sources'
s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
out=[]
for url in ['https://hogangnono.com/region/4113511400/0/apt-list','https://hogangnono.com/region/4113500000/0/apt-list','https://hogangnono.com/']:
 try:
  r=s.get(url,timeout=40);item={'url':url,'status':r.status_code,'finalUrl':r.url,'bytes':len(r.content)}
  if r.status_code==200:
   soup=BeautifulSoup(r.text,'html.parser');item['title']=soup.title.get_text() if soup.title else None
   item['aptLinks']=[{'url':urljoin(url,a['href']),'name':a.get_text(' ',strip=True)[:100]} for a in soup.select('a[href]') if re.match(r'/apt/[A-Za-z0-9]+',urlparse(urljoin(url,a['href'])).path)]
   item['scripts']=[{'id':x.get('id'),'type':x.get('type'),'src':x.get('src'),'size':len(x.get_text())} for x in soup.select('script')]
   item['jsonStructures']=[]
   hg=soup.find('script',id='__HGNN_DATA__')
   if hg:
    data=json.loads(hg.get_text());item['queries']=[]
    for query in data.get('queryState',{}).get('queries',[]):
     value=query.get('state',{}).get('data');item['queries'].append({'key':query.get('queryKey'),'dataType':type(value).__name__,'keys':list(value)[:35] if isinstance(value,dict) else None,'count':len(value) if isinstance(value,list) else None})
    script=next((x.get('src') for x in soup.select('script[src]') if x.get('src','').endswith('/desktop.js')),None)
    if script and not any(x.get('apiPaths') for x in out):
     js=s.get(script,timeout=40);js.raise_for_status()
     paths=sorted(set(re.findall(r'["\'](/(?:api|api2|v[123])[^"\'\s]{0,150})["\']',js.text)))
     item['apiPaths']=[x for x in paths if any(y in x.lower() for y in ['apt','region','review','search'])][:100]
   for script in soup.select('script[type="application/json"],script[type="application/ld+json"]'):
    try:data=json.loads(script.get_text())
    except ValueError:continue
    structures=[]
    def visit(value,path,depth=0):
     if depth>6 or len(structures)>80:return
     if isinstance(value,dict):
      structures.append({'path':path,'keys':list(value)[:30]})
      for k,v in value.items():
       if not re.search('user|author|profile|review|comment|story',k,re.I):visit(v,path+'.'+k,depth+1)
     elif isinstance(value,list) and value:visit(value[0],path+'[0]',depth+1)
    visit(data,'root');item['jsonStructures'].extend(structures)
  out.append(item)
 except Exception as e:out.append({'url':url,'error':str(e)[:180]})
 time.sleep(.5)
(OUT/'hogangnono-public-structure.json').write_text(json.dumps({'checkedAt':datetime.now(timezone(timedelta(hours=9))).isoformat(),'pages':out},ensure_ascii=False),encoding='utf-8')
print([(x['url'],x.get('status'),len(x.get('aptLinks',[]))) for x in out],flush=True)
