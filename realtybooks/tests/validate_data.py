"""Check source accounting and generated data integrity, never invent missing data."""
from pathlib import Path
import json,math
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads((ROOT/p).read_text(encoding='utf-8'))
m=read('data/manifest.json');a=read('data/audit.json')
assert len(m['legalDongs'])==18 and len(m['adminDongs'])==22
assert [p['year'] for p in a['tradePeriods']]==list(range(2006,int(m['generatedAt'][:4])+1))
assert a['sourceTradeRows']==a['matchedTradeRows']+a['unmatchedTradeRows']
assert a['sourceTradeRows']>10000
ids=[c['id'] for c in m['complexes']];assert len(ids)==len(set(ids))
valid_count=0
for c in m['complexes']:
 b=read('data/books/'+c['id']+'.json');assert b['id']==c['id']
 assert b['legalDong'] in [d['name'] for d in m['legalDongs']]
 if b['coordinates']:
  lon,lat=b['coordinates'];assert 126.9<lon<127.3 and 37.2<lat<37.6
  assert b['coordinateSourceUrl']
 for t in b['transactions']:
  assert isinstance(t['price'],int) and t['price']>0
  assert t['area']>0 and math.isfinite(t['area']) and t['sourceUrl']
  valid_count+=not t['cancelled']
 assert b['transactionCount']==sum(not t['cancelled'] for t in b['transactions'])
 for l in b['listings']:assert l['price']>0 and l['sourceUrl']
 for p in b.get('plans',[]):
  assert p['sourceUrl']
  assert p['exclusiveArea'] is not None and p['exclusiveArea']>0 or p['exclusiveArea'] is None and p['typeMatch']=='source-labelled-type-sheet'
  assert not p.get('attachmentUrl','').endswith('fileid=29622765'), 'Known mislabeled source image must not be assigned'
  if p['url'].startswith('assets/'):
   target=(ROOT/p['url']).resolve();assert target.is_relative_to((ROOT/'assets').resolve()) and target.is_file()
 type_ids=set()
 for t in b.get('sourceTypes',[]):
  assert t['exclusiveArea']>0 and t['sourceUrl'].startswith('https://kbland.kr/se/c/')
  key=(t['providerComplexId'],t['id']);assert key not in type_ids;type_ids.add(key)
  for count in ['saleRegistrationCount','leaseRegistrationCount','rentRegistrationCount']:
   assert t[count] is None or isinstance(t[count],int) and t[count]>=0
  assert 'price' not in t
 assert c['periodStats']==b['periodStats']
assert valid_count==sum(c['transactionCount'] for c in m['complexes'])
print('Data integrity passed:',len(ids),'books;',a['sourceTradeRows'],'source trades;',a['matchedTradeRows'],'mapped;',a['unmatchedTradeRows'],'in review')
