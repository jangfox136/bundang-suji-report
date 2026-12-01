"""Public source collector for the Bundang RealtyBooks edition.

Uses public documents and the same public CSV export form as the RTMS website.
No access key, authentication bypass, private account or browser token is used.
"""
from __future__ import annotations
import csv,io,json,re,time,gzip,hashlib,traceback
from pathlib import Path
from datetime import datetime,date,timezone,timedelta
from urllib.parse import quote,urljoin
from concurrent.futures import ThreadPoolExecutor,as_completed
import requests
from bs4 import BeautifulSoup

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data';DATA.mkdir(exist_ok=True)
RAW=DATA/'sources';RAW.mkdir(exist_ok=True)
NOW=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds')
TODAY=NOW[:10]
DONGS=['분당동','수내동','정자동','서현동','율동','이매동','야탑동','금곡동','궁내동','동원동','구미동','판교동','삼평동','백현동','운중동','대장동','석운동','하산운동']
UA='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
REPORT={'collectedAt':NOW,'sources':{},'errors':[],'scope':'성남시 분당구 18개 법정동 / 전체 아파트 조사'}

def save(path,value):
 path.parent.mkdir(parents=True,exist_ok=True)
 path.write_text(json.dumps(value,ensure_ascii=False,separators=(',',':')),encoding='utf-8')

def session():
 s=requests.Session();s.headers.update({'User-Agent':UA});return s

def get(s,url,**kw):
 r=s.get(url,timeout=kw.pop('timeout',65),**kw);r.raise_for_status();return r

def soup_text(r):
 for enc in ('utf-8','cp949'):
  try:return r.content.decode(enc)
  except UnicodeDecodeError:pass
 return r.text

def run_stage(name,fn):
 print('START',name,flush=True)
 try:
  value=fn();REPORT['sources'][name]={'status':'collected','result':value,'collectedAt':NOW}
  print('DONE',name,json.dumps(value,ensure_ascii=False)[:500],flush=True)
 except Exception as e:
  REPORT['sources'][name]={'status':'failed','error':type(e).__name__+': '+str(e)[:300]}
  REPORT['errors'].append(name);print('FAILED',name,type(e).__name__,str(e)[:250],flush=True)
 finally:save(DATA/'collection-report.json',REPORT)

def collect_registry():
 s=session();url='https://www.data.go.kr/data/15000796/fileData.do'
 city_rows=[]
 try:
  html=soup_text(get(s,url));ids=list(dict.fromkeys(re.findall(r'FILE_\d+',html)))
  REPORT['cityAttachmentIds']=ids
  candidates=ids+['FILE_000000002965598']
  for fid in candidates[:8]:
   u='https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId='+fid+'&fileDetailSn=1&insertDataPrcus=N'
   r=get(s,u);text=soup_text(r)
   if '단지명' not in text or '도로명' not in text:continue
   rows=list(csv.DictReader(io.StringIO(text.lstrip('\ufeff'))))
   if len(rows)>200:
    city_rows=rows;save(RAW/'city-registry.json',{'source':url,'downloadUrl':u,'fetchedAt':NOW,'rows':rows});break
 except Exception as e:REPORT['cityRegistryError']=str(e)[:250]
 url='https://www.k-apt.go.kr/cmmn/introMmentPop.do?bjdCode=41&searchOccuDate=202610&upYn=Y'
 html=soup_text(get(s,url));soup=BeautifulSoup(html,'html.parser');rows=[]
 for tr in soup.select('tr'):
  cells=[x.get_text(' ',strip=True) for x in tr.select('td')]
  joined=' '.join(cells)
  if '성남분당구' not in joined and '성남시 분당구' not in joined:continue
  addr=next((x for x in cells if '경기도' in x and ('성남분당구' in x or '성남시 분당구' in x)),None)
  if not addr:continue
  dong=next((d for d in DONGS if d in addr),None)
  app=re.search(r'\d{4}[-.]\d{2}[-.]\d{2}',joined)
  name=cells[0] if cells else ''
  # Some public tables have a row number as the leading cell.
  if name.isdigit() and len(cells)>1:name=cells[1]
  before=joined.split(app[0])[0] if app else joined
  numbers=[int(x.replace(',','')) for x in cells[1:] if re.fullmatch(r'[\d,]+',x)]
  rows.append({'name':name,'address':addr,'legalDong':dong,'buildingCount':numbers[0] if numbers else None,'households':numbers[1] if len(numbers)>1 else None,'approvalDate':app[0].replace('.','-') if app else None,'source':url,'collectedAt':NOW})
 if len(rows)<150:raise ValueError('K-apt full table yielded fewer than 150 Bundang records')
 save(RAW/'kapt-registry.json',{'source':url,'collectedAt':NOW,'scope':'관리비 공개 등록 단지','rows':rows})
 return {'kaptRows':len(rows),'cityRows':len(city_rows),'dongs':sorted(set(r['legalDong'] for r in rows if r['legalDong']))}

def rtms_session():
 s=session();s.headers.update({'Referer':'https://rt.molit.go.kr/pt/xls/xls.do'})
 get(s,'https://rt.molit.go.kr/pt/xls/xls.do',timeout=45)
 return s

def collect_trades():
 s=rtms_session()
 region=s.post('https://rt.molit.go.kr/data/sgg.do',data={'signguCode':'41'},timeout=45);region.raise_for_status()
 regions=region.json();target=next(x for x in regions if str(x.get('signguCode'))=='41135')
 save(RAW/'rtms-region.json',{'source':'https://rt.molit.go.kr/data/sgg.do','region':target,'collectedAt':NOW})
 results=[]
 for year in range(2006,int(TODAY[:4])+1):
  to=min(TODAY,f'{year}-12-31')
  form={k:'' for k in ['mobileAt','srhNewRonSecd','srhEmdCd','srhLoadCd','srhHsmpCd','srhRoadNm','srhArea','srhLrArea','srhFromAmount','srhToAmount']}
  form.update(srhThingNo='A',srhDelngSecd='1',srhAddrGbn='1',srhLfstsSecd='1',sidoNm='경기도',sggNm=target['signguNm'],emdNm='전체',loadNm='전체',areaNm='전체',hsmpNm='전체',srhFromDt=f'{year}-01-01',srhToDt=to,srhSidoCd='41',srhSggCd='41135')
  check=s.post('https://rt.molit.go.kr/pt/xls/ptXlsDownDataCheck.do',data=form,timeout=65);check.raise_for_status();announced=int(check.json()['cnt'])
  if announced==0:
   save(RAW/f'trades-{year}.json',{'source':'https://rt.molit.go.kr/pt/xls/xls.do','from':form['srhFromDt'],'to':to,'announcedCount':0,'collectedAt':NOW,'rows':[]});results.append({'year':year,'count':0});continue
  r=s.post('https://rt.molit.go.kr/pt/xls/ptXlsCSVDown.do',data=form,timeout=150);r.raise_for_status();text=r.content.decode('cp949')
  raw=list(csv.reader(io.StringIO(text,newline='')))
  hi=next(i for i,x in enumerate(raw) if x and x[0].lstrip('\ufeff').strip()=='NO')
  header=[x.strip().lstrip('\ufeff') for x in raw[hi]];rows=[]
  for r in raw[hi+1:]:
   if not r or not any(x.strip() for x in r):continue
   if len(r)!=len(header):raise ValueError(f'{year}: CSV column count mismatch')
   item=dict(zip(header,[x.strip() for x in r]));location=item.get('시군구','')
   if '분당구' not in location:raise ValueError('district filter not applied by source')
   # Store public market fields only; discard any free-text contact/party fields.
   keep=['NO','시군구','번지','본번','부번','단지명','전용면적(㎡)','전용면적(제곱미터)','계약년월','계약일','거래금액(만원)','층','건축년도','도로명','해제사유발생일','거래유형','등기일자','주택유형']
   rows.append({k:v for k,v in item.items() if k in keep})
  if len(rows)!=announced:raise ValueError(f'{year}: precheck {announced} vs CSV {len(rows)}')
  save(RAW/f'trades-{year}.json',{'source':'https://rt.molit.go.kr/pt/xls/xls.do','from':form['srhFromDt'],'to':to,'announcedCount':announced,'collectedAt':NOW,'rows':rows})
  print('RTMS',year,len(rows),'rows',flush=True);results.append({'year':year,'count':len(rows)});time.sleep(.5)
 return {'periods':results,'rows':sum(x['count'] for x in results),'coverageStart':'2006-01-01','coverageEnd':TODAY}

def collect_geo():
 s=session();url='https://raw.githubusercontent.com/vuski/admdongkor/master/ver20261001/HangJeongDong_ver20261001.geojson'
 data=get(s,url,timeout=90).json()
 fs=[f for f in data['features'] if str(f['properties'].get('adm_cd2','')).startswith('41135') or '성남시 분당구' in str(f['properties'].get('adm_nm',''))]
 if len(fs)<20:raise ValueError('Bundang administrative boundaries incomplete')
 save(RAW/'administrative-dongs.geojson',{'type':'FeatureCollection','source':url,'license':'CC BY 4.0 · SGIS 공공누리 제1유형 · vuski/admdongkor','collectedAt':NOW,'features':fs})
 query='''[out:json][timeout:180];area(3605423194)->.a;(way[highway~"^(motorway|trunk|primary|secondary|tertiary|residential)$"](area.a);way[waterway](area.a);way[natural=water](area.a);way[railway~"^(rail|subway|light_rail)$"](area.a);nwr[railway=station](area.a);nwr[amenity=school](area.a);nwr[leisure=park](area.a);nwr[landuse=residential](area.a);way[building=apartments](area.a););out center geom;'''
 errors=[]
 for endpoint in ['https://overpass-api.de/api/interpreter','https://overpass.private.coffee/api/interpreter']:
  try:
   r=s.post(endpoint,data={'data':query},timeout=230);r.raise_for_status();geo=r.json()
   if len(geo.get('elements',[]))<500:raise ValueError('unexpectedly small GIS response')
   save(RAW/'osm.json',{'source':endpoint,'query':query,'license':'© OpenStreetMap contributors · ODbL 1.0','collectedAt':NOW,'elements':geo['elements']});break
  except Exception as e:errors.append(str(e)[:120])
 else:raise ValueError('OSM collection failed: '+';'.join(errors))
 return {'administrativeDongs':len(fs),'osmElements':len(geo['elements'])}

def clean_json_ld(soup):
 out=[]
 for tag in soup.select('script[type="application/ld+json"]'):
  try:out.append(json.loads(tag.string or tag.get_text()))
  except ValueError:pass
 return out

def parse_complex(html,url):
 soup=BeautifulSoup(html,'html.parser');text=soup.get_text(' ',strip=True)
 h=soup.select_one('h1');name=h.get_text(' ',strip=True) if h else None
 # Extract only property facts; author identities and raw reviews are never persisted.
 address=None
 for match in re.finditer(r'경기도?\s+성남시\s+분당구\s+([가-힣]+동)\s+([\d-]+)',text):
  address=match[0];break
 if not address:
  match=re.search(r'경기\s+성남시\s+분당구\s+([가-힣]+동)\s+([\d-]+)',text)
  if match:address=match[0]
 dong=next((d for d in DONGS if address and d in address),None)
 if not dong:return None
 type_match=re.search(r'(아파트|주상복합|오피스텔|연립|빌라)\s*[·ㆍ|]?\s*([\d,]+)세대',text)
 approval=re.search(r'(\d{4}\.\d{2}\.\d{2})\s*사용승인',text)
 # Coordinate facts must come from the public page payload, never an invented pin.
 coords=[]
 for m in re.finditer(r'["\\]*latitude["\\]*\s*:\s*([\d.]+)[\s\S]{0,100}?["\\]*longitude["\\]*\s*:\s*([\d.]+)',html):
  lat,lon=map(float,m.groups())
  if 37.25<lat<37.5 and 126.9<lon<127.3:coords.append([lon,lat])
 for obj in clean_json_ld(soup):
  if isinstance(obj,dict) and isinstance(obj.get('geo'),dict):
   try:coords.insert(0,[float(obj['geo']['longitude']),float(obj['geo']['latitude'])])
   except (KeyError,ValueError):pass
 plans=[]
 for img in soup.select('img'):
  alt=img.get('alt','')
  if '평면' in alt:
   src=img.get('src') or img.get('data-src')
   if src and src.startswith('http'):plans.append({'url':src,'alt':alt,'sourceUrl':url,'typeMatch':'selected-source-area-only','rights':'원문 연결 · 재배포 권한 미확인'})
 area_match=re.search(r'공급\s*([\d.]+)\s*㎡\s*[·/]?\s*전용\s*([\d.]+)',text)
 links=sorted(set(urljoin(url,a['href']) for a in soup.select('a[href]') if re.search(r'/complexes/\d+',a['href'])))
 articles=sorted(set(urljoin(url,a['href']) for a in soup.select('a[href]') if re.search(r'/articles/\d+',a['href'])))
 review_links={}
 for a in soup.select('a[href]'):
  if '/reviews/' in a.get('href','') and re.search(r'\d+',a['href']):review_links[urljoin(url,a['href'])]=a.get_text(' ',strip=True)
 categories={'교통':['교통','역세권','지하철','출퇴근','버스'],'주차':['주차','차량'],'관리·노후':['관리','누수','배관','엘리베이터','노후'],'생활·상권':['상권','마트','편의','병원'],'녹지·환경':['공원','탄천','산책','조경'],'교육':['학교','학군','통학','아이'],'소음':['소음','층간','시끄']}
 topics=[{'topic':key,'mentions':sum(any(w in txt for w in words) for txt in review_links.values())} for key,words in categories.items()]
 return {'id':re.search(r'/complexes/(\d+)',url)[1],'name':name,'address':address,'legalDong':dong,'housingType':type_match[1] if type_match else None,'households':int(type_match[2].replace(',','')) if type_match else None,'approvalDate':approval[1].replace('.','-') if approval else None,'coordinates':coords[0] if coords else None,'coordinatesSource':'public-page-structured-data' if coords else None,'sourceUrl':url,'collectedAt':NOW,'plans':plans,'selectedArea':area_match.groups() if area_match else None,'reviewEvidence':{'count':len(review_links),'topics':topics,'sourceUrls':list(review_links),'method':'공개 후기 링크별 키워드 분류 · 감성/대표성/반복 불만의 확정 판단 아님'},'listingUrls':articles,'nearbyUrls':links,'publicPayloadKeys':sorted(set(re.findall(r'"(latitude|longitude|lat|lng|complexId|supplyArea|exclusiveArea|floorPlans|coordinates)"',html)))}

def parse_article(html,url):
 soup=BeautifulSoup(html,'html.parser');text=soup.get_text(' ',strip=True)
 # Only structured public property fields and short condition labels are retained.
 match=re.search(r'(\d+)억\s*(?:([\d,]+)\s*만)?',text)
 area=re.search(r'전용\s*([\d.]+)\s*㎡',text)
 floor=re.search(r'(\d+)층\s*/\s*(\d+)층',text)
 h=soup.select_one('h1')
 return {'id':re.search(r'/articles/(\d+)',url)[1],'sourceUrl':url,'checkedAt':NOW,'title':h.get_text(' ',strip=True) if h else None,'price':int(match[1])*10000+int((match[2] or '0').replace(',','')) if match else None,'area':float(area[1]) if area else None,'floor':f'{floor[1]}/{floor[2]}' if floor else None,'status':'공개 원문 관측 · 판매 가능 여부 재확인 필요','coverage':'개별 표본 · 전체 매물 전수 아님'}

def collect_portal():
 s=session();seeds={f'https://realty.daangn.com/complexes/{v}' for v in ['15125522','15125485','15125473','15125486','15125073']}
 discover={};errors=[]
 for dong in DONGS:
  url='https://realty.daangn.com/map/'+quote('경기도/성남시 분당구/'+dong+'/아파트',safe='/')
  try:
   soup=BeautifulSoup(soup_text(get(s,url,timeout=45)),'html.parser');found={urljoin(url,a['href']) for a in soup.select('a[href]') if re.search(r'/complexes/\d+',a['href'])}
   seeds.update(found);discover[dong]=len(found);time.sleep(.4)
  except Exception as e:errors.append({'dong':dong,'error':str(e)[:100]})
 queue=sorted(seeds);seen=set();out=[];articles={}
 while queue and len(seen)<850:
  url=queue.pop(0).split('?')[0]
  if url in seen:continue
  seen.add(url)
  try:
   html=soup_text(get(s,url,timeout=40));data=parse_complex(html,url)
   if data:
    out.append(data)
    for near in data['nearbyUrls']:
     target=near.split('?')[0]
     if target not in seen:queue.append(target)
    for u in data['listingUrls']:articles[u]=data['id']
    if len(out)%20==0:print('DAANGN',len(out),'Bundang complexes',flush=True);save(RAW/'portal-complexes.json',{'source':'https://realty.daangn.com','collectedAt':NOW,'discovery':discover,'rows':out,'errors':errors})
   time.sleep(.45)
  except Exception as e:errors.append({'url':url,'error':str(e)[:100]})
 save(RAW/'portal-complexes.json',{'source':'https://realty.daangn.com','collectedAt':NOW,'discovery':discover,'rows':out,'errors':errors,'visited':len(seen)})
 listings=[]
 for url,cid in list(articles.items())[:1000]:
  try:
   data=parse_article(soup_text(get(s,url,timeout=35)),url);data['portalComplexId']=cid;listings.append(data);time.sleep(.4)
  except Exception as e:errors.append({'url':url,'error':str(e)[:100]})
 save(RAW/'portal-listings.json',{'collectedAt':NOW,'scope':'공개 단지 페이지에 연결된 매물 표본','rows':listings,'errors':errors})
 return {'complexes':len(out),'discoveredListings':len(articles),'observedListings':len(listings),'errors':len(errors)}

if __name__=='__main__':
 import sys
 phases=sys.argv[1:] or ['registry','trades','geo','portal']
 for name in phases:run_stage(name,{'registry':collect_registry,'trades':collect_trades,'geo':collect_geo,'portal':collect_portal}[name])
