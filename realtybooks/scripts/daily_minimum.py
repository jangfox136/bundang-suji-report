"""Daily full-scope attempt; never promote partial listing samples to a census."""
from pathlib import Path
from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
from collections import Counter, defaultdict
import json, re, time, os
ROOT=Path(__file__).resolve().parents[1]
DEADLINE=float('inf')
def num(x):
 try:
  n=Decimal(str(x).replace(',',''));return float(n) if n.is_finite() and n>0 else None
 except (InvalidOperation,TypeError,ValueError):return None
def normalize(a,stamp):
 floor=str(a.get('floorInfo','')).split('/')[0]
 area=num(a.get('area2'));price=num(a.get('dealOrWarrantPrc'))
 # Naver textual 억 prices must be parsed explicitly, never as bare numbers.
 raw=str(a.get('dealOrWarrantPrc','')).replace(',','').replace(' ','')
 if '억' in raw:
  bits=raw.split('억');price=(num(bits[0]) or 0)*10000+(num(bits[1]) or 0)
 if a.get('tradeTypeCode')!='A1' or not area or not price or not price.is_integer():return None
 return {'id':str(a.get('articleNo','')),'area':area,'price':int(price),'floor':int(floor) if re.fullmatch(r'\d+',floor) else None,'building':a.get('buildingName'),'direction':a.get('direction'),'type':a.get('areaName'),'checkedAt':stamp,'sourceUrl':'https://new.land.naver.com/complexes?articleNo='+str(a.get('articleNo','')),'provider':'네이버부동산'}
def collect(cid,session,stamp):
 import requests
 rows={};pages=[];seen=set()
 for page in range(1,1001):
  if time.monotonic()>DEADLINE:return list(rows.values()),False,pages,'run time budget exhausted'
  url=f'https://new.land.naver.com/api/articles/complex/{cid}'
  try:
   r=session.get(url,params={'realEstateType':'APT','tradeType':'A1','order':'prc','page':page},timeout=(5,15))
  except requests.RequestException as error:
   response=getattr(error,'response',None)
   if response is not None and response.status_code in (401,403,429):
    pages.append({'url':response.url,'status':response.status_code,'checkedAt':stamp})
    return list(rows.values()),False,pages,'access-limited'
   return list(rows.values()),False,pages,type(error).__name__+': '+str(error)[:160]
  pages.append({'url':r.url,'status':r.status_code,'checkedAt':stamp})
  if r.status_code in (401,403,429):return [],False,pages,'access-limited'
  r.raise_for_status();body=r.json()
  if not isinstance(body.get('articleList'),list) or not isinstance(body.get('isMoreData'),bool):raise ValueError('Unrecognized pagination response')
  ids=tuple(str(a.get('articleNo')) for a in body['articleList'])
  if ids in seen and body['isMoreData']:raise ValueError('Repeated page')
  seen.add(ids)
  for a in body['articleList']:
   v=normalize(a,stamp)
   if v and v['id']:rows[v['id']]=v
   else:return list(rows.values()),False,pages,'unparsed sale record'
  if not body['isMoreData']:return list(rows.values()),True,pages,None
  time.sleep(1)
 return list(rows.values()),False,pages,'pagination limit'

def coverage_status(rows):
 """Distinguish acquisition failure from partial provider samples."""
 if rows and all(row['complete'] for row in rows):
  return 'success'
 if any(row['complete'] or row.get('sampleMinimum') is not None for row in rows):
  return 'partial'
 return 'failed'

def public_samples(book, date):
 """Use attributed sale observations on their original evidence date only."""
 result=[]
 for listing in book.get('listings', []):
  area=listing.get('exclusiveArea') or (listing.get('area') if listing.get('areaKind')=='exclusive' else None)
  floor=listing.get('floorNumber')
  price=num(listing.get('price'))
  checked=listing.get('checkedAt')
  url=listing.get('sourceUrl', '')
  if listing.get('tradeType')!='매매' or listing.get('priceUnit')!='만원':
   continue
  if isinstance(floor,bool) or not isinstance(floor,(int,float)) or not float(floor).is_integer() or floor<2:
   continue
  if not num(area) or not price or not price.is_integer() or not checked or not url.startswith('https://'):
   continue
  try:
   observed=datetime.fromisoformat(checked)
   if observed.tzinfo is None:
    continue
   day=observed.astimezone(timezone(timedelta(hours=9))).date().isoformat()
  except (ValueError,TypeError):
   continue
  if day!=date:
   continue
  result.append({'id':str(listing.get('id') or url),'area':float(area),
                 'price':int(price),'floor':int(floor),'checkedAt':checked,
                 'sourceUrl':url,'provider':listing.get('provider','공개 매물 관측'),
                 'scope':'attributed-public-sample'})
 return result


def normalize_hogang(item, stamp, source_url):
 """Sale enum/deposit unit verified in public desktop.js; area requires a recorded pair."""
 # https://static.hogangnono.com/dist/261204.2/74021cb5ab/web/desktop.js
 if item.get('tradeType')!=0 or isinstance(item.get('tradeType'),bool) or item.get('itemStatus')!='open':
  return None
 if item.get('aptHash')!=source_url.rsplit('/',1)[-1]:
  return None
 if any(isinstance(item.get(key),bool) or not isinstance(item.get(key),(int,float)) for key in ['deposit','sizeM2']):
  return None
 floor=item.get('floor')
 area=num(item.get('sizeM2'))
 price=num(item.get('deposit'))
 if isinstance(floor,bool) or not isinstance(floor,(int,float)) or not float(floor).is_integer() or floor<2:
  return None
 if not area or not price or not price.is_integer() or not item.get('itemId'):
  return None
 return {'id':str(item['itemId']),'area':area,'price':int(price),'floor':int(floor),
         'checkedAt':stamp,'sourceUpdatedAt':item.get('updatedAt'),'sourceUrl':source_url,'provider':'호갱노노',
         'scope':'provider-public-sample'}


def verified_area_pair(item, book):
 exclusive=num(item.get('sizeM2'))
 supply=num(item.get('sizeContractM2'))
 if not exclusive or not supply:
  return False
 return any(num(record.get('exclusiveArea')) and num(record.get('supplyArea'))
            and abs(float(record['exclusiveArea'])-exclusive)<=.02
            and abs(float(record['supplyArea'])-supply)<=.02
            for record in book.get('sourceTypes',[]))

def collect_public_samples(books, session):
 """Refresh only previously attributed public endpoints; keep samples distinct."""
 owners=defaultdict(set)
 by_id={book['id']:book for book in books}
 for book in books:
  for observation in book.get('marketObservations',[]):
   url=observation.get('sourceUrl','')
   match=re.fullmatch(r'https://hogangnono.com/api/v2/apts/([A-Za-z0-9]+)/items',url)
   if observation.get('provider')=='호갱노노' and match and observation.get('pageUrl')=='https://hogangnono.com/apt/'+match[1]:
    owners[url].add(book['id'])
 samples=defaultdict(list)
 errors=Counter()
 attempted=0
 consecutive_errors=0
 for url,ids in owners.items():
  if len(ids)!=1:
   errors['provider complex ownership unresolved']+=1
   continue
  if time.monotonic()>DEADLINE:
   errors['sample collection time budget exhausted']+=1
   break
  attempted+=1
  try:
   response=session.get(url,timeout=(5,15))
   if response.status_code in (401,403,429):
    errors['sample service HTTP '+str(response.status_code)]+=1
    break
   response.raise_for_status()
   body=response.json()
   data=body.get('data') if isinstance(body,dict) else None
   if not isinstance(data,dict) or not isinstance(data.get('aptItems'),list):
    raise ValueError('Unrecognized public sample response')
   stamp=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds')
   # The endpoint is a provider sample; total counts never imply complete pages.
   page='https://hogangnono.com/apt/'+url.split('/')[-2]
   for item in data['aptItems']:
    if not verified_area_pair(item,by_id[next(iter(ids))]):
     continue
    row=normalize_hogang(item,stamp,page)
    if row:
     samples[next(iter(ids))].append(row)
   consecutive_errors=0
  except Exception as error:
   errors[type(error).__name__+': '+str(error)[:120]]+=1
   consecutive_errors+=1
   if consecutive_errors>=3:
    break
  time.sleep(.45)
 return samples,{'attempted':attempted,'mappedEndpoints':len(owners),'eligibleSampleCount':sum(len(rows) for rows in samples.values()),'errors':dict(errors)}

def collect_naver(owners, session, stamp, enabled=None):
 """Direct collection is opt-in until runner connectivity is independently verified."""
 if enabled is None:
  enabled=os.environ.get('REALTYBOOKS_NAVER_ENABLED')=='1'
 if not enabled:
  reason='provider disabled: Naver direct collection requires verified connectivity'
  return {cid:([],False,[],reason) for cid in owners},None,None
 import requests
 results={};halt=None;failures=0;access_status=None
 for cid,ids in owners.items():
  if len(ids)>1:results[cid]=([],False,[],'merged-complex ownership unresolved');continue
  if not halt and time.monotonic()>DEADLINE:halt='run time budget exhausted'
  if halt:results[cid]=([],False,[],'not attempted: '+halt);continue
  try:
   results[cid]=collect(cid,session,stamp)
   if results[cid][1]:
    failures=0
   elif results[cid][3]:
    failures+=1
    if failures>=3:halt='provider unavailable after three consecutive collection failures'
   if results[cid][3]=='access-limited':
    access_status=results[cid][2][-1]['status'];halt=f'HTTP {access_status}'
  except requests.Timeout as e:
   results[cid]=([],False,[],type(e).__name__+': '+str(e)[:160]);failures+=1
   if failures>=3:halt='provider unavailable after three consecutive request timeouts'
  except Exception as e:
   results[cid]=([],False,[],str(e)[:200]);failures+=1
   if failures>=3:halt='three collection errors: '+str(e)[:160]
  print(json.dumps({'complex':cid,'complete':results[cid][1],'error':results[cid][3]}),flush=True)
  time.sleep(1)
 return results,halt,access_status

def retain_same_day(previous, rows, stamp):
 """Retain successful observations with their original evidence timestamps."""
 prior={(row['complexId'],row['areaGroup']):row for row in previous}
 retained=[]
 for row in rows:
  old=prior.get((row['complexId'],row['areaGroup']))
  if old and old.get('complete') and not row['complete']:
   row={**old,'latestAttemptAt':stamp,'latestAttemptError':row.get('reason')}
  elif old and old.get('sampleWinner') and row.get('sampleMinimum') is None:
   row={**row,'sampleMinimum':old['sampleMinimum'],'sampleWinner':old['sampleWinner'],
        'sampleCount':old.get('sampleCount',0),'latestAttemptAt':stamp,
        'latestAttemptError':row.get('reason')}
  retained.append(row)
 return retained

def main():
 import requests
 global DEADLINE
 DEADLINE=time.monotonic()+min(2400,max(60,float(os.environ.get('REALTYBOOKS_MINIMUM_BUDGET_SECONDS','900'))))
 stamp=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds');date=stamp[:10]
 manifest=json.loads((ROOT/'data/manifest.json').read_text());books=[json.loads((ROOT/'data/books'/f"{c['id']}.json").read_text()) for c in manifest['complexes']]
 owners=defaultdict(set)
 for b in books:
  for t in b.get('sourceTypes',[]):
   if t.get('naverComplexId'):owners[str(t['naverComplexId'])].add(b['id'])
 from minimum_recovery import PublicSession,collect_daangn_samples,prioritize_sources
 previous_status=json.loads((ROOT/'data/daily-status.json').read_text(encoding='utf-8'))
 books=prioritize_sources(books,previous_status)
 session=PublicSession(lambda:DEADLINE);session.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
 results,halt,access_status=collect_naver(owners,session,stamp)
 live_samples,sample_audit=collect_public_samples(books,session)
 daangn_samples,daangn_audit=collect_daangn_samples(books,session,lambda:DEADLINE)
 for bid,values in daangn_samples.items():live_samples[bid].extend(values)
 rows=[];audits=[]
 for b in books:
  types=b.get('sourceTypes',[]);groups={int(t['exclusiveArea']) for t in types if num(t.get('exclusiveArea'))}
  groups.update(int(t['area']) for t in b.get('transactions',[]) if num(t.get('area')))
  groups.update(int(t['exclusiveArea']) for t in b.get('plans',[]) if num(t.get('exclusiveArea')))
  groups.update(int(t['area']) for t in live_samples.get(b['id'],[]) if num(t.get('area')))
  cids=sorted({str(t['naverComplexId']) for t in types if t.get('naverComplexId')})
  observed=[];samples=public_samples(b,date)+[sample for sample in live_samples.get(b['id'],[]) if sample['checkedAt'][:10]==date];complete=bool(cids);reasons=[]
  for cid in cids:
   vals,ok,pages,error=results[cid];observed.extend(vals);complete &= ok
   audits.append({'complexId':b['id'],'providerComplexId':cid,'pages':pages,'complete':ok,'error':error})
   if error:reasons.append(error)
  # Low/medium/high floor labels can contain first floor: exclude from minimum
  # and invalidate any assertion of a verified minimum for their area group.
  for area in sorted(groups) if groups else [None]:
   allarea=[v for v in observed if int(v['area'])==area]
   eligible={v['id']:v for v in allarea if v['floor'] and v['floor']>=2}
   ok=complete and not any(v['floor'] is None for v in allarea)
   winner=min(eligible.values(),key=lambda x:x['price'],default=None)
   samplearea=[v for v in samples if int(v['area'])==area]
   samplewinner=min([*eligible.values(),*samplearea],key=lambda x:x['price'],default=None)
   rows.append({'complexId':b['id'],'name':b['name'],'dong':b['legalDong'],'areaGroup':area,'types':[{k:t.get(k) for k in ['exclusiveArea','supplyArea','typeLabel','provider','sourceUrl']} for t in types if int(t['exclusiveArea'])==area],'minimum':winner['price'] if ok and winner else None,'sampleMinimum':samplewinner['price'] if samplewinner else None,'sampleWinner':samplewinner,'sampleCount':len(samplearea),'eligibleCount':len(eligible),'complete':ok,'status':'verified' if ok and winner else 'no-eligible-listings' if ok else 'unconfirmed','reason':'; '.join(reasons) or ('area/floor/mapping unavailable' if not ok else ''),'checkedAt':stamp,'winner':winner,'listings':list(eligible.values())})
 dest=ROOT/'data/daily-minimum.json';old=json.loads(dest.read_text()) if dest.exists() else {'days':[]}
 attempt_rows=list(rows)
 outcome=coverage_status(attempt_rows)
 existing=next((d for d in old['days'] if d['date']==date),None)
 if existing:
  rows=retain_same_day(existing['rows'],rows,stamp)
 day={'date':date,'checkedAt':stamp,'complexCount':len(books),'verifiedRows':sum(r['complete'] for r in rows),'priceRows':sum(r.get('minimum') is not None for r in rows),'sampleRows':sum(r.get('sampleMinimum') is not None for r in rows),'rows':rows,'audit':audits}
 old['days']=[d for d in old['days'] if d['date']!=date]+[day];old['days'].sort(key=lambda d:d['date'])
 old.update(schemaVersion=1,scope='성남시 분당구 전체 등록 단지 · 전체 전용 정수㎡ · 매매 · 확인층 2층 이상 · 가격 상한 없음',method='전용 소수점 버림. A/B 합산. 출처별 매물번호 중복 제거. 통합단지 귀속 불명·층 불명·조회 실패는 전수 최저 미확인. 과거 정상 관측의 날짜를 갱신하지 않음.')
 tmp=dest.with_suffix('.tmp');tmp.write_text(json.dumps(old,ensure_ascii=False,separators=(',',':')));tmp.replace(dest)
 statuspath=ROOT/'data/daily-status.json';status=json.loads(statuspath.read_text())
 stage={'name':'daily-minimum','checkedAt':stamp,'completedAt':datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds'),'runId':os.environ.get('GITHUB_RUN_ID'),'status':outcome,
        'verifiedRows':sum(r['complete'] for r in attempt_rows),'priceRows':sum(r.get('minimum') is not None for r in attempt_rows),
        'sampleRows':sum(r.get('sampleMinimum') is not None for r in attempt_rows),'retainedRows':sum(r is not p for r,p in zip(rows,attempt_rows)),'totalRows':len(rows),'complexCount':len(books),
        'accessLimited':access_status is not None,'accessHttpStatus':access_status,
        'stopReason':halt,'sourceSamples':sample_audit,'daangnSamples':daangn_audit,
        'transport':{host:dict(values) for host,values in session.audit.items()},
        'freshPriceRows':sum(r.get('minimum') is not None or r.get('sampleMinimum') is not None for r in attempt_rows),
        'missingPriceRows':sum(r.get('minimum') is None and r.get('sampleMinimum') is None for r in attempt_rows),'naverEnabled':os.environ.get('REALTYBOOKS_NAVER_ENABLED')=='1',
        'attemptedProviderComplexes':sum(1 for _,_,pages,error in results.values() if pages or error and not error.startswith('not attempted:') and error!='merged-complex ownership unresolved' and not error.startswith('provider disabled:')),
        'collectionErrors':dict(Counter(error for _,_,_,error in results.values() if error and not error.startswith('provider disabled:')))}
 status['steps']=[step for step in status.get('steps',[]) if step.get('name')!='daily-minimum']+[stage]
 status['status']='failed' if outcome=='failed' else 'partial' if outcome=='partial' or any(step.get('status')!='success' for step in status['steps']) else 'success'
 statuspath.write_text(json.dumps(status,ensure_ascii=False))
 print(json.dumps(stage),flush=True)
 if outcome=='failed':
  raise SystemExit('No verified coverage or current attributable sale prices; retained daily evidence, publication must report collection failure.')

if __name__=='__main__':main()
