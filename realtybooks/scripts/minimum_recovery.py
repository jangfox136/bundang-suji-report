"""Resilient anonymous requests and a separately attributed listing source."""
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
import re, time
import requests

class PublicSession(requests.Session):
 def __init__(self, deadline):
  super().__init__()
  self.deadline=deadline
  self.audit=defaultdict(Counter)
  self.blocked={}
 def get(self, url, **kwargs):
  from urllib.parse import urlparse
  host=urlparse(url).hostname
  if host in self.blocked:
   raise RuntimeError('Provider access limited: HTTP '+str(self.blocked[host]))
  kwargs.update(timeout=(4,12),allow_redirects=False)
  for attempt in range(3):
   if time.monotonic()>self.deadline():
    raise TimeoutError('collection time budget exhausted')
   self.audit[host]['requests']+=1
   try:
    response=super().get(url,**kwargs)
    if response.status_code in (401,403,429):
     self.blocked[host]=response.status_code
     self.audit[host]['accessLimited']+=1
     response.raise_for_status()
    if response.status_code in (500,502,503,504) and attempt<2:
     self.audit[host]['retries']+=1
     time.sleep(attempt+1)
     continue
    response.raise_for_status()
    if 300<=response.status_code<400:
     raise ValueError('Unexpected source redirect; manual source review required')
    return response
   except (requests.Timeout,requests.ConnectionError):
    self.audit[host]['transportErrors']+=1
    if attempt==2:raise
    self.audit[host]['retries']+=1
    time.sleep(attempt+1)

def collect_daangn_samples(books, session, deadline):
 """Use links owned by today's complex page; never reuse unlinked old ads."""
 from portal_parser import parse_property_page
 from daily_minimum import public_samples
 owners=defaultdict(list)
 for book in books:
  url=book.get('portalUrl','')
  if re.fullmatch(r'https://realty.daangn.com/complexes/\d+/?',url or ''):
   owners[url].append(book)
 samples=defaultdict(list);errors=Counter();failures=0
 audit={'mappedEndpoints':len(owners),'attempted':0,'listingPages':0,'checkedComplexIds':[]}
 for url,peers in owners.items():
  if len(peers)!=1:
   errors['provider complex ownership unresolved']+=1
   continue
  if time.monotonic()>deadline():
   errors['collection time budget exhausted']+=1
   break
  book=peers[0];audit['attempted']+=1
  try:
   page=parse_property_page(session.get(url).text,url)
   if str(page.get('id'))!=url.rstrip('/').split('/')[-1] or page.get('legalDong')!=book.get('legalDong'):
    raise ValueError('Public complex identity changed')
   for link in page.get('listingUrls',[]):
    if not re.fullmatch(r'https://realty.daangn.com/articles/\d+/?',link):continue
    if time.monotonic()>deadline():break
    try:
     row=parse_property_page(session.get(link).text,link);audit['listingPages']+=1
     if str(row.get('id'))!=link.rstrip('/').split('/')[-1]:
      raise ValueError('Public article identity changed')
     if row.get('legalDong') and row['legalDong']!=book.get('legalDong'):
      raise ValueError('Public article location mismatch')
     stamp=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds')
     row.update(checkedAt=stamp,provider='당근부동산')
     samples[book['id']].extend(public_samples({'listings':[row]},stamp[:10]))
    except Exception as error:
     errors[type(error).__name__+': '+str(error)[:100]]+=1
     if getattr(session,'blocked',{}).get('realty.daangn.com'):raise
    time.sleep(.35)
   audit['checkedComplexIds'].append(book['id'])
   failures=0
  except Exception as error:
   errors[type(error).__name__+': '+str(error)[:100]]+=1;failures+=1
   if failures>=3 or getattr(session,'blocked',{}).get('realty.daangn.com'):break
  time.sleep(.35)
 audit.update(eligibleSampleCount=sum(len(rows) for rows in samples.values()),errors=dict(errors))
 return samples,audit

def prioritize_sources(books, status):
 """Rotate completed complexes behind those skipped on the previous run."""
 stage=next((s for s in status.get('steps',[]) if s.get('name')=='daily-minimum'),{})
 checked=set(stage.get('daangnSamples',{}).get('checkedComplexIds',[]))
 return sorted(books,key=lambda book:book['id'] in checked)
