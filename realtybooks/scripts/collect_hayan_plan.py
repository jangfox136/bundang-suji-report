"""Retrieve a publicly licensed, unmodified Hayan floor-plan sheet with credit."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from urllib.parse import urljoin
import requests,json,base64
from bs4 import BeautifulSoup
ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'data/sources';DEST=ROOT/'assets/official';DEST.mkdir(parents=True,exist_ok=True)
url='https://gni40.tistory.com/entry/성남-분당하얀마을6단지-50년-공공임대-청약-정보'
s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
r=s.get(url,timeout=40,allow_redirects=False);r.raise_for_status();soup=BeautifulSoup(r.text,'html.parser')
matches=[img for img in soup.select('img') if '평면도' in img.get('alt','') and any(x in img.get('alt','') for x in ['하얀','37 38 39'])]
if len(matches)!=1:raise ValueError('Expected one source-labelled Hayan floor-plan sheet')
img=matches[0];image_url=urljoin(r.url,img.get('src',''));f=s.get(image_url,timeout=40,allow_redirects=False);f.raise_for_status()
if not f.content.startswith(b'\xff\xd8'):raise ValueError('Original public image was not JPEG')
if not soup.select('a[href*="creativecommons.org/licenses/by-nc-nd"]'):raise ValueError('Public unmodified non-commercial image licence not found')
target=DEST/'hayan6-original-sheet.jpg';target.write_bytes(f.content);now=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds')
row={'name':'하얀마을(6단지)(공공임대)','address':'경기도 성남시 분당구 미금일로 57','sourceUrl':r.url,'checkedAt':now,'plans':[{'url':'assets/official/'+target.name,'provider':'부동산노하우 공개 자료','exclusiveArea':None,'typeLabel':'37A · 37B · 38 · 39A · 39B','variant':'원문 타입별 도면 모음','sourceUrl':r.url,'typeMatch':'source-labelled-type-sheet','rights':'부동산노하우 · CC BY-NC-ND · 비영리 원본 그대로 표시 · 원문 출처 표기'}]}
(SRC/'hayan-verified-plans.json').write_text(json.dumps({'rows':[row]},ensure_ascii=False),encoding='utf-8')
(SRC/'hayan-preview.json').write_text(json.dumps({'sourceUrl':r.url,'image':'data:image/jpeg;base64,'+base64.b64encode(f.content).decode()},ensure_ascii=False),encoding='utf-8')
print('Preserved original publicly licensed Hayan plan sheet; bytes:',len(f.content),flush=True)
