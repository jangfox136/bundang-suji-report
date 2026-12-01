"""Whitelisted public property facts and anonymous review statistics."""
from datetime import datetime,timezone
from collections import Counter
from html import unescape
import re,math
import json
from bs4 import BeautifulSoup
TOPICS={'교통':['교통','역세권','지하철','출퇴근','버스'],'주차':['주차','이중주차'],'관리·노후':['관리','누수','배관','엘리베이터','노후','구축'],'생활·상권':['상권','마트','편의','병원'],'녹지·환경':['공원','탄천','산책','조경'],'교육':['학교','학군','통학'],'소음':['소음','층간','시끄','방음']}
def data(payload):return payload.get('data',{}) if isinstance(payload,dict) else {}
def number(value):
 try:
  number=float(value)
  return number if math.isfinite(number) else None
 except (TypeError,ValueError):return None
def date_text(value):
 try:
  if isinstance(value,(int,float)):return datetime.fromtimestamp(value/(1000 if value>10**11 else 1),timezone.utc).isoformat()[:10]
  value=str(value);return datetime.fromisoformat(value.replace('Z','+00:00')).isoformat()[:10]
 except (ValueError,TypeError,OverflowError,OSError):return None
def public_reviews(payload,url):
 d=data(payload);rows=d.get('data',[]) if isinstance(d,dict) else [];eligible=[];dates=[]
 for row in rows:
  if not isinstance(row,dict) or any(row.get(k) for k in ['isBlocked','isDeleted','isBlinded']):continue
  text=unescape(re.sub(r'<[^>]+>',' ',str(row.get('content',''))));date=date_text(row.get('date'))
  if text:eligible.append(text)
  if date:dates.append(date)
 topics=[{'topic':topic,'mentions':sum(any(term in text for term in terms) for text in eligible)} for topic,terms in TOPICS.items()]
 return {'provider':'호갱노노','count':len(eligible),'advertisedCount':d.get('total') if isinstance(d,dict) else None,'topics':topics,'from':min(dates) if dates else None,'to':max(dates) if dates else None,'sourceUrls':[url],'method':'익명으로 공개된 후기 요약 표본의 주제별 언급 수 · 긍정/불만 비율이나 전체 주민 여론 아님','scope':'로그인 없이 공개된 요약만 사용 · 차단/삭제/블라인드 글 제외'}
def simple_property(payload,url):
 d=data(payload);d=d if isinstance(d,dict) else {};lon,lat=number(d.get('lng')),number(d.get('lat'))
 return {'id':str(d.get('id') or url.rstrip('/').split('/')[-1]),'name':d.get('name'),'address':d.get('address'),'roadAddress':d.get('roadAddress'),'legalDong':d.get('regionName',{}).get('dongName'),'coordinates':[lon,lat] if lon and lat and 126.9<lon<127.3 and 37.2<lat<37.6 else None,'sourceUrl':url,'regionCode':d.get('regionCode')}

def property_document(html,url,legal_dong):
 soup=BeautifulSoup(html,'html.parser');node=soup.find('script',id='__HGNN_DATA__')
 if not node:raise ValueError('Public property JSON missing')
 payload=json.loads(node.get_text());detail=payload.get('altState',{}).get('AptStore',{}).get('detail',{})
 if not detail or str(detail.get('id'))!=url.rstrip('/').split('/')[-1]:raise ValueError('Public page object does not match requested apartment')
 if not str(detail.get('region_code','')).startswith('41135'):raise ValueError('Property is outside Bundang')
 lon,lat=number(detail.get('lng')),number(detail.get('lat'));addr=str(detail.get('address',''))
 if legal_dong not in addr:addr='경기도 성남시 분당구 '+legal_dong+' '+addr
 plans=[]
 for area in detail.get('area',[]):
  exclusive=number(area.get('private_area'))
  if not exclusive or exclusive<=0:continue
  for img in area.get('images') or []:
   if not isinstance(img,dict):continue
   image_url=img.get('url','');title=str(img.get('title') or '원본 도면')
   if not image_url.startswith('https://') or re.search('3d|vr|360',title,re.I):continue
   plans.append({'url':image_url,'provider':'호갱노노','exclusiveArea':exclusive,'supplyArea':number(area.get('public_area')),'households':number(area.get('total_household')),'typeLabel':str(area.get('area_type') or area.get('molit_type') or area.get('no') or ''),'variant':title,'alt':f'전용 {exclusive}㎡ {title}','sourceUrl':url,'typeMatch':'exact-source-type-area','rights':'호갱노노 공개 원본 직접 연결 · 재배포 권한 미확인'})
 reviews={'provider':'호갱노노','count':0,'topics':[],'sourceUrls':[url]}
 for query in payload.get('queryState',{}).get('queries',[]):
  keys=query.get('queryKey') or [];key=keys[0] if keys and isinstance(keys[0],dict) else {};param=key.get('param',{})
  if key.get('scope')=='review' and param.get('isSummary') is True:
   pages=(query.get('state',{}).get('data') or {}).get('pages',[])
   if pages:reviews=public_reviews({'data':pages[0]},url);break
 base=detail.get('baseinfo') or {};facts={k:base[k] for k in ['building_count','floor_max','parking_inside','parking_outside','parking_rate','heat_source'] if base.get(k) is not None}
 links=[]
 for a in soup.select('a[href]'):
  href=a.get('href','')
  if re.match(r'https?://(?:new\.|fin\.|m\.)?land\.naver\.com/complexes/\d+',href):links.append(href)
 return {'id':str(detail['id']),'name':detail.get('name'),'address':addr,'legalDong':legal_dong,'households':number(detail.get('total_household')),'coordinates':[lon,lat] if lon and lat and 126.9<lon<127.3 and 37.2<lat<37.6 else None,'plans':plans,'reviewEvidence':reviews,'propertyFacts':facts,'sourceUrl':url,'providerLinks':sorted(set(links)),'portalPriceSnapshot':{k:v for k,v in (detail.get('currentArea') or {}).items() if k in ['private_area','public_area','portal_trade_price','portal_rent_price']}}
