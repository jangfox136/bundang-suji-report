"""Inspect published public KB contracts; do not follow redirects."""
from pathlib import Path
import requests,json,re
OUT=Path(__file__).resolve().parents[1]/'data'/'sources'
s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
out=[]
for url in ['https://kbland.kr/pc.426a2828dca990b33a81.js','https://kbland.kr/chunk-common.426a2828dca990b33a81.js']:
 try:
  r=s.get(url,timeout=40,allow_redirects=False);t=r.text
  contexts=[]
  for word in ['complexFilter','stutCdFilter','propList/','land-property','기본평면도노출여부']:
   for m in list(re.finditer(re.escape(word),t))[:12]:contexts.append({'term':word,'text':t[max(0,m.start()-450):m.end()+600]})
  out.append({'url':url,'status':r.status_code,'contexts':contexts})
 except requests.RequestException as e:out.append({'url':url,'error':type(e).__name__})
try:
 r=s.get('https://api.kbland.kr/land-complex/complex/typInfo',params={'단지기본일련번호':4656},timeout=40,allow_redirects=False)
 a=r.json()['dataBody']['data'][0]
 out.append({'typeRecord':{k:v for k,v in a.items() if any(t in k for t in ['이미지','평면도','경로','네이버'])}})
 host=a.get('이미지도메인URL','');path=a.get('기본컨텐츠경로','');filename=a.get('기본평면도이미지파일명','')
 if host=='https://file.kbland.kr/image' and filename:
  url=host.rstrip('/')+'/'+path.strip('/')+'/'+filename
  r=s.get(url,stream=True,timeout=30,allow_redirects=False);out.append({'publicImageUrl':url,'status':r.status_code,'contentType':r.headers.get('Content-Type')});r.close()
except (requests.RequestException,KeyError,ValueError,TypeError) as e:out.append({'error':type(e).__name__})
(OUT/'kb-query-probe.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8')
print('Published KB contracts inspected',flush=True)
