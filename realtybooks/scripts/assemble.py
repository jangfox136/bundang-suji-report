"""Build the common RealtyBooks registry, per-complex books and vector map.

No invented prices, coordinates, road geometry, floor plans or resident reviews.
Uncertain name/address matches enter a review queue instead of being assigned.
"""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from collections import defaultdict,Counter
from difflib import SequenceMatcher
import json,re,hashlib,math,statistics
from itertools import combinations
from decimal import Decimal,InvalidOperation
from kb_parser import type_records,public_plans
ROOT=Path(__file__).resolve().parents[1];DATA=ROOT/'data';SRC=DATA/'sources';BOOKS=DATA/'books';BOOKS.mkdir(parents=True,exist_ok=True)
NOW=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds')
DONGS=['분당동','수내동','정자동','서현동','율동','이매동','야탑동','금곡동','궁내동','동원동','구미동','판교동','삼평동','백현동','운중동','대장동','석운동','하산운동']
def read(name,default=None):
 p=SRC/name
 return json.loads(p.read_text(encoding='utf-8')) if p.exists() else (default if default is not None else {})
def write(path,data):path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
def norm(s):
 s=re.sub(r'아파트|마을|성남시|분당구|분당|단지','',s or '',flags=re.I).lower()
 s=re.sub(r'^(구미|금곡|정자|야탑|이매|서현|수내|백현|삼평|운중)','',s)
 return re.sub(r'[^가-힣a-z0-9]','',s)

BRANDS=['한진','신화','동아','태영','건영','한성','삼익','롯데','한양','삼성','대림','대우','현대','우성','선경','신성','벽산','쌍용','경향','기산','진덕','동부','코오롱','주공','청구','동문','한라','두산','우방','금성백조','계룡','성원','유천','풍림','신한','한신','라이프','푸르지오','자이','래미안','힐스테이트','더샵','금호','효성','대원','동일','경남']
def brands(name):
 out={b for b in BRANDS if b in (name or '')}
 if '엘지' in (name or '') or 'lg' in (name or '').lower():out.add('LG')
 return out
def compatible(a,b):
 x,y=brands(a),brands(b)
 return not x or not y or bool(x & y)
def num(x):
 try:
  value=Decimal(str(x).replace(',','').strip())
  return int(value) if value.is_finite() and value==value.to_integral_value() else None
 except (ValueError,TypeError,InvalidOperation):return None
def address_parts(address):
 m=re.search(r'([가-힣]+동)\s+(산\s*)?(\d+)(?:-(\d+))?',address or '')
 return (m[1],('산' if m[2] else '')+str(int(m[3]))+('-'+str(int(m[4])) if m[4] and int(m[4]) else '')) if m else (None,None)

def road_key(address):
 m=re.search(r'([가-힣\d]+(?:로|길)(?:\d+번길)?)\s+(\d+(?:-\d+)?)',address or '')
 return (m[1],m[2]) if m else None

def match_public(name,address,dong=None,households=None):
 d,p=address_parts(address);d=d or dong
 candidates=parcel_index.get((d,p),[]) if p else []
 road=road_key(address)
 if not candidates and road:candidates=[c for c in complexes if road_key(c.get('roadAddress'))==road and (not d or c['legalDong']==d)]
 candidates=[c for c in candidates if compatible(name,c['name'])]
 hh=[c for c in candidates if households and c['households']==households]
 if len(hh)==1:return hh[0]
 if len(candidates)==1:return candidates[0]
 pool=candidates or [c for c in complexes if (not d or c['legalDong']==d) and compatible(name,c['name'])]
 by_households=[c for c in pool if households and c['households']==households and max(SequenceMatcher(None,norm(name),norm(a)).ratio() for a in c['aliases'])>=.75]
 if len(by_households)==1:return by_households[0]
 scores=sorted([(max(SequenceMatcher(None,norm(name),norm(a)).ratio() for a in c['aliases']),c['id']) for c in pool],reverse=True)
 if scores and scores[0][0]>=(.65 if candidates else .94) and (len(scores)==1 or scores[0][0]-scores[1][0]>.16):
  found=next(c for c in pool if c['id']==scores[0][1])
  if candidates or not households or not found['households'] or households==found['households']:return found
 return None
def make_id(dong,parcel,name):return 'b-'+hashlib.sha1((dong+'|'+str(parcel)+'|'+norm(name)).encode()).hexdigest()[:12]
def pin_in_ring(p,ring):
 x,y=p;inside=False
 for a,b in zip(ring,ring[1:]+ring[:1]):
  if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:inside=not inside
 return inside
def rings(feature):
 g=feature['geometry'];out=[]
 if g['type']=='Polygon':out=g['coordinates']
 elif g['type']=='MultiPolygon':out=[r for poly in g['coordinates'] for r in poly]
 return [[[round(p[0],7),round(p[1],7)] for p in r] for r in out]
def simplify(points,tol=0.000025):
 # Douglas-Peucker preserves geographic shape without inventing new coordinates.
 if len(points)<3:return points
 a,b=points[0],points[-1];dx=b[0]-a[0];dy=b[1]-a[1];den=dx*dx+dy*dy
 distances=[]
 for p in points[1:-1]:
  t=max(0,min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/den)) if den else 0
  distances.append(math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy))
 if distances and max(distances)>tol:
  i=distances.index(max(distances))+1;return simplify(points[:i+1],tol)[:-1]+simplify(points[i:],tol)
 return [a,b]

complexes=[];review=[];parcel_index=defaultdict(list);registry_redirects={}

def management_group(members,name,households):
 target=members[0]
 target['components']=[{'name':c['name'],'households':c['households'],'officialIds':c['officialIds'],'address':c['address']} for c in members]
 target['name']=name;target['households']=households;target['aliases']=sorted({a for c in members for a in c['aliases']}|{name});target['officialIds']=list(dict.fromkeys(i for c in members for i in c['officialIds']));target['sources']=[src for c in members for src in c['sources']]
 target['plans']=list({p['url']:p for c in members for p in c['plans']}.values())
 for key in ['portalId','portalUrl','reviewEvidence','propertyFacts','livingInsights']:
  if not target.get(key):target[key]=next((c[key] for c in members if c.get(key)),target.get(key))
 removed={c['id'] for c in members[1:]};complexes[:]=[c for c in complexes if c['id'] not in removed]
 for old_id in removed:registry_redirects[old_id]=target['id']
 for key,values in parcel_index.items():
  if any(c['id'] in removed for c in values):parcel_index[key]=list({c['id']:c for c in [target if c['id'] in removed else c for c in values]}.values())
 return target
def add(name,address,source,households=None,year=None,approval=None,buildings=None,road=None,housing=None,official_id=None,aliases=()):
 dong,parcel=address_parts(address)
 if dong not in DONGS:return None
 existing=None
 options=parcel_index[(dong,parcel)]
 options=[c for c in options if compatible(name,c['name'])]
 exact=[c for c in options if norm(name) in {norm(x) for x in c['aliases']}]
 if len(exact)==1:existing=exact[0]
 hh=[c for c in options if households and c['households']==households]
 if existing is None and len(hh)==1:existing=hh[0]
 if existing is None and len(options)==1:
  score=SequenceMatcher(None,norm(name),norm(options[0]['name'])).ratio()
  if score>=.62 or (households and households==options[0]['households']):existing=options[0]
 # Older municipal/K-apt exports retain pre-development parcel numbers. A
 # unique identical road address plus compatible name bridges that change.
 if existing is None and road_key(road):
  road_matches=[c for c in complexes if c['legalDong']==dong and compatible(name,c['name']) and road_key(c.get('roadAddress'))==road_key(road) and max(SequenceMatcher(None,norm(name),norm(a)).ratio() for a in c['aliases'])>=.65]
  if len(road_matches)==1:existing=road_matches[0]
 if existing is None and source.get('name')=='K-apt 관리비 공개 단지':
  name_matches=[c for c in complexes if c['legalDong']==dong and norm(name) in {norm(a) for a in c['aliases']} and households==c['households']]
  if len(name_matches)==1:existing=name_matches[0]
  else:
   # A management complex can encompass separately identified apartment phases.
   # Retain its source record in the audit rather than create a duplicate book.
   base=re.sub(r'\d+|블럭|블록|a\d*bl','',norm(name))
   group=[c for c in complexes if c['legalDong']==dong and re.sub(r'\d+|블럭|블록|a\d*bl','',norm(c['name']))==base]
   if len(group)>1 and households and sum(c['households'] or 0 for c in group)==households:
    review.append({'category':'kapt-integrated-management-group','name':name,'address':address,'households':households,'complexIds':[c['id'] for c in group]});return None
 if existing and official_id and existing['officialIds'] and official_id not in existing['officialIds']:
  existing=None
 if existing:
  if existing not in parcel_index[(dong,parcel)]:parcel_index[(dong,parcel)].append(existing)
  if households and existing['households'] and households!=existing['households']:
   review.append({'category':'household-count-conflict','name':name,'id':existing['id'],'existing':existing['households'],'incoming':households,'source':source})
  existing['aliases']=sorted(set(existing['aliases']+[name,*aliases]))
  if source not in existing['sources']:existing['sources'].append(source)
  if households and not existing['households']:existing['households']=households
  if approval and not existing['approvalDate']:existing['approvalDate']=approval
  if not existing['year']:existing['year']=year or (int(approval[:4]) if approval and approval[:4].isdigit() else None)
  if buildings and not existing['buildingCount']:existing['buildingCount']=buildings
  if road and not existing['roadAddress']:existing['roadAddress']=road
  if housing:existing['housingType']=housing
  if official_id:existing['officialIds'].append(official_id)
  return existing
 c={'id':make_id(dong,parcel,name),'name':name.strip(),'legalDong':dong,'administrativeDong':None,'parcel':parcel,'address':address.strip(),'roadAddress':road,'aliases':sorted(set([name,*aliases])),'households':households,'buildingCount':buildings,'year':year or (int(approval[:4]) if approval and approval[:4].isdigit() else None),'approvalDate':approval,'housingType':housing,'sources':[source],'officialIds':[official_id] if official_id else [],'coordinates':None,'coordinateSourceName':None,'coordinateSourceUrl':None,'coordinateVerifiedAt':None,'village':None,'abbr':None,'latestTrade':None,'transactionCount':0,'tradeCoverageComplete':False,'plans':[],'listings':[],'reviewEvidence':None,'portalUrl':None,'transactions':[]}
 complexes.append(c);parcel_index[(dong,parcel)].append(c);return c

reb=read('reb-complex-identifiers.json');reb_rows=reb.get('rows',[])
# REB documents kind1 as apartment,2 rowhouse,3 multi-family; retain others in audit.
city=read('city-current-registry.json',read('city-registry.json'));city_rows=city.get('rows',[])
for r in reb_rows:
 if r.get('단지종류','').strip()!='1':continue
 name=next((r.get(k,'').strip() for k in ['단지명_공시가격','단지명_건축물대장','단지명_도로명주소'] if r.get(k,'').strip()),'이름 확인 필요')
 aliases=[r.get(k,'').strip() for k in ['단지명_공시가격','단지명_건축물대장','단지명_도로명주소'] if r.get(k,'').strip()]
 add(name,r.get('주소',''),{'name':'한국부동산원 공동주택 단지 식별정보','url':reb.get('source'),'date':reb.get('fetchedAt')},households=num(r.get('세대수')),approval=r.get('사용승인일') or None,buildings=num(r.get('동수')),road=r.get('도로명주소'),housing='아파트',official_id=r.get('단지고유번호','').strip(),aliases=aliases)


for r in city_rows:
 name=r.get('단지명','').strip();addr=r.get('지번주소','')
 # Low-rise city records already classified in REB as non-apartments stay in the audit.
 dong,parcel=address_parts(addr);same_reb=[x for x in reb_rows if address_parts(x.get('주소',''))==(dong,parcel)]
 if same_reb and all(x.get('단지종류')!='1' for x in same_reb):continue
 scope=[c for c in complexes if c['legalDong']==dong and compatible(name,c['name']) and (c in parcel_index.get((dong,parcel),[]) or (road_key(r.get('도로명주소')) and road_key(c.get('roadAddress'))==road_key(r.get('도로명주소'))))]
 hh=num(r.get('세대수'))
 if 1<len(scope)<=8 and hh and not any(c['households']==hh for c in scope):
  groups=[list(group) for n in range(2,len(scope)+1) for group in combinations(scope,n) if sum(c['households'] or 0 for c in group)==hh]
  if len(groups)==1:management_group(groups[0],name,hh)
 existing=match_public(name,r.get('도로명주소') or addr,dong,num(r.get('세대수')))
 if not existing:existing=match_public(name,addr,dong,num(r.get('세대수')))
 if not existing and (parcel_index.get((dong,parcel)) or (road_key(r.get('도로명주소')) and any(road_key(c.get('roadAddress'))==road_key(r.get('도로명주소')) for c in complexes))):
  review.append({'category':'city-management-group','name':name,'address':addr,'households':num(r.get('세대수'))});continue
 if existing:
  if existing not in parcel_index[(dong,parcel)]:parcel_index[(dong,parcel)].append(existing)
  existing['aliases']=sorted(set(existing['aliases']+[name]));existing['sources'].append({'name':'성남시 공동주택현황','url':city.get('source'),'date':r.get('데이터기준일자')})
 else:add(name,addr,{'name':'성남시 공동주택현황','url':city.get('source'),'date':r.get('데이터기준일자')},households=num(r.get('세대수')),buildings=num(r.get('동수')),road=r.get('도로명주소'),housing='아파트' if same_reb else '공동주택 유형 대조')

kapt=read('kapt-registry.json');krows=kapt.get('rows',[])
if not krows:
 seed=DATA/'kapt-verified-seed.json'
 if seed.exists():krows=json.loads(seed.read_text(encoding='utf-8'))['complexes'];kapt={'source':json.loads(seed.read_text(encoding='utf-8'))['sourceUrl']}
for r in krows:
 dong,parcel=address_parts(r.get('address',''));same_reb=[x for x in reb_rows if address_parts(x.get('주소',''))==(dong,parcel)]
 if same_reb and all(x.get('단지종류')!='1' for x in same_reb):continue
 managed=[c for c in parcel_index.get((dong,parcel),[]) if compatible(r['name'],c['name'])]
 hh=r.get('households');single=[c for c in managed if hh and c['households']==hh]
 if len(managed)>1 and not single and hh and sum(c['households'] or 0 for c in managed)==hh:
  # K-apt explicitly identifies the integrated management unit. Preserve the
  # underlying REB identities as components rather than duplicate its book.
  target=managed[0];target['components']=[{'name':c['name'],'households':c['households'],'officialIds':c['officialIds'],'address':c['address']} for c in managed]
  target['name']=r['name'];target['households']=hh;target['aliases']=sorted({a for c in managed for a in c['aliases']}|{r['name']});target['officialIds']=list(dict.fromkeys(i for c in managed for i in c['officialIds']));target['sources']=[src for c in managed for src in c['sources']]
  removed={c['id'] for c in managed[1:]};complexes[:]=[c for c in complexes if c['id'] not in removed]
  for key,values in parcel_index.items():
   if any(c['id'] in removed for c in values):parcel_index[key]=list({c['id']:c for c in [target if c['id'] in removed else c for c in values]}.values())
 elif len(managed)>1 and not single:
  review.append({'category':'kapt-management-scope-review','name':r['name'],'address':r['address'],'households':hh});continue
 elif not managed:
  buildings=set(re.findall(r'\d{3,4}(?=동|[^\d]|$)',r['name']))
  globals=[c for c in complexes if c['legalDong']==dong and hh and c['households']==hh and compatible(r['name'],c['name']) and (max(SequenceMatcher(None,norm(r['name']),norm(a)).ratio() for a in c['aliases'])>=.8 or bool(buildings & set(re.findall(r'\d{3,4}(?=동|[^\d]|$)',c['name']))))]
  if len(globals)==1:
   c=globals[0];parcel_index[(dong,parcel)].append(c);c['aliases']=sorted(set(c['aliases']+[r['name']]))
 add(r['name'],r['address'],{'name':'K-apt 관리비 공개 단지','url':r.get('source') or kapt.get('source'),'date':r.get('collectedAt') or '2026-12-01'},households=r.get('households'),approval=r.get('approvalDate'),buildings=r.get('buildingCount'),housing='아파트' if same_reb else None)

for duplicate in list(complexes):
 if duplicate['officialIds']:continue
 matches=[c for c in complexes if c['officialIds'] and c['legalDong']==duplicate['legalDong'] and c['households']==duplicate['households'] and compatible(c['name'],duplicate['name']) and max(SequenceMatcher(None,norm(a),norm(b)).ratio() for a in c['aliases'] for b in duplicate['aliases'])>=.8]
 if len(matches)==1:
  target=matches[0];target['previousAddresses']=[target['address']];target['aliases']=sorted(set(target['aliases']+duplicate['aliases']));target['sources']+=duplicate['sources'];target['address']=duplicate['address'];target['roadAddress']=duplicate['roadAddress'] or target['roadAddress'];target['parcel']=duplicate['parcel'];complexes.remove(duplicate)
  registry_redirects[duplicate['id']]=target['id']
  for key,values in parcel_index.items():
   if duplicate in values:parcel_index[key]=list({c['id']:c for c in [target if c is duplicate else c for c in values]}.values())

locations=read('kapt-locations.json');locs=[r for d in locations.get('datasets',[]) for r in d.get('records',[])]
basics=read('kapt-basics.json');code_matches={}
for r in basics.get('rows',[]):
 code=next((str(v) for k,v in r.items() if any(x in k.lower() for x in ['코드','단지고유번호','kaptcode']) and re.fullmatch(r'A?\d{7,}',str(v))),None)
 name=next((str(v) for k,v in r.items() if '단지명' in k),None)
 addr=' '.join(str(v) for k,v in r.items() if '주소' in k and v)
 if code and name:
  hh=num(next((v for k,v in r.items() if k=='세대수'),None))
  addresses={address_parts(m[0]) for m in re.finditer(r'[가-힣]+동\s+(?:산\s*)?\d+(?:-\d+)?',addr)}
  road=road_key(r.get('도로명주소',''))
  scope=[c for c in complexes if compatible(name,c['name']) and ((c['legalDong'],c['parcel']) in addresses or (road and road_key(c.get('roadAddress'))==road))]
  official=[c for c in scope if c['officialIds']]
  canonical=next((c for c in official if c['households']==hh),None)
  if canonical is None and len(official)>1 and hh and sum(c['households'] or 0 for c in official)==hh:canonical=management_group(official,name,hh)
  if canonical:
   duplicates=[c for c in scope if not c['officialIds'] and c['households']==hh]
   for duplicate in duplicates:
    registry_redirects[duplicate['id']]=canonical['id']
    canonical['aliases']=sorted(set(canonical['aliases']+duplicate['aliases']))
    complexes[:]=[c for c in complexes if c is not duplicate]
    for key,values in parcel_index.items():
     if duplicate in values:parcel_index[key]=list({c['id']:c for c in [canonical if c is duplicate else c for c in values]}.values())
   c=canonical
  else:c=match_public(name,r.get('도로명주소',''),households=hh) or match_public(name,addr,households=hh)
  if c:code_matches[code]=c
code_dongs={'4113510100':'분당동','4113510200':'수내동','4113510300':'정자동','4113510400':'율동','4113510500':'서현동','4113510600':'이매동','4113510700':'야탑동','4113510800':'판교동','4113510900':'삼평동','4113511000':'백현동','4113511100':'금곡동','4113511200':'궁내동','4113511300':'동원동','4113511400':'구미동','4113511500':'운중동','4113511600':'대장동','4113511700':'석운동','4113511800':'하산운동'}
for r in locs:
 dong=code_dongs.get(str(r.get('bjdCode','')));bun1=num(r.get('bun1'));bun2=num(r.get('bun2'));parcel=str(bun1)+('-'+str(bun2) if bun2 else '')
 candidates=parcel_index[(dong,parcel)]
 if not r.get('wgs84'):continue
 if r.get('kaptCode') in code_matches or len(candidates)==1:
  c=code_matches.get(r.get('kaptCode')) or candidates[0];c.update(coordinates=r['wgs84'],coordinateSourceName='K-apt 공개 단지 지도 · TM중부→WGS84',coordinateSourceUrl=locations.get('source'),coordinateVerifiedAt=locations.get('fetchedAt'));c['kaptCode']=r.get('kaptCode')
  if not c['year'] and str(r.get('kaptUsedate',''))[:4].isdigit():c['year']=int(str(r['kaptUsedate'])[:4])
 elif len(candidates)>1:review.append({'category':'coordinate-ambiguous','dong':dong,'parcel':parcel,'candidates':[c['id'] for c in candidates]})

portal=read('portal-complexes.json');portal_rows=portal.get('rows',[])
for r in portal_rows:
 dong,parcel=address_parts(r.get('address',''));c=match_public(r.get('name',''),r.get('address',''),r.get('legalDong'),r.get('households'))
 if not c:
  review.append({'category':'portal-not-in-official-apartment-registry','id':r.get('id'),'name':r.get('name'),'address':r.get('address')});continue
 if not c:continue
 c['portalId']=str(r['id']);c['portalUrl']=r['sourceUrl'];c['reviewEvidence']=r.get('reviewEvidence');c['plans']=r.get('plans',[]);c['livingInsights']=r.get('livingInsights',[])
 c['propertyFacts']=r.get('propertyFacts',{})
 if r.get('coordinates') and not c['coordinates']:c.update(coordinates=r['coordinates'],coordinateSourceName='당근부동산 단지 문서 구조화 좌표',coordinateSourceUrl=r['sourceUrl'],coordinateVerifiedAt=r['collectedAt'])
 if not c['households']:c['households']=r.get('households')
 if not c['approvalDate'] and r.get('approvalDate'):c['approvalDate']=r['approvalDate'];c['year']=int(r['approvalDate'][:4])

group_file=DATA/'verified-unit-groups.json'
for group in json.loads(group_file.read_text(encoding='utf-8')).get('groups',[]) if group_file.exists() else []:
 members=[c for c in complexes if set(c['officialIds']) & set(group['officialIds'])]
 if len(members)>1 and sum(c['households'] or 0 for c in members)==group['households']:
  c=management_group(members,group['name'],group['households']);c['buildingCount']=group.get('buildingCount');c['sources'].append({'name':group['sourceName'],'url':group['sourceUrl'],'date':group['verifiedAt']})

hogang=read('hogang-public.json');hogang_mapped=0
for r in hogang.get('rows',[]):
 c=match_public(r.get('name',''),r.get('address',''),r.get('legalDong'),num(r.get('households')))
 if not c:
  review.append({'category':'hogang-unmatched','id':r.get('id'),'name':r.get('name'),'address':r.get('address')});continue
 hogang_mapped+=1;c['hogangUrl']=r['sourceUrl'];c.setdefault('communityEvidence',[]).append(r.get('reviewEvidence',{}));c.setdefault('marketObservations',[]).append({'provider':'호갱노노',**r.get('marketObservation',{}),'pageUrl':r['sourceUrl']})
 c['providerLinks']=sorted(set(c.get('providerLinks',[])+r.get('providerLinks',[])))
 if r.get('coordinates') and not c['coordinates']:c.update(coordinates=r['coordinates'],coordinateSourceName='호갱노노 공개 단지 원문 좌표',coordinateSourceUrl=r['sourceUrl'],coordinateVerifiedAt=r.get('collectedAt'))
 existing_urls={p['url'] for p in c['plans']};c['plans'] += [p for p in r.get('plans',[]) if p['url'] not in existing_urls]
 c['sources'].append({'name':'호갱노노 공개 단지 원문','url':r['sourceUrl'],'date':r.get('collectedAt')})

kb=read('kb-public.json');kb_mapped=0
for r in kb.get('rows',[]):
 if r.get('main',{}).get('매물종별구분')!='01':continue
 c=match_public(r.get('name',''),r.get('address',''),r.get('legalDong'),num(r.get('households')))
 if not c:
  review.append({'category':'kb-unmatched','id':r.get('id'),'name':r.get('name'),'address':r.get('address')});continue
 kb_mapped+=1;c.setdefault('sourceTypes',[]).extend(type_records(r))
 c.setdefault('kbRecords',[]).append({'id':r['id'],'name':r['name'],'sourceUrl':r['sourceUrl'],'checkedAt':r['checkedAt'],'saleRegistrationCount':num(r['main'].get('매매건수')),'leaseRegistrationCount':num(r['main'].get('전세건수')),'rentRegistrationCount':num(r['main'].get('월세건수'))})
 links=[f"https://new.land.naver.com/complexes/{t['naverComplexId']}" for t in type_records(r) if t.get('naverComplexId')]
 c['providerLinks']=sorted(set(c.get('providerLinks',[])+links))
 existing_urls={p['url'] for p in c['plans']};c['plans'] += [p for p in public_plans(r) if p['url'] not in existing_urls]
 c['sources'].append({'name':'KB부동산 공개 단지·평형 자료','url':r['sourceUrl'],'date':r['checkedAt']})

operator_mapped=0
for filename in ['lh-plans.json','rental-extra-plans.json','operator-verified-plans.json','geps-verified-plans.json','hayan-verified-plans.json']:
 for r in read(filename).get('rows',[]):
  c=match_public(r.get('name',''),r.get('address',''))
  if not c:
   review.append({'category':'official-plan-unmatched','name':r.get('name'),'address':r.get('address'),'source':filename});continue
  operator_mapped+=1
  known={p['url'] for p in c['plans']}
  for p in r.get('plans',[]):
   if p.get('attachmentUrl','').endswith('fileid=29622765'):continue
   if p['url'] not in known:c['plans'].append(p);known.add(p['url'])
  c['sources'].append({'name':'임대 운영기관 공식 도면 자료','url':r['sourceUrl'],'date':r['checkedAt']})

coverage=[];source_total=0;matched=0;unmatched=[]
for path in sorted(SRC.glob('trades-*.json')):
 d=json.loads(path.read_text(encoding='utf-8'));rows=d.get('rows',[])
 if len(rows)!=d.get('announcedCount'):review.append({'category':'trade-count-mismatch','file':path.name});continue
 year=int(path.stem.split('-')[-1]);coverage.append({'year':year,'from':d['from'],'to':d['to'],'sourceRows':len(rows),'collectedAt':d['collectedAt']});source_total+=len(rows)
 for row in rows:
  dong,parcel=address_parts(row.get('시군구','')+' '+row.get('번지',''))
  name=row.get('단지명','').strip();cs=parcel_index[(dong,parcel)]
  exact=[c for c in cs if norm(name) in {norm(a) for a in c['aliases']}]
  c=exact[0] if len(exact)==1 else cs[0] if len(cs)==1 else None
  if not c and len(cs)>1:
   scores=sorted((max(SequenceMatcher(None,norm(name),norm(a)).ratio() for a in v['aliases']),v['id']) for v in cs)
   if scores[-1][0]>.65 and scores[-1][0]-scores[-2][0]>.15:c=next(x for x in cs if x['id']==scores[-1][1])
  if not c and not cs and dong in DONGS and parcel:
   c=add(name,f'경기도 성남시 분당구 {dong} {parcel}',{'name':'국토교통부 아파트 매매 자료제공','url':d['source'],'date':d['collectedAt']},year=num(row.get('건축년도')),road=row.get('도로명'),housing='아파트')
  if not c:unmatched.append({'dong':dong,'parcel':parcel,'name':name,'year':year,'candidates':[v['id'] for v in cs]});continue
  area=row.get('전용면적(㎡)',row.get('전용면적(제곱미터)'))
  try:
   area=float(area);price=int(row['거래금액(만원)'].replace(',',''));ym=row['계약년월'];day=int(row['계약일']);date=f'{ym[:4]}-{ym[4:]}-{day:02d}'
   if price<=0 or area<=0:raise ValueError()
  except (ValueError,TypeError,KeyError):review.append({'category':'malformed-trade','year':year,'row':row.get('NO'),'name':name});continue
  cancelled=row.get('해제사유발생일','').strip() not in ['','-']
  c['transactions'].append({'date':date,'area':area,'price':price,'floor':row.get('층','미확인'),'tradeType':row.get('거래유형') or '원자료 미표기','cancelled':cancelled,'cancelledAt':row.get('해제사유발생일') if cancelled else None,'sourceRow':str(year)+':'+str(row.get('NO')),'sourceName':name,'sourceUrl':d['source'],'collectedAt':d['collectedAt']});matched+=1
  if name not in c['aliases']:c['aliases'].append(name)

listings=read('portal-listings.json')
for l in listings.get('rows',[]):
 c=next((c for c in complexes if c.get('portalId')==str(l.get('portalComplexId'))),None)
 if not c or l.get('price') is None:continue
 if l.get('legalDong') and l['legalDong']!=c['legalDong']:review.append({'category':'listing-dong-mismatch','id':l.get('id')});continue
 c['listings'].append(l)

admins=[];boundary=read('administrative-dongs.geojson')
for f in boundary.get('features',[]):
 p=f['properties'];name=p.get('adm_nm','').split()[-1];admins.append({'id':str(p.get('adm_cd2') or p.get('adm_cd')),'name':name,'rings':[simplify(r,.00002) for r in rings(f)],'complexIds':[]})
for c in complexes:
 if c['coordinates']:
  matches=[a for a in admins if any(pin_in_ring(c['coordinates'],r) for r in a['rings'])]
  if len(matches)==1:c['administrativeDong']=matches[0]['name'];matches[0]['complexIds'].append(c['id'])

# Stable original 24 IDs are preserved when address and official name identify them.
presets={('구미동','202'):'m2',('구미동','211'):'m1',('구미동','201'):'m3',('구미동','220'):'m4',('구미동','221'):'m5',('구미동','225'):'m6',('구미동','242'):'m7',('구미동','222'):'m10',('구미동','213'):'m11',('구미동','212'):'m12',('구미동','77'):'k1',('구미동','88'):'k2',('구미동','66'):'k3',('구미동','63'):'k4',('구미동','110'):'h5',('금곡동','143'):'cseong',('금곡동','176'):'cgy',('금곡동','177'):'c1',('금곡동','141'):'cdae',('금곡동','180'):'cyu',('금곡동','133'):'c9',('금곡동','181'):'challa',('금곡동','125'):'cgov',('금곡동','132'):'cdong'}
id_changes={}
for c in complexes:
 if (c['legalDong'],c['parcel']) in presets and len(parcel_index[(c['legalDong'],c['parcel'])])==1:
  old=c['id'];c['id']=presets[(c['legalDong'],c['parcel'])];id_changes[old]=c['id']
for a in admins:a['complexIds']=[id_changes.get(i,i) for i in a['complexIds']]
abbr_counts=Counter()
for c in sorted(complexes,key=lambda c:(c['legalDong'],c['name'])):
 match=re.search(r'(무지개|까치|하얀|청솔|양지|푸른|정든|한솔|샛별|장미|탑|목련|매화|봇들|산운|백현|아름|이매|느티|상록|낙생|판교원|원마을|시범|효자촌)',c['name'])
 c['village']=match[1]+'마을' if match and not match[1].endswith('마을') else match[1] if match else None
 if c['id'] in presets.values():
  pid=c['id'];c['abbr']=('무'+pid[1:] if pid.startswith('m') else '까'+pid[1:] if pid.startswith('k') else '하5' if pid=='h5' else {'cseong':'청성','cgy':'청계','c1':'청1','cdae':'청대','cyu':'청유','c9':'청9','challa':'청한','cgov':'청5','cdong':'청동'}.get(pid,pid))
 else:
  base=(match[1][0] if match else c['name'][:1]);number=re.search(r'(\d+)단지',c['name']);base+=number[1] if number else ''
  abbr_counts[(c['legalDong'],base)]+=1;c['abbr']=base+(str(abbr_counts[(c['legalDong'],base)]) if not number else '')
 c['transactions'].sort(key=lambda t:t['date'],reverse=True);valid=[t for t in c['transactions'] if not t['cancelled']];c['transactionCount']=len(valid);c['latestTrade']={k:valid[0][k] for k in ['date','area','price']} if valid else None
 c['tradeCoverageComplete']=len(coverage)==int(NOW[:4])-2006+1;c['tradeCoverage']=coverage;c['tradeSourceTotal']=source_total
 y=int(NOW[:4]);month=int(NOW[5:7])-2
 if month<1:month+=12;y-=1
 periods=[{'year':yr,'count':sum(int(t['date'][:4])==yr and int(t['date'][5:7])<=month for t in valid) if yr in {p['year'] for p in coverage} else None,'from':f'{yr}-01-01','to':f'{yr}-{month:02d}'} for yr in [y-2,y-1,y]]
 current=periods[2]['count'];previous=periods[1]['count'];c['periodStats']={'year':y,'throughMonth':month,'periods':periods,'current':current,'previous':previous,'change':(current-previous)/previous*100 if previous and current is not None else None,'turnover':current/c['households']*100 if c['households'] and current is not None else None}
 c['reviewEvidence']=c['reviewEvidence'] or {'count':0,'topics':[],'sourceUrls':[],'status':'public-review-source-not-matched'}

# Build independent geographic layers; no online tiles or fabricated footprint.
osm=read('osm.json');geo={'source':osm.get('source'),'collectedAt':osm.get('collectedAt'),'license':'© OpenStreetMap contributors · ODbL 1.0','adminSource':boundary.get('source'),'adminLicense':boundary.get('license'),'bounds':[127.004,37.318,127.191,37.464],'admin':admins,'roads':[],'water':[],'rail':[],'parks':[],'stations':[],'schools':[]}
for f in osm.get('elements',[]):
 tags=f.get('tags',{});name=tags.get('name','');pts=[[round(p['lon'],6),round(p['lat'],6)] for p in f.get('geometry',[])];center=f.get('center') or (f if f.get('lat') else None)
 coord=[center['lon'],center['lat']] if center else None
 if coord and tags.get('building')=='apartments' and tags.get('addr:street') and tags.get('addr:housenumber'):
  key=road_key(tags['addr:street']+' '+tags['addr:housenumber']);matches=[c for c in complexes if not c['coordinates'] and road_key(c.get('roadAddress'))==key]
  if len(matches)==1:matches[0].update(coordinates=coord,coordinateSourceName='OpenStreetMap 동일 도로명 공동주택 건물 위치',coordinateSourceUrl=f"https://www.openstreetmap.org/{f['type']}/{f['id']}",coordinateVerifiedAt=osm.get('collectedAt'))
 if tags.get('highway') and pts:geo['roads'].append({'name':name,'type':tags['highway'],'points':simplify(pts,.000035)})
 elif tags.get('waterway') and pts:geo['water'].append({'name':name,'points':simplify(pts,.000025),'polygon':False})
 elif tags.get('natural')=='water' and pts:geo['water'].append({'name':name,'points':simplify(pts,.000025),'polygon':True})
 elif tags.get('railway') in ['rail','subway','light_rail'] and pts:geo['rail'].append({'name':name,'points':simplify(pts,.000035)})
 elif tags.get('railway')=='station' and coord:geo['stations'].append({'name':name,'coordinates':coord,'osmId':f['id']})
 elif tags.get('amenity')=='school' and coord:geo['schools'].append({'name':name,'coordinates':coord,'osmId':f['id']})
 elif tags.get('leisure')=='park' and pts:geo['parks'].append({'name':name,'points':simplify(pts,.00004)})
 # A named OSM residential polygon may provide an alternate exact source point.
 if tags.get('landuse')=='residential' and name and coord:
  matches=[c for c in complexes if not c['coordinates'] and norm(c['name'])==norm(name)]
  if len(matches)==1:matches[0].update(coordinates=coord,coordinateSourceName='OpenStreetMap 명명 주거구역 중심',coordinateSourceUrl=f"https://www.openstreetmap.org/{f['type']}/{f['id']}",coordinateVerifiedAt=osm.get('collectedAt'))
write(DATA/'geo.json',geo)
for c in complexes:
 if c['coordinates'] and not c['administrativeDong']:
  matches=[a for a in admins if any(pin_in_ring(c['coordinates'],r) for r in a['rings'])]
  if len(matches)==1:c['administrativeDong']=matches[0]['name'];matches[0]['complexIds'].append(c['id'])

legal=[{'name':d,'complexIds':[c['id'] for c in complexes if c['legalDong']==d]} for d in DONGS]
audit={'generatedAt':NOW,'citySourceRows':len(city_rows),'rebSourceRows':len(reb_rows),'rebApartmentRows':sum(r.get('단지종류')=='1' for r in reb_rows),'kaptRows':len(krows),'complexes':len(complexes),'coordinateCount':sum(bool(c['coordinates']) for c in complexes),'missingCoordinates':[{'id':c['id'],'name':c['name'],'address':c['address']} for c in complexes if not c['coordinates']],'tradePeriods':coverage,'sourceTradeRows':source_total,'matchedTradeRows':matched,'unmatchedTradeRows':len(unmatched),'reviewQueue':review,'unmatchedTrades':unmatched,'portalComplexes':len(portal_rows),'withPlans':sum(bool(c['plans']) for c in complexes),'withReviews':sum(c['reviewEvidence'].get('count',0)>0 for c in complexes),'observedListings':sum(len(c['listings']) for c in complexes),'legalDongs':len(legal),'administrativeDongs':len(admins)}
write(DATA/'audit.json',audit)
apt_ids={str(r.get('단지고유번호','')).strip() for r in reb_rows if r.get('단지종류')=='1'}
mapped_ids={str(i) for c in complexes for i in c['officialIds']}
audit.update(officialApartmentIds=len(apt_ids),mappedOfficialApartmentIds=len(apt_ids & mapped_ids),unmappedOfficialApartmentIds=sorted(apt_ids-mapped_ids),exactPlanRecords=sum(sum(p.get('typeMatch')=='exact-source-type-area' for p in c['plans']) for c in complexes),withLivingInsights=sum(bool(c.get('livingInsights')) for c in complexes),withListings=sum(bool(c['listings']) for c in complexes),withPlansMissing=[{'id':c['id'],'name':c['name']} for c in complexes if not c['plans']])
audit.update(hogangSourceRows=len(hogang.get('rows',[])),hogangMappedRows=hogang_mapped,withPublicCommunitySamples=sum(any(e.get('count',0)>0 for e in c.get('communityEvidence',[])) for c in complexes),publicCommunitySampleCount=sum(sum(e.get('count',0) for e in c.get('communityEvidence',[])) for c in complexes))
audit['withReviews']=sum(c['reviewEvidence'].get('count',0)>0 or any(e.get('count',0)>0 for e in c.get('communityEvidence',[])) for c in complexes)
audit.update(kbSourceRows=len(kb.get('rows',[])),kbMappedRows=kb_mapped,withKBTypes=sum(bool(c.get('sourceTypes')) for c in complexes),kbTypeRecords=sum(len(c.get('sourceTypes',[])) for c in complexes),officialOperatorPlanMatches=operator_mapped)
audit.update(withExactAreaPlans=sum(any(p.get('exclusiveArea') for p in c['plans']) for c in complexes),withLabelledTypePlans=sum(any(p.get('typeMatch')=='source-labelled-type-sheet' for p in c['plans']) for c in complexes))
write(DATA/'audit.json',audit)
summaries=[]
for c in complexes:
 book={**c,'generatedAt':NOW};write(BOOKS/(c['id']+'.json'),book)
 summaries.append({k:v for k,v in c.items() if k not in ['transactions','tradeCoverage','tradeSourceTotal','reviewEvidence','livingInsights','communityEvidence','marketObservations','plans','listings','sourceTypes','kbRecords']})
manifest={'schemaVersion':2,'version':'RealtyBooks 1.0 · Bundang Edition','generatedAt':NOW,'scope':'성남시 분당구 18개 법정동 · 공식 아파트 식별정보와 성남시 공동주택 목록 대조','complexes':summaries,'legalDongs':legal,'adminDongs':[{k:v for k,v in a.items() if k!='rings'} for a in admins],'coverage':{k:v for k,v in audit.items() if k not in ['reviewQueue','unmatchedTrades','missingCoordinates','withPlansMissing']},'sources':[{'name':'성남시 공동주택 현황','url':city.get('source'),'rows':len(city_rows)},{'name':'한국부동산원 단지 식별정보','url':reb.get('source'),'rows':len(reb_rows)},{'name':'K-apt 공개 위치','url':locations.get('source'),'rows':len(locs)},{'name':'국토부 실거래가 공개 자료제공','url':'https://rt.molit.go.kr/pt/xls/xls.do','rows':source_total}]}
write(DATA/'manifest.json',manifest)
redirects={**registry_redirects,**id_changes}
for old_id in list(redirects):
 target=redirects[old_id];visited={old_id}
 while target in redirects and target not in visited:
  visited.add(target);target=redirects[target]
 redirects[old_id]=target
manifest['redirects']={k:v for k,v in redirects.items() if k!=v}
write(DATA/'manifest.json',manifest)
active_ids={c['id'] for c in complexes}
for obsolete in BOOKS.glob('*.json'):
 if obsolete.stem not in active_ids:
  assert obsolete.resolve().parent==BOOKS.resolve()
  obsolete.unlink()
print(json.dumps({k:v for k,v in audit.items() if k not in ['reviewQueue','unmatchedTrades','missingCoordinates']},ensure_ascii=False))

# Preserve evidence-dated observations on every daily assembly.
from snapshot_asking import capture
capture(ROOT)
