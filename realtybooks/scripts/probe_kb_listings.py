"""Inspect public property-list GET requests and their displayed field names."""
from pathlib import Path
import requests,json,re
from bs4 import BeautifulSoup
OUT=Path(__file__).resolve().parents[1]/'data'/'sources';s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
s.get('https://kbland.kr/map',timeout=40);out=[]
for src in ['https://kbland.kr/chunk-common.426a2828dca990b33a81.js','https://kbland.kr/pc.426a2828dca990b33a81.js']:
 text=s.get(src,timeout=40).text;contexts=[]
 for token in ['"/land-property"','stutCdFilter','단지기본일련번호','propList']:
  for m in list(re.finditer(re.escape(token),text))[:3]:contexts.append({'token':token,'context':text[max(0,m.start()-170):m.end()+250]})
 out.append({'source':src,'contexts':contexts})
params={'단지기본일련번호':'4656','거래종류구분':'1','물건종별구분':'01','현재페이지':'1','페이지갯수':'50'}
for endpoint in ['/land-property','/land-property/propList/stutCdFilter']:
 try:
  r=s.get('https://api.kbland.kr'+endpoint,params=params,headers={'Referer':'https://kbland.kr/map'},timeout=40);row={'url':r.url,'status':r.status_code,'bytes':len(r.content)}
  if r.status_code==200 and 'json' in r.headers.get('Content-Type',''):
   d=r.json();row['keys']=list(d);body=d.get('dataBody',{});row['bodyKeys']=list(body) if isinstance(body,dict) else None
   body=body.get('data',body) if isinstance(body,dict) else body;row['dataKeys']=list(body)[:70] if isinstance(body,dict) else None
   if isinstance(body,list):row['count']=len(body);body=body[0] if body else {}
   if isinstance(body,dict):
    for key,value in body.items():
     if isinstance(value,list) and value and isinstance(value[0],dict):row['listKey']=key;row['count']=len(value);body=value[0];break
    row['recordKeys']=list(body);row['publicPriceFields']={k:v for k,v in body.items() if any(x in k for x in ['금액','가격','매매','전용','공급','층','세대','면적','매물일련번호']) and not re.search('전화|연락|개인|회원|사용자|사업자|담당|중개',k)}
  out.append(row)
  if r.status_code in [401,403,429]:break
 except Exception as e:out.append({'endpoint':endpoint,'error':str(e)[:160]})
(OUT/'kb-listing-contracts.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8');print('Public KB listing request inspected',flush=True)
