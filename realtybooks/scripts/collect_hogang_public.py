"""Collect ordinary public neighborhood/property documents, retaining no people."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from concurrent.futures import ThreadPoolExecutor,as_completed
from difflib import SequenceMatcher
import requests,json,re,time,threading
from bs4 import BeautifulSoup
from hogang_parser import property_document,data
ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'data'/'sources'
NOW=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds')
codes=dict(zip(['분당동','수내동','정자동','율동','서현동','이매동','야탑동','판교동','삼평동','백현동','금곡동','궁내동','동원동','구미동','운중동','대장동','석운동','하산운동'],['4113510100','4113510200','4113510300','4113510400','4113510500','4113510600','4113510700','4113510800','4113510900','4113511000','4113511100','4113511200','4113511300','4113511400','4113511500','4113511600','4113511700','4113511800']))
manifest=json.loads((ROOT/'data/manifest.json').read_text(encoding='utf-8'));registry=manifest['complexes'];UA='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
def norm(s):return re.sub(r'[^a-z0-9가-힣]','',re.sub(r'아파트|마을|분당|성남|단지','',s.lower()).replace('아이파크','ipark'))
halt=threading.Event();gate=threading.Lock();last=[0.0]
def request(session,url):
 if halt.is_set():raise RuntimeError('Public access limit observed; collection stopped')
 with gate:
  gap=.45-(time.monotonic()-last[0])
  if gap>0:time.sleep(gap)
  last[0]=time.monotonic()
 r=session.get(url,timeout=40)
 if r.status_code in [403,429]:halt.set()
 r.raise_for_status();return r
discovery=[];targets={};errors=[]
s=requests.Session();s.headers['User-Agent']=UA
for dong,code in codes.items():
 url=f'https://hogangnono.com/region/{code}/0/apt-list'
 try:
  soup=BeautifulSoup(request(s,url).text,'html.parser');payload=json.loads(soup.find('script',id='__HGNN_DATA__').get_text());rows=[]
  for q in payload.get('queryState',{}).get('queries',[]):
   d=q.get('state',{}).get('data') or {}
   if isinstance(d,dict) and isinstance(d.get('apts'),list):rows=d['apts'];break
  discovery.append({'legalDong':dong,'url':url,'count':len(rows)})
  peers=[c for c in registry if c['legalDong']==dong]
  for row in rows:
   name=str(row.get('name',''));key=str(row.get('id',''))
   score=max((SequenceMatcher(None,norm(name),norm(alias)).ratio() for c in peers for alias in c['aliases']),default=0)
   if re.fullmatch('[A-Za-z0-9]+',key) and score>=.38:targets[key]=(dong,name)
 except Exception as e:errors.append({'url':url,'error':str(e)[:160]})
print('Public discovery:',len(targets),'candidate property documents',flush=True)
rows=[]
def collect(item):
 key,(dong,name)=item;url='https://hogangnono.com/apt/'+key
 session=requests.Session();session.headers['User-Agent']=UA
 row=property_document(request(session,url).text,url,dong);row['collectedAt']=NOW
 endpoint=f'https://hogangnono.com/api/v2/apts/{key}/items'
 try:
  payload=request(session,endpoint).json();d=data(payload)
  row['marketObservation']={'sourceUrl':endpoint,'checkedAt':NOW,'publicItemCount':d.get('aptItemTotalCount'),'items':[{k:v for k,v in x.items() if k in ['id','itemId','tradeType','price','deposit','rent','monthlyRent','privateArea','supplyArea','sizeM2','sizeContractM2','floor','direction','updatedAt','createdAt','status','itemStatus','aptHash','areaHoId','danjiRoomType','danjiRoomTypeId']} for x in d.get('aptItems',[])],'scope':'해당 서비스의 익명 공개 매물 응답 · 전체 포털 매물 전수 아님'}
 except Exception as e:row['marketObservation']={'sourceUrl':endpoint,'checkedAt':NOW,'error':str(e)[:150]}
 return row
def checkpoint():
 (SRC/'hogang-public.json').write_text(json.dumps({'source':'https://hogangnono.com','collectedAt':NOW,'discovery':discovery,'rows':rows,'errors':errors,'targetCount':len(targets),'scope':'공개 지역 및 단지 원문 · 개인정보와 후기 원문 저장 안 함'},ensure_ascii=False,separators=(',',':')),encoding='utf-8')
with ThreadPoolExecutor(max_workers=3) as pool:
 futures={pool.submit(collect,item):item[0] for item in targets.items()}
 for future in as_completed(futures):
  try:rows.append(future.result())
  except Exception as e:errors.append({'id':futures[future],'error':str(e)[:150]})
  if (len(rows)+len(errors))%20==0:print('Public properties:',len(rows),'errors:',len(errors),flush=True);checkpoint()
checkpoint();print('Saved',len(rows),'public properties;',sum(len(r['plans']) for r in rows),'plans;',sum(r['reviewEvidence']['count'] for r in rows),'anonymous review observations',flush=True)
