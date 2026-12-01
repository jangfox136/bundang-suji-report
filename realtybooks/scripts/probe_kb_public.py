"""Try the published public KB complex routes with the displayed complex ID."""
from pathlib import Path
from urllib.parse import urljoin
import requests,json,re
from bs4 import BeautifulSoup
OUT=Path(__file__).resolve().parents[1]/'data'/'sources';s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
page='https://kbland.kr/se/c/4656';r=s.get(page,timeout=40);r.raise_for_status();soup=BeautifulSoup(r.text,'html.parser');out=[]
requests_to_try=[('/land-complex/complex/main',{'단지기본일련번호':'4656'}),('/land-complex/complex/typInfo',{'단지기본일련번호':'4656'}),('/land-complex/complexComm/hscmList',{'법정동코드':'4113511400','읍면동코드':'4113511400'})]
for endpoint,params in requests_to_try:
 try:
  r=s.get('https://api.kbland.kr'+endpoint,params=params,headers={'Referer':page},timeout=40);row={'url':r.url,'status':r.status_code,'contentType':r.headers.get('Content-Type'),'bytes':len(r.content)}
  if r.status_code==200 and 'json' in r.headers.get('Content-Type',''):
   d=r.json();row['keys']=list(d);body=d.get('dataBody');body=body.get('data',body) if isinstance(body,dict) else body;row['dataType']=type(body).__name__
   row['dataKeys']=list(body)[:100] if isinstance(body,dict) else None;row['count']=len(body) if isinstance(body,list) else None
   sample=body[0] if isinstance(body,list) and body else body
   if isinstance(sample,dict):row['recordKeys']=list(sample);row['propertySample']={k:v for k,v in sample.items() if any(x in k for x in ['단지명','단지기본','주소','위도','경도','면적','평면','매물','가격','매매','이미지']) and not re.search('전화|연락|담당|사업자|이메일',k)}
  out.append(row)
  if r.status_code in [401,403,429]:break
 except Exception as e:out.append({'endpoint':endpoint,'error':str(e)[:180]})
for sc in soup.select('script[src]'):
 src=urljoin(page,sc['src'])
 if any(x in src for x in ['polyfills','webpack','main-app','1dd3208c']):continue
 text=s.get(src,timeout=40).text
 paths=sorted(set(re.findall(r'["\'](/[^"\'\s]{0,150}(?:prop|Prop)[^"\'\s]{0,80})["\']',text)))
 if paths:out.append({'source':src,'propertyRouteNames':paths[:50]})
 for token in ['getComplexListUsingGET({','getComplexDetailUsingGET({','land-property','land-prop']:
  for m in list(re.finditer(re.escape(token),text))[:1]:out.append({'source':src,'requestContext':text[max(0,m.start()-80):m.end()+250]})
url='https://kbland.kr/map';r=s.get(url,timeout=40);root=BeautifulSoup(r.text,'html.parser');map_scripts=[urljoin(url,x['src']) for x in root.select('script[src]') if '.js' in x['src'] and ('kbland.kr' in x['src'] or x['src'].startswith('/'))];out.append({'mapUrl':r.url,'status':r.status_code,'scripts':map_scripts})
for src in map_scripts[:15]:
 text=s.get(src,timeout=40).text;paths=sorted(set(re.findall(r'["\'](/[^"\'\s]{0,150}(?:prop|Prop|mamul|Mamul)[^"\'\s]{0,80})["\']',text)))
 if paths:out.append({'source':src,'mapPropertyRouteNames':paths[:70]})
(OUT/'kb-public-probe.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8');print('Public KB routes inspected',flush=True)
