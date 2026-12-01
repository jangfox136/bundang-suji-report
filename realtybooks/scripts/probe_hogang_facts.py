"""Inspect anonymous, public property routes from the site's published client."""
from pathlib import Path
from urllib.parse import urljoin
import requests,json,re,time
from bs4 import BeautifulSoup
OUT=Path(__file__).resolve().parents[1]/'data'/'sources'
s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
result=[]
def structure(value,path='root',depth=0):
 out=[]
 if depth>4:return out
 if isinstance(value,dict):
  out.append({'path':path,'keys':list(value)[:70]})
  for k,v in value.items():
   if not re.search('user|author|profile|agent|broker|seller|writer|comment',k,re.I):out+=structure(v,path+'.'+k,depth+1)
 elif isinstance(value,list) and value:out+=structure(value[0],path+'[0]',depth+1)
 return out[:80]
region='https://hogangnono.com/region/4113511400/0/apt-list'
r=s.get(region,timeout=40);r.raise_for_status();soup=BeautifulSoup(r.text,'html.parser');payload=json.loads(soup.find('script',id='__HGNN_DATA__').get_text())
for q in payload['queryState']['queries']:
 d=q['state'].get('data')
 if isinstance(d,dict) and 'apts' in d:
  result.append({'url':region,'structure':structure(d),'propertySample':[{k:v for k,v in x.items() if k in ['id','name','aptName','hash','aptHash','lat','lng','address','local3Code','totalHouseholdCount','kaptCode']} for x in d['apts'][:2]]})
urls=['https://hogangnono.com/apt/5fy3f']+[f'https://hogangnono.com/api/v2/apts/5fy3f/{route}' for route in ['simple','room-types','items','reviews/summary','reviews']]
for url in urls:
 try:
  r=s.get(url,timeout=40);item={'url':url,'status':r.status_code,'contentType':r.headers.get('Content-Type'),'bytes':len(r.content)}
  if r.status_code==200 and 'json' in r.headers.get('Content-Type',''):
   d=r.json();item['structure']=structure(d)
   if url.endswith(('room-types','simple')):item['propertySample']=str({k:v for k,v in d.items() if k in ['id','name','lat','lng','address','kaptCode']}) if isinstance(d,dict) else None
  elif r.status_code==200:
   h=BeautifulSoup(r.text,'html.parser').find('script',id='__HGNN_DATA__')
   if h:
    d=json.loads(h.get_text());item['queries']=[{'key':q.get('queryKey'),'structure':structure(q['state'].get('data'))} for q in d['queryState']['queries']]
  result.append(item)
 except Exception as e:result.append({'url':url,'error':str(e)[:150]})
 time.sleep(.4)
(OUT/'hogang-facts-probe.json').write_text(json.dumps(result,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
print([(x['url'],x.get('status'),x.get('bytes')) for x in result],flush=True)
