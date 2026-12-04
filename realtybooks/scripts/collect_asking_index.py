"""Fetch the aggregate dataset linked by aptsum's public /naver-index page.
No authentication or access-code endpoints. Preserve provider methodology and dates.
"""
from pathlib import Path
from datetime import datetime,timezone
import ast,json,math,re,urllib.request
ROOT=Path(__file__).resolve().parents[1]
SOURCE='https://raw.githubusercontent.com/marine26k-sys/aptsum/refs/heads/main/data/listing-ask-price-bands.json'
def fetch(url):
 with urllib.request.urlopen(url,timeout=45) as response:return response.read().decode('utf-8')
def validate(data):
 assert isinstance(data.get('regions'),list) and len(data['regions'])>=90,'Incomplete region release'
 assert {'41135','41465'}<={r['lawd'] for r in data['regions']},'Missing Bundang/Suji'
 for region in data['regions']:
  assert region['priceBandVersion']==5 and isinstance(region['weekly'],list)
  for week in region['weekly']:
   assert re.fullmatch(r'\d{4}-\d{2}-\d{2}',week['weekStart'])
   for band,v in week['priceBands'].items():
    assert (str(band).isdigit() or band=='under4') and isinstance(v['count'],int) and v['count']>=0
    assert v['rate'] is None or isinstance(v['rate'],(int,float)) and math.isfinite(v['rate'])
 return data
def retain_history(old,new):
 """Keep older public weeks when a future provider release rotates its window."""
 prior={r['lawd']:r for r in old['regions']}
 for region in new['regions']:
  earlier=prior.get(region['lawd'])
  if not earlier:continue
  assert earlier['priceBandVersion']==region['priceBandVersion'],'Methodology changed'
  weeks={w['weekStart']:w for w in earlier['weekly']}
  weeks.update({w['weekStart']:w for w in region['weekly']})
  region['weekly']=[weeks[key] for key in sorted(weeks)]
  if earlier.get('asOf') and (not region.get('asOf') or earlier['asOf']>region['asOf']):region['asOf']=earlier['asOf']
 return new
def main():
 data=validate(json.loads(fetch(SOURCE)))
 text=fetch('https://aptsum.kr/shared/regions.mjs')
 regions=ast.literal_eval(re.search(r'export const REGIONS\s*=\s*(\[[\s\S]*?\]);',text).group(1))
 names={str(code):{'name':name,'province':province} for province,items in regions for name,code in items}
 for r in data['regions']:
  assert r['lawd'] in names,'Unmapped region'
  r.update(names[r['lawd']])
 data.update(fetchedAt=datetime.now(timezone.utc).isoformat(),sourceUrl='https://aptsum.kr/naver-index',dataSourceUrl=SOURCE,provider='아파트썸 공개 호가 집계',coverage='서울·경기·인천·부산 공개 집계 98개 지역 · 개별 매물 원본 미포함')
 dest=ROOT/'data/sources/asking-index.json'
 if dest.exists():
  old=json.loads(dest.read_text());assert data['generatedAt']>=old['generatedAt'],'Older release rejected'
  assert len(data['regions'])>=len(old['regions']),'Reduced coverage rejected'
  data=retain_history(old,data)
 temp=dest.with_suffix('.tmp');temp.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8');temp.replace(dest)
 print(json.dumps({'regions':len(data['regions']),'generatedAt':data['generatedAt'],'cells':sum(len(w['priceBands']) for r in data['regions'] for w in r['weekly'])}))
if __name__=='__main__':main()
