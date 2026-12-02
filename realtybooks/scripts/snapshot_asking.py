"""Archive observed sale listings by their evidence date, never the build date."""
from pathlib import Path
from datetime import datetime
import json
ROOT=Path(__file__).resolve().parents[1]
def capture(root=ROOT):
 path=root/'data/asking-history.json'
 data=json.loads(path.read_text()) if path.exists() else {'schemaVersion':1,'observations':[]}
 rows={(r['complexId'],r['sourceUrl'],r['checkedAt']):r for r in data['observations']}
 manifest=json.loads((root/'data/manifest.json').read_text())
 for c in manifest['complexes']:
  book=json.loads((root/'data/books'/f"{c['id']}.json").read_text())
  for l in book.get('listings',[]):
   area=l.get('exclusiveArea') or (l.get('area') if l.get('areaKind')=='exclusive' else None)
   if l.get('tradeType')!='매매' or l.get('priceUnit')!='만원' or not l.get('sourceUrl') or not l.get('checkedAt'):continue
   if not isinstance(area,(int,float)) or area<=0 or not isinstance(l.get('price'),(int,float)) or l['price']<=0:continue
   try:datetime.fromisoformat(l['checkedAt'])
   except ValueError:continue
   r={k:l.get(k) for k in ['sourceUrl','checkedAt','provider','price','floorNumber','topFloor']}
   r.update(complexId=c['id'],name=c['name'],dong=c['legalDong'],area=round(area,2))
   rows[(r['complexId'],r['sourceUrl'],r['checkedAt'])]=r
 data['observations']=sorted(rows.values(),key=lambda r:(r['checkedAt'],r['complexId'],r['sourceUrl']))
 data['coverage']='공개 매매 매물 관측 표본 · 네이버 전수 / 실시간 최저호가 아님'
 data['latestObservedAt']=max((r['checkedAt'] for r in rows.values()),default=None)
 path.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
 return data
if __name__=='__main__':
 d=capture();print('Archived sale observations:',len(d['observations']))
