"""Use the public read-only property filters; never follow internal redirects."""
from pathlib import Path
import requests,json,re
OUT=Path(__file__).resolve().parents[1]/'data'/'sources';s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)';out=[]
for endpoint in ['/land-property/propList/complexFilter','/land-property/propList/stutCdFilter']:
 payload={'단지기본일련번호':4656,'법정동코드':'4113511400','물건종류':'01','거래종류':'1','거래종류구분':'1','현재페이지':1,'페이지갯수':50,'중복매물제외여부':'0'}
 r=s.post('https://api.kbland.kr'+endpoint,json=payload,headers={'Referer':'https://kbland.kr/map'},allow_redirects=False,timeout=45);row={'url':r.url,'status':r.status_code,'bytes':len(r.content)}
 if r.status_code==200 and 'json' in r.headers.get('Content-Type',''):
  d=r.json();row['keys']=list(d);body=d.get('dataBody',{});row['bodyKeys']=list(body) if isinstance(body,dict) else None;value=body.get('data',body) if isinstance(body,dict) else body;row['dataKeys']=list(value)[:60] if isinstance(value,dict) else None
  if isinstance(value,list):row['count']=len(value);value=value[0] if value else {}
  if isinstance(value,dict):
   for k,v in value.items():
    if isinstance(v,list) and v and isinstance(v[0],dict):row['listKey']=k;row['count']=len(v);value=v[0];break
   row['recordKeys']=list(value);row['propertyFields']={k:v for k,v in value.items() if any(x in k for x in ['단지기본일련번호','매물일련번호','금액','가격','전용','공급','면적','층','총건수','건수','매매','페이지']) and not re.search('중개|연락|전화|사용자|회원|담당',k)}
 out.append(row)
 if r.status_code in [401,403,429]:break
url='https://api.kbland.kr/land-complex/complex/typInfo';r=s.get(url,params={'단지기본일련번호':4656},timeout=40,allow_redirects=False);types=r.json()['dataBody']['data'];a=types[0]
out.append({'typeRecord':{k:v for k,v in a.items() if any(t in k for t in ['이미지','컨텐츠','평면','도메인','네이버'])}})
host=a.get('이미지도메인URL','');path=a.get('기본컨텐츠경로','');filename=a.get('기본평면도이미지파일명','')
if host.startswith('https://file.kbland.kr') and filename:
 image=host.rstrip('/')+'/'+str(path).strip('/')+'/'+filename;r=s.get(image,stream=True,timeout=30,allow_redirects=False);out.append({'publicImageUrl':image,'status':r.status_code,'contentType':r.headers.get('Content-Type')});r.close()
text=s.get('https://kbland.kr/pc.426a2828dca990b33a81.js',timeout=40).text
names=sorted(set(re.findall(r'["\']([^"\'\s]{0,120}(?:complexFilter|stutCdFilter|propList)[^"\'\s]{0,120})["\']',text)));out.append({'publishedFilterNames':names[:60]})
(OUT/'kb-query-probe.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8');print('Public read-only KB property queries inspected',flush=True)
