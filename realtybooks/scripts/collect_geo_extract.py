"""Extract local vector context from Geofabrik's public country OSM snapshot.

Avoids dependence on interactive Overpass capacity. The country file is temporary;
only public geographic objects in the Bundang context bbox enter the repository.
"""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from collections import Counter
import tempfile,json,osmium,requests
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'data'/'sources'
URL='https://download.geofabrik.de/asia/south-korea-latest.osm.pbf'
NOW=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds')
def inside(lon,lat):return 127.0<=lon<=127.20 and 37.31<=lat<=37.47
KEEP={'name','name:ko','highway','waterway','natural','railway','public_transport','amenity','leisure','landuse','building','addr:street','addr:housenumber'}
def tags(obj):return {t.k:t.v for t in obj.tags if t.k in KEEP}
class Context(osmium.SimpleHandler):
 def __init__(self):super().__init__();self.elements=[]
 def node(self,n):
  if not n.location.valid() or not inside(n.location.lon,n.location.lat):return
  t=tags(n)
  if t.get('railway')=='station' or t.get('public_transport')=='station' or t.get('amenity')=='school' or (t.get('name') and t.get('building')=='apartments'):
   self.elements.append({'type':'node','id':n.id,'tags':t,'lon':n.location.lon,'lat':n.location.lat})
 def way(self,w):
  t=tags(w)
  wanted=(t.get('highway') in ['motorway','trunk','primary','secondary','tertiary'] or t.get('waterway') in ['river','stream'] or t.get('natural')=='water' or t.get('railway') in ['rail','subway','light_rail'] or t.get('amenity')=='school' or t.get('leisure')=='park' or (t.get('name') and (t.get('landuse')=='residential' or t.get('building')=='apartments')))
  if not wanted:return
  pts=[{'lon':n.lon,'lat':n.lat} for n in w.nodes if n.location.valid()]
  if not pts or not any(inside(p['lon'],p['lat']) for p in pts):return
  center={'lon':(min(p['lon'] for p in pts)+max(p['lon'] for p in pts))/2,'lat':(min(p['lat'] for p in pts)+max(p['lat'] for p in pts))/2}
  self.elements.append({'type':'way','id':w.id,'tags':t,'geometry':pts,'center':center})
with tempfile.TemporaryDirectory() as directory:
 p=Path(directory)/'south-korea.osm.pbf'
 with requests.get(URL,stream=True,timeout=(30,180),headers={'User-Agent':'RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'}) as r:
  r.raise_for_status()
  with p.open('wb') as f:
   for chunk in r.iter_content(1024*1024):f.write(chunk)
 print('Downloaded public OSM snapshot:',p.stat().st_size,flush=True)
 h=Context();h.apply_file(str(p),locations=True,idx='flex_mem')
counts=Counter()
for e in h.elements:
 t=e['tags']
 for key in ['highway','waterway','railway','amenity','leisure','landuse','building']:
  if t.get(key):counts[key]+=1
assert counts['highway']>50 and counts['waterway']>5 and counts['railway']>5 and counts['amenity']>10,dict(counts)
data={'source':URL,'collectedAt':NOW,'license':'© OpenStreetMap contributors · ODbL 1.0','scope':'Bundang geographic context bbox; some nearby-city features may be included','method':'Public Geofabrik country snapshot, geographic and tag filter','counts':dict(counts),'elements':h.elements}
(OUT/'osm.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
print('Saved',len(h.elements),'public geographic objects:',dict(counts),flush=True)
