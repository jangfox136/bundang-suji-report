"""Refresh known public pages without re-discovering unrelated neighborhood links."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import time,json,requests
from portal_parser import parse_property_page
ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'data'/'sources'
NOW=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds')
s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
def read(name):return json.loads((SRC/name).read_text(encoding='utf-8'))
def save(name,data):(SRC/name).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
old=read('portal-complexes.json');rows=[];errors=[];articles={}
for i,previous in enumerate(old['rows']):
 url=previous['sourceUrl']
 try:
  r=s.get(url,timeout=40);r.raise_for_status();d=parse_property_page(r.text,url);d['collectedAt']=NOW
  if d.get('legalDong')!=previous.get('legalDong'):raise ValueError('Legal dong changed; needs review')
  rows.append(d)
  for a in d['listingUrls']:articles[a]=d['id']
 except Exception as e:errors.append({'url':url,'error':str(e)[:150]});rows.append(previous)
 if (i+1)%30==0:print('Refreshed',i+1,'complex documents',flush=True)
 time.sleep(.35)
save('portal-complexes.json',{**old,'collectedAt':NOW,'rows':rows,'refreshErrors':errors})
for r in read('portal-listings.json')['rows']:articles.setdefault(r['sourceUrl'],r.get('portalComplexId'))
listings=[]
for i,(url,cid) in enumerate(articles.items()):
 try:
  r=s.get(url,timeout=40);r.raise_for_status();d=parse_property_page(r.text,url)
  d.update(portalComplexId=cid,checkedAt=NOW,provider='당근부동산',status='공개 원문 관측 · 현재 판매 가능 여부 재확인 필요',coverage='공개 단지에 연결된 개별 매물 표본')
  listings.append(d)
 except Exception as e:errors.append({'url':url,'error':str(e)[:150]})
 if (i+1)%30==0:print('Refreshed',i+1,'listing documents',flush=True)
 time.sleep(.35)
save('portal-listings.json',{'collectedAt':NOW,'scope':'현재 단지 문서에 연결된 공개 개별 매물','rows':listings,'errors':errors})
print('Saved',len(rows),'complexes and',len(listings),'listings;',len(errors),'errors',flush=True)
