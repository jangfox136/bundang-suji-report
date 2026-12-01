"""Fetch public KB complex/type records without retaining contact information."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from concurrent.futures import ThreadPoolExecutor,as_completed
from difflib import SequenceMatcher
import requests,json,re,time,threading
ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'data'/'sources';API='https://api.kbland.kr/land-complex'
TZ=timezone(timedelta(hours=9));NOW=datetime.now(TZ).isoformat(timespec='seconds')
codes=dict(zip(['분당동','수내동','정자동','율동','서현동','이매동','야탑동','판교동','삼평동','백현동','금곡동','궁내동','동원동','구미동','운중동','대장동','석운동','하산운동'],['4113510100','4113510200','4113510300','4113510400','4113510500','4113510600','4113510700','4113510800','4113510900','4113511000','4113511100','4113511200','4113511300','4113511400','4113511500','4113511600','4113511700','4113511800']))
manifest=json.loads((ROOT/'data/manifest.json').read_text(encoding='utf-8'));registry=manifest['complexes'];UA='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
def norm(value):return re.sub('[^가-힣a-z0-9]','',re.sub('아파트|마을|분당|성남|단지','',str(value).lower()).replace('아이파크','ipark'))
def clean(value):
 if isinstance(value,list):return [clean(x) for x in value]
 if isinstance(value,dict):return {k:clean(v) for k,v in value.items() if not re.search('전화|연락|담당|사업자|이메일|팩스|대출|사용자|회원|대표자|닉네임|user|author|broker|agent|writer',k,re.I)}
 return value
lock=threading.Lock();last=[0.0];halt=threading.Event()
def fetch(session,path,params):
 if halt.is_set():raise RuntimeError('Public service access limit observed; stopping requests')
 with lock:
  gap=.4-(time.monotonic()-last[0])
  if gap>0:time.sleep(gap)
  last[0]=time.monotonic()
 r=session.get(API+path,params=params,headers={'Referer':'https://kbland.kr/'},timeout=45,allow_redirects=False)
 if r.status_code in [401,403,429]:halt.set()
 r.raise_for_status();payload=r.json();body=payload.get('dataBody')
 if not isinstance(body,dict) or 'data' not in body:raise ValueError('Public KB response missing dataBody.data')
 return body['data'],r.url
session=requests.Session();session.headers['User-Agent']=UA;targets={};discovery=[];errors=[]
for dong,code in codes.items():
 try:
  rows,url=fetch(session,'/complexComm/hscmList',{'법정동코드':code,'읍면동코드':code})
  if not isinstance(rows,list):raise ValueError('Expected public complex list')
  discovery.append({'legalDong':dong,'sourceUrl':url,'rows':len(rows)})
  peers=[c for c in registry if c['legalDong']==dong]
  for row in rows:
   if not str(row.get('법정동코드','')).startswith('41135'):continue
   name=row.get('단지명','');score=max((SequenceMatcher(None,norm(name),norm(a)).ratio() for c in peers for a in c['aliases']),default=0)
   if score>=.38:targets[str(row['단지기본일련번호'])]=(dong,name)
 except Exception as e:errors.append({'legalDong':dong,'error':str(e)[:160]})
print('Public KB discovery:',len(targets),'candidate complexes',flush=True);rows=[]
def collect(item):
 key,(dong,name)=item;s=requests.Session();s.headers['User-Agent']=UA
 main,url=fetch(s,'/complex/main',{'단지기본일련번호':key});types,type_url=fetch(s,'/complex/typInfo',{'단지기본일련번호':key})
 if str(main.get('단지기본일련번호'))!=key or not str(main.get('법정동코드','')).startswith('41135'):raise ValueError('Public KB object identity/district mismatch')
 return {'id':key,'name':main.get('단지명'),'legalDong':dong,'address':main.get('구주소'),'roadAddress':main.get('신주소'),'households':main.get('총세대수'),'coordinates':[float(main['wgs84경도']),float(main['wgs84위도'])] if main.get('wgs84경도') and main.get('wgs84위도') else None,'sourceUrl':'https://kbland.kr/se/c/'+key,'dataSourceUrl':url,'typeSourceUrl':type_url,'checkedAt':datetime.now(TZ).isoformat(timespec='seconds'),'main':clean(main),'types':clean(types if isinstance(types,list) else [])}
def checkpoint():
 (SRC/'kb-public.json').write_text(json.dumps({'source':'https://kbland.kr','collectedAt':NOW,'discovery':discovery,'targetCount':len(targets),'rows':rows,'errors':errors},ensure_ascii=False,separators=(',',':')),encoding='utf-8')
with ThreadPoolExecutor(max_workers=3) as pool:
 futures={pool.submit(collect,item):item[0] for item in targets.items()}
 for future in as_completed(futures):
  try:rows.append(future.result())
  except Exception as e:errors.append({'id':futures[future],'error':str(e)[:160]})
  if (len(rows)+len(errors))%20==0:print('KB public complexes:',len(rows),'errors:',len(errors),flush=True);checkpoint()
checkpoint();print('Saved',len(rows),'KB public complexes;',sum(len(r['types']) for r in rows),'type records',flush=True)
