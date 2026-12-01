"""Inspect public document structure without retaining people or review bodies."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from collections import Counter
import re,json,requests
from bs4 import BeautifulSoup
from portal_parser import parse_relay,parse_property_page
OUT=Path(__file__).resolve().parents[1]/'data'/'sources'
result=[]
def public_schema(value):
 if isinstance(value,list):return [public_schema(x) for x in value]
 if isinstance(value,dict):return {k:public_schema(v) for k,v in value.items() if not any(x in k.lower() for x in ['author','person','profile','review','comment','telephone','email','seller','broker','contact'])}
 return value
for url in ['https://realty.daangn.com/complexes/15125522','https://realty.daangn.com/complexes/15123657','https://realty.daangn.com/articles/4894834','https://realty.daangn.com/complexes/15125522/reviews']:
 r=requests.get(url,headers={'User-Agent':'RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'},timeout=50);r.raise_for_status();html=r.text;s=BeautifulSoup(html,'html.parser');store=parse_relay(html)
 scripts=[{'type':x.get('type'),'id':x.get('id'),'src':x.get('src'),'size':len(x.get_text())} for x in s.select('script')]
 stream=s.find('script',id='$tsr-stream-barrier');structure={}
 if stream:
  raw=stream.get_text();structure['loaderPrefix']=raw[:1200]
  structure['propertyKeys']=sorted(set(re.findall(r'\b(?:latitude|longitude|lat|lng|lon|exclusiveArea|supplyArea|x|y|relay|records|coordinate|location|floorPlans|floorPlan|complexId)\b',raw)))
  structure['areaContexts']=[m[0] for m in list(re.finditer(r'.{0,25}(?:exclusiveArea|floorPlans|floorPlan).{0,60}',raw))[:6]]
 record_types=Counter(v.get('__typename','unknown') for v in store.values() if isinstance(v,dict))
 property_records=[]
 for k,v in store.items():
  if isinstance(v,dict) and any(x in str(v.get('__typename','')).lower() for x in ['complex','article','address','coordinate','floorplan','buytrade','danji','pyinfo','bigpictureimage','kapt']):
   safe={a:b for a,b in v.items() if a in ['__typename','id','originalId','complexId','articleId','latitude','longitude','lat','lng','lon','x','y','area','exclusiveArea','supplyArea','price','name','publicAddress','floor','topFloor','coordinates','coordinate','location','proptierDanji','exclusiveAreaGroups','pyInfos','floorPlanImages','images','imageUrl','floorPlanImageUrl','basicFloorPlanImage','extFloorPlanImage','ptp','ptpCd','roomCnt','bathCnt','roadAddr','jibunAddr','url']}
   # Never persist review/user/profile records or contact fields.
   property_records.append({'key':k,'keys':list(v),'fields':safe})
  if len(property_records)>=200:break
 links=sorted(set(a.get('href') for a in s.select('a[href]') if any(x in a.get('href','') for x in ['review','topic','map.naver','kakao'])))
 labels=[]
 for dt in s.select('dt'):
  label=dt.get_text(' ',strip=True)
  if any(x in label for x in ['면적','층','주소','사용승인','방 수','욕실']):
   dd=dt.find_next_sibling('dd');labels.append({'label':label,'value':dd.get_text(' ',strip=True)[:180] if dd else None})
 jsonld=[]
 for sc in s.select('script[type="application/ld+json"]'):
  try:jsonld.append(public_schema(json.loads(sc.get_text())))
  except ValueError:pass
 parsed=parse_property_page(html,url)
 result.append({'url':url,'parsed':{k:parsed.get(k) for k in ['name','address','coordinates','plans','propertyFacts','households','warnings']},'scripts':scripts,'streamStructure':structure,'storeRecordCount':len(store),'recordTypes':dict(record_types),'propertyRecords':property_records,'links':links,'labels':labels,'jsonLD':jsonld,'hasMarkers':{k:k in html for k in ['RELAY_STORE','__NEXT_DATA__','__next_f','__remixContext','latitude','longitude','latLng','coordinates','exclusiveArea']}})
(OUT/'document-structure-probe.json').write_text(json.dumps(result,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
print([(x['url'],x['storeRecordCount'],x['hasMarkers']) for x in result],flush=True)
