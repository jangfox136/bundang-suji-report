"""Inspect publicly documented listing query fields and anonymous sale values."""
from pathlib import Path
import requests,json,re
from bs4 import BeautifulSoup
OUT=Path(__file__).resolve().parents[1]/'data/sources'
s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)';out=[]
url='https://hogangnono.com/apt/5d3f8';r=s.get(url,timeout=35,allow_redirects=False);r.raise_for_status()
payload=json.loads(BeautifulSoup(r.text,'html.parser').find('script',id='__HGNN_DATA__').get_text())
detail=payload['altState']['AptStore']['detail'];areas=[a.get('no') for a in detail['area'] if a.get('no') is not None]
for params in [{'tradeTypes':'0','limit':100,'offset':0},{'tradeTypes':'0','isDanjiDetailItem':'true','danjiDetailItemCount':100,'areaNos':','.join(str(n) for n in areas)}]:
 endpoint='https://hogangnono.com/api/v2/apts/5d3f8/items'
 try:
  r=s.get(endpoint,params=params,timeout=35,allow_redirects=False);row={'url':r.url,'status':r.status_code}
  if r.status_code in [401,403,429]:out.append(row);break
  if r.status_code==200:
   d=r.json().get('data',{});items=d.get('aptItems',[]);row.update(keys=list(d),count=d.get('aptItemTotalCount'),observed=len(items),samples=[{k:v for k,v in x.items() if k in ['itemId','aptHash','aptName','itemSource','tradeType','deposit','rent','sizeM2','sizeContractM2','floor','itemStatus']} for x in items[:3]])
  out.append(row)
 except requests.RequestException as e:out.append({'url':endpoint,'error':type(e).__name__})
asset=next((x['src'] for x in BeautifulSoup(r.text if 'html' in r.headers.get('Content-Type','') else '', 'html.parser').select('script[src]') if 'desktop.js' in x['src']),None)
asset=asset or 'https://static.hogangnono.com/dist/261201.1/ad76b5be0a/web/desktop.js'
try:
 text=s.get(asset,timeout=40,allow_redirects=False).text
 for path in ['/api/v2/items/list','/api/v2/items/apt/list','/api/v2/items/{itemId}']:
  at=text.find('path:'+json.dumps(path,separators=(',',':')))
  if at>=0:out.append({'publishedPath':path,'contract':text[max(0,at-100):at+3500]})
except requests.RequestException as e:out.append({'assetError':type(e).__name__})
(OUT/'hogang-market-probe.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8')
print('Public market contract inspection completed',flush=True)
