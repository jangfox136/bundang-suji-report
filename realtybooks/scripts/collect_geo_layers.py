"""Small documented Overpass queries instead of one expensive district query."""
import json,time
from pathlib import Path
from datetime import datetime,timezone,timedelta
import requests
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'data'/'sources';OUT.mkdir(parents=True,exist_ok=True)
NOW=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds')
BBOX='37.31,127.00,37.47,127.20'
QUERIES={
 'roads':f'way[highway~"^(motorway|trunk|primary|secondary|tertiary)$"]({BBOX});',
 'water':f'(way[waterway~"^(river|stream)$"]({BBOX});way[natural=water]({BBOX}););',
 'rail':f'way[railway~"^(rail|subway|light_rail)$"]({BBOX});',
 'stations':f'(node[railway=station]({BBOX});node[public_transport=station]({BBOX}););',
 'schools':f'nwr[amenity=school]({BBOX});',
 'parks':f'way[leisure=park]({BBOX});'
}
all_elements={};report=[]
s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
for name,body in QUERIES.items():
 query='[out:json][timeout:70];'+body+('out center;' if name in ['schools','stations'] else 'out geom;')
 error=[];success=False
 for endpoint in ['https://overpass-api.de/api/interpreter','https://overpass.private.coffee/api/interpreter']:
  try:
   r=s.post(endpoint,data={'data':query},timeout=95);r.raise_for_status();data=r.json()
   if data.get('remark') and not data.get('elements'):raise ValueError(data['remark'][:120])
   elements=data.get('elements',[])
   if not elements:raise ValueError('No records returned; must review before publishing')
   for x in elements:all_elements[(x['type'],x['id'])]=x
   report.append({'layer':name,'count':len(elements),'endpoint':endpoint,'query':query,'status':'collected'});success=True;print(name,len(elements),flush=True);break
  except Exception as e:error.append(str(e)[:180]);time.sleep(2)
 if not success:report.append({'layer':name,'status':'failed','errors':error});print('FAILED',name,error,flush=True)
 (OUT/'osm.json').write_text(json.dumps({'source':'OpenStreetMap public Overpass export','collectedAt':NOW,'license':'© OpenStreetMap contributors · ODbL 1.0','scope':'Bundang geographic context bounding box; some nearby-city features may be included','layers':report,'elements':list(all_elements.values())},ensure_ascii=False,separators=(',',':')),encoding='utf-8')
 time.sleep(2)
print('Collected',len(all_elements),'objects; failed layers:',[x['layer'] for x in report if x['status']=='failed'],flush=True)
