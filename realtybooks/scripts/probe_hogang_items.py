"""Inspect public item price labels, never contact or author data."""
from pathlib import Path
import requests,json,re
from bs4 import BeautifulSoup
OUT=Path(__file__).resolve().parents[1]/'data'/'sources';s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
result=[]
for url in ['https://hogangnono.com/api/v2/apts/5d3f8/items','https://hogangnono.com/api/v2/items/253684','https://kbland.kr/se/c/4656','https://jangfox136.github.io/bundang-suji-report/realtybooks/']:
 try:
  r=s.get(url,timeout=40);item={'url':url,'status':r.status_code,'contentType':r.headers.get('Content-Type'),'bytes':len(r.content)}
  if r.status_code==200 and 'json' in r.headers.get('Content-Type',''):
   d=r.json();d=d.get('data',d) if isinstance(d,dict) else d;item['keys']=list(d) if isinstance(d,dict) else None
   if isinstance(d,dict) and 'aptItems' in d:d=d['aptItems'][0] if d['aptItems'] else {}
   if isinstance(d,dict):item['propertyKeys']=list(d);item['propertyFields']={k:v for k,v in d.items() if k in ['itemId','tradeType','tradeTypeName','deposit','rent','floor','area','exclusiveArea','privateArea','supplyArea','roomType','priceUnit','areaType','exclusiveSpace','publicSpace','publicArea','privateSpace']}
  elif r.status_code==200:
   soup=BeautifulSoup(r.text,'html.parser');item['title']=soup.title.get_text() if soup.title else None;item['scripts']=[x.get('src') for x in soup.select('script[src]')][:15]
  result.append(item)
 except Exception as e:result.append({'url':url,'error':str(e)[:150]})
url='https://static.hogangnono.com/dist/261201.1/ad76b5be0a/web/desktop.js'
try:
 text=s.get(url,timeout=40).text
 mapping=[]
 for m in re.finditer(r'.{0,90}(?:label|text|name):["\']매매["\'].{0,90}',text):
  values=re.findall(r'(?:value|tradeType|id):([012])',m[0])
  if values:mapping.append({'label':'매매','nearbyValues':values})
 result.append({'url':url,'publicSaleEnumHints':mapping[:6],'itemRouteTemplates':sorted(set(re.findall(r'["\'](/api/v2/items[^"\'\s]{0,100})["\']',text)))[:15]})
except Exception as e:result.append({'url':url,'error':str(e)[:150]})
(OUT/'hogang-items-probe.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
print([(x['url'],x.get('status')) for x in result],flush=True)
