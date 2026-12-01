"""Collect public LH notice type tables and original plan attachments."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from urllib.parse import urljoin
import requests,json,re,time,base64
from bs4 import BeautifulSoup
import fitz
ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'data/sources';DEST=ROOT/'assets/lh';DEST.mkdir(parents=True,exist_ok=True)
s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
NOW=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds');rows=[];errors=[];previews=[]
for pan,kind in [('2015122300020331','09'),('2015122300014425','07'),('2015122300019938','08'),('2015122300017989','07'),('2015122300012544','10')]:
 try:
  r=s.get('https://apply.lh.or.kr/lhapply/apply/wt/wrtanc/selectWrtancInfo.do',params={'panId':pan,'aisTpCd':kind,'uppAisTpCd':'06','ccrCnntSysDsCd':'03','mi':'1026'},timeout=45,allow_redirects=False);r.raise_for_status()
  soup=BeautifulSoup(r.text,'html.parser');m=re.search(r"(?m)^\s*var wrtancFloorplan = JSON.parse\('([^\n]+)'\);",r.text)
  if not m:raise ValueError('Public LH floor-plan metadata missing')
  groups=json.loads(m[1]);page=r.url
  for i,attachments in enumerate(groups):
   section=soup.find(id='wrtancSbdTab'+str(i))
   if not section:continue
   title=section.find('h4').get_text(' ',strip=True);address=next((x.get_text(' ',strip=True).split('소재지 :',1)[-1].strip() for x in section.select('li') if '소재지 :' in x.get_text()),'')
   if '분당구' not in address:continue
   types={}
   header=[x.get_text('',strip=True) for x in section.select('table thead th')]
   hh_idx=next((i for i,h in enumerate(header) if h=='세대수'),None)
   for tr in section.select('table tbody tr'):
    cells=tr.find_all(['th','td'],recursive=False)
    if len(cells)>=3:
     try:types[cells[0].get_text(strip=True)]={'exclusiveArea':float(cells[1].get_text(strip=True)),'households':int(cells[hh_idx].get_text(strip=True).replace(',','')) if hh_idx is not None else None}
     except ValueError:pass
   row={'name':title,'address':address,'sourceUrl':page,'checkedAt':NOW,'plans':[],'documents':[]}
   for a in attachments:
    label=str(a.get('htyNna',''));typ=types.get(label);fileid=str(a.get('cmnAhflSn') or '')
    if not typ or not fileid.isdigit():continue
    if fileid=='29622765':
     errors.append({'fileId':fileid,'error':'Visual source conflict: attachment labeled Mokryeon shows Cheongsol 31.50 plan; excluded'});continue
    url='https://apply.lh.or.kr/lhapply/lhFile.do?fileid='+fileid
    time.sleep(.4);f=s.get(url,timeout=45,allow_redirects=False);f.raise_for_status();content_type=f.headers.get('Content-Type','')
    suffix=Path(a.get('cmnPhyAhflNm','')).suffix.lower();name=f'{fileid}{suffix}'
    if suffix=='.pdf' and f.content.startswith(b'%PDF'):
     document=fitz.open(stream=f.content,filetype='pdf');files=[]
     for page_no,p in enumerate(document):
      target=DEST/f'{fileid}-{page_no+1}.png';p.get_pixmap(matrix=fitz.Matrix(1.7,1.7)).save(target);files.append('assets/lh/'+target.name)
      if len(previews)<8:previews.append({'title':title,'fileId':fileid,'page':page_no+1,'text':p.get_text()[:2500],'image':'data:image/png;base64,'+base64.b64encode(p.get_pixmap(matrix=fitz.Matrix(.8,.8)).tobytes('png')).decode()})
      if fileid=='28744588' and '26.40' in p.get_text():
       headings=p.search_for('전용 26.40')
       if headings:
        target=DEST/f'{fileid}-plan.png';clip=fitz.Rect(30,headings[0].y0-6,p.rect.width-30,p.rect.height-65);p.get_pixmap(matrix=fitz.Matrix(2,2),clip=clip).save(target)
        row['plans'].append({'url':'assets/lh/'+target.name,'provider':'LH청약플러스','exclusiveArea':26.4,'typeLabel':'26','variant':'공식 PDF 평면도 발췌','sourceUrl':page,'attachmentUrl':url,'typeMatch':'exact-source-type-area','rights':'LH 공식 도면 PDF의 해당 평면도 영역 그대로 렌더링'})
     row['documents'].append({'fileId':fileid,'typeLabel':label,**typ,'sourceUrl':url,'pages':files,'description':a.get('ahflDesc')})
    elif suffix in ['.jpg','.jpeg','.png'] and (f.content.startswith(b'\x89PNG') or f.content.startswith(b'\xff\xd8')):
     target=DEST/name;target.write_bytes(f.content)
     plan={'url':'assets/lh/'+name,'provider':'LH청약플러스','exclusiveArea':typ['exclusiveArea'],'households':typ['households'],'typeLabel':label,'variant':'공식 공고 도면','sourceUrl':page,'attachmentUrl':url,'typeMatch':'exact-source-type-area','rights':'LH 공식 공개 공고 도면 · 실제 세대 구조와 대조'};row['plans'].append(plan)
     if len(previews)<8:
      doc=fitz.open(stream=f.content,filetype=suffix[1:]);pix=doc[0].get_pixmap();pix.shrink(1);previews.append({'title':title,'fileId':fileid,'image':'data:image/png;base64,'+base64.b64encode(pix.tobytes('png')).decode()})
    else:errors.append({'sourceUrl':url,'error':'Unexpected attachment format','status':f.status_code,'contentType':content_type})
   rows.append(row)
 except Exception as e:errors.append({'panId':pan,'error':str(e)[:180]})
(SRC/'lh-plans.json').write_text(json.dumps({'source':'https://apply.lh.or.kr','collectedAt':NOW,'rows':rows,'errors':errors},ensure_ascii=False),encoding='utf-8')
(SRC/'lh-plan-previews.json').write_text(json.dumps(previews,ensure_ascii=False),encoding='utf-8')
print('LH records:',len(rows),'plans:',sum(len(x['plans']) for x in rows),'documents:',sum(len(x['documents']) for x in rows),'errors:',errors,flush=True)
