"""One ordinary anonymous request per public provider route; never bypass a denial."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import requests,json,re
OUT=Path(__file__).resolve().parents[1]/'data'/'sources'
s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
urls=['https://new.land.naver.com/complexes?ms=37.34,127.11,15&a=APT&b=A1','https://new.land.naver.com/api/regions/complexes?cortarNo=4113511400&realEstateType=APT&order=','https://hogangnono.com/']
out=[]
for url in urls:
 try:
  r=s.get(url,timeout=35);item={'url':url,'status':r.status_code,'contentType':r.headers.get('Content-Type'),'bytes':len(r.content),'finalUrl':r.url}
  if r.status_code==200 and 'json' in r.headers.get('Content-Type',''):
   d=r.json();item['keys']=list(d) if isinstance(d,dict) else ['array']
   rows=d.get('complexList',[]) if isinstance(d,dict) else []
   item['complexes']=[{k:v for k,v in x.items() if k in ['complexNo','complexName','cortarAddress','latitude','longitude','totalHouseholdCount']} for x in rows]
  if r.status_code==200 and 'html' in r.headers.get('Content-Type',''):
   item['title']=(re.search(r'<title>(.*?)</title>',r.text,re.S)[1] if re.search(r'<title>(.*?)</title>',r.text,re.S) else None)
  out.append(item)
 except Exception as e:out.append({'url':url,'error':str(e)[:180]})
(OUT/'public-market-access.json').write_text(json.dumps({'checkedAt':datetime.now(timezone(timedelta(hours=9))).isoformat(),'requests':out},ensure_ascii=False),encoding='utf-8')
print([(x['url'],x.get('status'),len(x.get('complexes',[]))) for x in out],flush=True)
