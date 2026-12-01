"""Read only public script assets referenced by KB's public pages."""
from pathlib import Path
from urllib.parse import urljoin,urlparse
import requests,json,re
from bs4 import BeautifulSoup
OUT=Path(__file__).resolve().parents[1]/'data/sources';s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)';out=[];urls=set()
urls.update(['https://kbland.kr/pc.426a2828dca990b33a81.js','https://kbland.kr/chunk-common.426a2828dca990b33a81.js'])
for url in ['https://kbland.kr/map','https://kbland.kr/se/c/4656']:
 try:
  r=s.get(url,timeout=35,allow_redirects=False);soup=BeautifulSoup(r.text,'html.parser')
  found=[urljoin(url,x['src']) for x in soup.select('script[src]')];urls.update(u for u in found if urlparse(u).hostname=='kbland.kr')
  out.append({'page':url,'status':r.status_code,'scripts':found})
 except requests.RequestException as e:out.append({'page':url,'error':type(e).__name__})
for url in sorted(urls):
 try:
  r=s.get(url,timeout=35,allow_redirects=False);t=r.text;contexts=[]
  for term in ['PropertyListPage','ComplexDetailPage','propList/','매매금액','매물목록','기본평면도노출여부']:
   for m in list(re.finditer(re.escape(term),t))[:8]:contexts.append({'term':term,'text':t[max(0,m.start()-650):m.end()+700]})
  if contexts:out.append({'url':url,'contexts':contexts})
 except requests.RequestException as e:out.append({'url':url,'error':type(e).__name__})
(OUT/'kb-listing-contract.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8')
print('Inspected public listing contracts from',len(urls),'published script assets',flush=True)
