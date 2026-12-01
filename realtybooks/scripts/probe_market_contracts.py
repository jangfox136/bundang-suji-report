"""Inspect published request metadata for anonymous property search."""
from pathlib import Path
from urllib.parse import urljoin
import requests,json,re
from bs4 import BeautifulSoup
OUT=Path(__file__).resolve().parents[1]/'data'/'sources';s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
results=[]
url='https://static.hogangnono.com/dist/261201.1/ad76b5be0a/web/desktop.js';text=s.get(url,timeout=40).text
for endpoint in ['/api/v2/items/apt/list','/api/v2/items/{itemId}','/api/v2/apts/{aptHash}/items']:
 marker='path:"'+endpoint+'"';i=text.find(marker);snippet=text[i:i+11000];stop=snippet.find('this.requestMaker',len(marker));snippet=snippet[:stop] if stop>0 else snippet[:5000]
 fields=[]
 for match in re.finditer(r'\{name:"([^"]+)",required:(![01]).{0,160}?description:"((?:\\.|[^"\\])*)"',snippet):fields.append({'name':match[1],'required':match[2]=='!0','description':match[3][:240]})
 results.append({'source':url,'endpoint':endpoint,'fields':fields})
url='https://hogangnono.com/api/v2/items/apt/list'
params={'tradeTypes':'0','areaNo':'0','aptHash':'5d3f8','start':'0','count':'100','isDanjiDetail':'true'}
r=s.get(url,params=params,timeout=40);row={'url':r.url,'status':r.status_code}
try:
 d=r.json();row['keys']=list(d);row['message']=d.get('message');value=d.get('data') or {};row['dataKeys']=list(value) if isinstance(value,dict) else None
 if isinstance(value,dict):
  for k,v in value.items():
   if isinstance(v,list) and v and isinstance(v[0],dict):row['listKey']=k;row['itemKeys']=list(v[0]);row['sample']={a:b for a,b in v[0].items() if a in ['itemId','tradeType','deposit','rent','sizeM2','sizeContractM2','itemSource','itemStatus','floorPlan','areaType','danjiRoomType','floor']};row['count']=len(v);break
except ValueError:pass
results.append(row)
url='https://kbland.kr/se/c/4656';r=s.get(url,timeout=40);soup=BeautifulSoup(r.text,'html.parser');contexts=[]
for sc in soup.select('script[src]'):
 src=urljoin(url,sc['src'])
 if any(x in src for x in ['polyfills','webpack','main-app','1dd3208c']):continue
 js=s.get(src,timeout=40);js.raise_for_status();text=js.text
 for token in ['/complex/main','/complexComm/hscmList','baseURL:','land-complex','단지기본일련번호']:
  for m in list(re.finditer(re.escape(token),text))[:2]:contexts.append({'source':src,'token':token,'context':text[max(0,m.start()-120):m.end()+160]})
results.append({'provider':'KB','requestContexts':contexts[:24]})
(OUT/'market-contracts-probe.json').write_text(json.dumps(results,ensure_ascii=False),encoding='utf-8');print('Published property request metadata inspected',flush=True)
