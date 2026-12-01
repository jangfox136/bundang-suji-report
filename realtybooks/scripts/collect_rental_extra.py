"""Inspect other official rental-operator pages and render exact PDF plans."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from urllib.parse import urljoin
import requests,json,re,base64
from bs4 import BeautifulSoup
import fitz
ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'data/sources';DEST=ROOT/'assets/official';DEST.mkdir(parents=True,exist_ok=True)
s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)';NOW=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds');out=[];plans=[];previews=[]
for url in ['https://www.geps.or.kr/bizInformation_housingBiz_rentalAPT','https://www.kohom.or.kr/moffice/0205002/MM001002.do','https://www.kohom.or.kr/moffice/0215004/MM001002.do']:
 try:
  r=s.get(url,timeout=45,allow_redirects=False);r.raise_for_status();soup=BeautifulSoup(r.text,'html.parser')
  rows=[str(x) for x in soup.select('tr') if '판교원마을' in x.get_text()]
  if 'geps' in url:
   for row in soup.select('tr'):
    if '판교원마을' not in row.get_text():continue
    for a in row.select('a[onclick]'):
     m=re.search(r"pop_modalHouse\('([^']+)'",a['onclick'])
     if not m:continue
     image_url=urljoin(url,m[1]);f=s.get(image_url,timeout=35,allow_redirects=False);f.raise_for_status()
     doc=fitz.open(stream=f.content,filetype='png');previews.append({'title':'판교원8 '+a.get_text(' ',strip=True),'sourceUrl':image_url,'image':'data:image/png;base64,'+base64.b64encode(doc[0].get_pixmap().tobytes('png')).decode()})
  if 'kohom' in url:rows=[str(x.parent)[:16000] for x in soup.select('img') if '평형' in x.get('alt','') or '구조' in x.get('alt','')]
  out.append({'url':r.url,'status':r.status_code,'rows':rows,'imageTags':[str(x) for x in soup.select('img') if re.search('평면|평형|구조',x.get('alt',''))]})
 except requests.RequestException as e:out.append({'url':url,'error':type(e).__name__})
url='https://apply.lh.or.kr/lhapply/lhFile.do?fileid=67584339'
try:
 r=s.get(url,timeout=45,allow_redirects=False);r.raise_for_status();doc=fitz.open(stream=r.content,filetype='pdf')
 for page_no,p in enumerate(doc):
  text=p.get_text()
  if '분당목련1' not in text or '26.37' not in text or '평면도' not in text:continue
  matches=[]
  for area in [26.37,31.32]:
   found=p.search_for('전용 '+str(area))
   if found:matches.append((area,found[0]))
  matches.sort(key=lambda x:x[1].y0)
  for j,(area,rect) in enumerate(matches):
   end=matches[j+1][1].y0-8 if j+1<len(matches) else p.rect.height-45
   target=DEST/f'mokryeon1-{area}.png';p.get_pixmap(matrix=fitz.Matrix(2,2),clip=fitz.Rect(25,rect.y0-8,p.rect.width-25,end)).save(target)
   plans.append({'name':'목련마을주공1단지','address':'경기도 성남시 분당구 판교로 607','sourceUrl':url,'checkedAt':NOW,'plans':[{'url':'assets/official/'+target.name,'provider':'LH청약플러스','exclusiveArea':area,'typeLabel':str(area),'variant':'공식 PDF 평면도 발췌','sourceUrl':url+'#page='+str(page_no+1),'typeMatch':'exact-source-type-area','rights':'공식 공개 PDF 해당 평면도 영역 그대로 렌더링'}]})
  if matches:previews.append({'title':'목련1 공식 PDF','page':page_no+1,'text':text[:3000],'image':'data:image/png;base64,'+base64.b64encode(p.get_pixmap(matrix=fitz.Matrix(.8,.8)).tobytes('png')).decode()})
 out.append({'pdfUrl':url,'pageCount':len(doc),'matchedPlans':len(plans),'planPageTexts':[{'page':i+1,'text':p.get_text()[:3500]} for i,p in enumerate(doc) if '평면도' in p.get_text()]})
except (requests.RequestException,ValueError,RuntimeError) as e:out.append({'url':url,'error':type(e).__name__})
(SRC/'rental-extra-probe.json').write_text(json.dumps(out,ensure_ascii=False),encoding='utf-8')
(SRC/'rental-extra-plans.json').write_text(json.dumps({'collectedAt':NOW,'rows':plans},ensure_ascii=False),encoding='utf-8')
(SRC/'rental-extra-previews.json').write_text(json.dumps(previews,ensure_ascii=False),encoding='utf-8')
print('Official extra rental source inspection:',len(out),'plans:',len(plans),flush=True)
