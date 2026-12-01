"""Collect additional public registry and K-apt public-map coordinate facts."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import csv,io,json,re,sys,time
import requests
from bs4 import BeautifulSoup
from pyproj import CRS,Transformer
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'data'/'sources';OUT.mkdir(exist_ok=True,parents=True)
NOW=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds')
def save(name,value):(OUT/name).write_text(json.dumps(value,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
def session():
 s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)';return s
def decode(b):
 for enc in ['utf-8-sig','cp949']:
  try:return b.decode(enc)
  except UnicodeDecodeError:pass
 return b.decode('utf-8',errors='replace')
def public_csv(pk):
 s=session();u=f'https://www.data.go.kr/data/{pk}/fileData.do';r=s.get(u,timeout=60);r.raise_for_status();html=decode(r.content)
 urls=[x.replace('\\/','/') for x in re.findall(r'"contentUrl"\s*:\s*"([^"]+)"',html)]
 dl=next((x for x in urls if 'fileDownload' in x),None)
 if not dl:
  detail=re.search(r'name="publicDataDetailPk"\s+value="([^"]+)"',html)
  args=re.search(r"fn_fileDataDown\('(\d+)',\s*'([^']+)'",html)
  detail_id=detail[1] if detail else args[2] if args else None
  if not detail_id:raise ValueError('Portal does not expose a public attachment reference')
  r=s.post('https://www.data.go.kr/tcs/dss/selectFileDataDownload.do',data={'publicDataPk':str(pk),'publicDataDetailPk':detail_id,'fileDetailSn':'1','publicDataTyCode':'PR0051'},headers={'Referer':u,'X-Requested-With':'XMLHttpRequest'},timeout=60);r.raise_for_status();d=r.json()
  dl=f"https://www.data.go.kr/cmm/cmm/fileDownload.do?atchFileId={d['atchFileId']}&fileDetailSn={d.get('fileDetailSn',1)}&insertDataPrcus=N"
 r=s.get(dl,headers={'Referer':u},timeout=180);r.raise_for_status();text=decode(r.content)
 rows=list(csv.DictReader(io.StringIO(text)))
 # Keep only Bundang rows. PNU prefixes provide an exact administrative identity.
 selected=[x for x in rows if any('분당구' in v or str(v).startswith('41135') for v in x.values() if isinstance(v,str))]
 if pk==15000796 and not selected:raise ValueError('City file contains no Bundang records')
 return {'source':u,'downloadUrl':dl,'fetchedAt':NOW,'sourceRows':len(rows),'rows':selected,'columns':list(rows[0]) if rows else [],'license':'공공데이터포털 이용허락범위 제한 없음'}
def collect_kapt():
 s=session();url='https://www.k-apt.go.kr/kaptinfo/openKaptLocation.do';r=s.get(url,timeout=65);r.raise_for_status();soup=BeautifulSoup(decode(r.content),'html.parser')
 token=soup.select_one('input[name="_csrf"]')
 if not token:raise ValueError('Public map page does not expose its normal anonymous CSRF field')
 form={'bjdCode':'41','searchDate':NOW[:7].replace('-',''),'_csrf':token['value']}
 proj='+proj=tmerc +lat_0=38 +lon_0=127.0028902777778 +k=1 +x_0=200000 +y_0=500000 +ellps=bessel +units=m +no_defs +towgs84=-115.80,474.99,674.11,1.16,-2.31,-1.63,6.43'
 transform=Transformer.from_crs(CRS.from_proj4(proj),'EPSG:4326',always_xy=True)
 out=[];keys=set()
 for endpoint in ['getKaptInfo_poi.do','getKaptList.do']:
  r=s.post('https://www.k-apt.go.kr/kaptinfo/'+endpoint,data=form,headers={'Referer':url,'X-Requested-With':'XMLHttpRequest'},timeout=90);r.raise_for_status();rows=r.json().get('resultList',[])
  if not rows:raise ValueError('Public map returned no records')
  keys.update(k for row in rows for k in row)
  selected=[]
  for row in rows:
   code=str(row.get('bjdCode') or row.get('bjdcode') or row.get('bjdCd') or '')
   joined=' '.join(str(v) for v in row.values())
   if not code.startswith('41135') and '분당구' not in joined and '성남분당' not in joined:continue
   clean={k:v for k,v in row.items() if not re.search('tel|phone|email|contact|nmber',k,re.I)}
   x=row.get('xCoord',row.get('x',row.get('pointX')));y=row.get('yCoord',row.get('y',row.get('pointY')))
   if x and y:
    lon,lat=transform.transform(float(x),float(y))
    if 126.9<lon<127.3 and 37.25<lat<37.5:clean['wgs84']=[round(lon,7),round(lat,7)]
   selected.append(clean)
  out.append({'endpoint':endpoint,'records':selected,'sourceCount':len(rows)})
 save('kapt-locations.json',{'source':url,'fetchedAt':NOW,'coordinateProjection':proj,'projectionSource':'https://www.k-apt.go.kr/knew/js/knew_map.js?v=2','keys':sorted(keys),'datasets':out})
 print('K-apt coordinate source',[(x['endpoint'],len(x['records'])) for x in out],flush=True)
if __name__=='__main__':
 for pk,name in [(15000796,'city-current-registry.json'),(15106861,'reb-complex-identifiers.json')]:
  try:
   d=public_csv(pk);save(name,d);print('PUBLIC CSV',pk,len(d['rows']),'Bundang rows',d['columns'],flush=True)
  except Exception as e:save(name,{'source':f'https://www.data.go.kr/data/{pk}/fileData.do','error':str(e)[:300],'fetchedAt':NOW});print('FAILED',pk,str(e),flush=True)
 try:collect_kapt()
 except Exception as e:save('kapt-locations.json',{'error':str(e)[:300],'fetchedAt':NOW});print('FAILED coordinates',str(e),flush=True)
