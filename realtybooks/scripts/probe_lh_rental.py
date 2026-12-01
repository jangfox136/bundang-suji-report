"""Inspect public LH floor-plan source markup; do not submit application forms."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import requests,json,re
from bs4 import BeautifulSoup
OUT=Path(__file__).resolve().parents[1]/'data/sources';s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)';rows=[]
for pan,kind in [('2015122300020331','09'),('2015122300014425','07')]:
 url='https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/selectWrtancInfo.do'
 try:
  r=s.get(url,params={'panId':pan,'aisTpCd':kind,'uppAisTpCd':'06','ccrCnntSysDsCd':'03','mi':'1026'},timeout=45,allow_redirects=False);r.raise_for_status();soup=BeautifulSoup(r.text,'html.parser')
  info={'sourceUrl':r.url,'checkedAt':datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds'),'images':[{k:x.get(k) for k in ['src','alt','data-src','onclick'] if x.get(k)} for x in soup.select('img')],'headings':[],'imageContexts':[],'scriptSources':[x.get('src') for x in soup.select('script[src]')]}
  for h in soup.select('h4'):
   if re.search('분당한솔|분당목련|분당청솔|백현[34]|봇들[56]',h.get_text()):
    parents=[]
    for ancestor in list(h.parents)[:1]:parents.append({'tag':ancestor.name,'id':ancestor.get('id'),'class':ancestor.get('class'),'html':str(ancestor)[:13000]})
    info['headings'].append({'title':h.get_text(' ',strip=True),'parents':parents})
  for token in ['평면도','fn_file','fileDown','getCnpCd','imgView','selectWrtanc']:
   info['imageContexts'] += [r.text[max(0,m.start()-220):m.end()+400] for m in list(re.finditer(re.escape(token),r.text))[:8]]
  info['scriptData']=[x.get_text() for x in soup.select('script:not([src])') if re.search('onClickPlanInnerTab|fpImage1|getFilePath\\(|wrtancImage',x.get_text())]
  rows.append(info)
 except requests.RequestException as e:rows.append({'sourceUrl':url,'panId':pan,'error':type(e).__name__})
(OUT/'lh-rental-probe.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
print('Read public LH rental floor-plan documents',flush=True)
