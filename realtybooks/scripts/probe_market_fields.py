"""Read public price labels and KB client route names, without people/contacts."""
from pathlib import Path
from urllib.parse import urljoin
import requests,json,re
from bs4 import BeautifulSoup
OUT=Path(__file__).resolve().parents[1]/'data'/'sources';s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
result=[]
url='https://hogangnono.com/api/v2/apts/5d3f8/items';d=s.get(url,timeout=40).json()['data']['aptItems'][0]
safe={k:v for k,v in d.items() if k in ['itemSource','itemStatus','tradeType','deposit','rent','sizeM2','sizeContractM2','danjiRoomType','danjiRoomTypeId','itemId','floorPlan','areaHoId']}
result.append({'url':url,'propertyFields':safe})
url='https://hogangnono.com/api/v2/items/253684'
r=s.get(url,params={'itemSource':d.get('itemSource')},timeout=40);entry={'url':r.url,'status':r.status_code}
try:
 body=r.json();entry['keys']=list(body);value=body.get('data',{})
 if isinstance(value,dict):entry['propertyKeys']=list(value);entry['propertyFields']={k:v for k,v in value.items() if k in ['deposit','rent','price','tradeType','tradeTypeName','sizeM2','sizeContractM2','danjiRoomType','priceUnit','itemSource']}
 if r.status_code!=200:entry['message']=str(body.get('message',''))[:180]
except ValueError:pass
result.append(entry)
url='https://static.hogangnono.com/dist/261201.1/ad76b5be0a/web/desktop.js';text=s.get(url,timeout=40).text
contexts=[]
for m in re.finditer('매매',text):
 snippet=text[max(0,m.start()-100):m.end()+100]
 if 'tradeType' in snippet:contexts.append(snippet)
result.append({'url':url,'saleTypeContexts':contexts[:4]})
url='https://kbland.kr/se/c/4656';r=s.get(url,timeout=40);soup=BeautifulSoup(r.text,'html.parser');scripts=[urljoin(url,x['src']) for x in soup.select('script[src]') if '/_next/' in x['src']];paths=set();api_hosts=set()
for script in scripts:
 if any(x in script for x in ['polyfills','webpack','main-app','1dd3208c']):continue
 js=s.get(script,timeout=40);js.raise_for_status();text=js.text
 paths.update(re.findall(r'["\'](/[^"\'\s]{0,140}(?:complex|Complex|mamul|sale|Sale|region|Region)[^"\'\s]{0,100})["\']',text))
 api_hosts.update(re.findall(r'https://[a-zA-Z0-9.-]*kbland[^"\'\s/]*',text))
result.append({'url':url,'apiHosts':sorted(api_hosts),'publicRouteNames':sorted(paths)[:100],'nextDataMarkers':{k:k in r.text for k in ['__NEXT_DATA__','dehydratedState','complexInfo','mamulList','saleList']}})
(OUT/'market-fields-probe.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8');print('Public field inspection saved',flush=True)
