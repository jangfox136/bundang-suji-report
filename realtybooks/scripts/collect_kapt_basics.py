"""Download K-apt's public weekly basic-information spreadsheet and select Bundang."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from urllib.parse import urlparse,parse_qs,quote
import re,json,io,requests,openpyxl
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'data'/'sources';BASE='https://www.k-apt.go.kr'
NOW=datetime.now(timezone(timedelta(hours=9))).isoformat(timespec='seconds')
s=requests.Session();s.headers['User-Agent']='RealtyBooks/1.0 (+https://github.com/jangfox136/bundang-suji-report)'
start=BASE+'/web/board/webReference/boardList.do?boardType=03&scodeT=01'
r=s.get(start,timeout=60);r.raise_for_status()
r=s.get(BASE+'/web/board/goKaptBasicExcelDownload.do',headers={'Referer':start},timeout=60);r.raise_for_status();page=r.text;notice=r.url
seq=parse_qs(urlparse(notice).query).get('seq',[None])[0]
token=re.search(r'name="_csrf"\s+(?:content|value)="([^"]+)"',page) or re.search(r'id="_csrf"[^>]*content="([^"]+)"',page)
if not seq or not token:raise ValueError('Expected anonymous public notice and CSRF field not found')
r=s.post(BASE+'/web/board/webReference/fileListData.do?seq=BOARD_FILE',json={'boardType':'03','pageNo':1,'seq':int(seq),'scode':'01','_csrf':token[1]},headers={'X-CSRF-TOKEN':token[1],'Referer':notice,'Accept':'application/json','X-Requested-With':'XMLHttpRequest'},timeout=60);r.raise_for_status()
entries=r.json().get('data',[])
attachment=next((x for x in entries if x.get('fileName','').lower().endswith('.xlsx')),None)
if not attachment:raise ValueError('No public XLSX attachment on notice')
url=BASE+'/cmm/file/BOARD/fileDownload.do?key='+str(attachment['seq'])+'&fileName='+quote(attachment['fileName'])
r=s.get(url,headers={'Referer':notice},timeout=180);r.raise_for_status();wb=openpyxl.load_workbook(io.BytesIO(r.content),read_only=True,data_only=True)
selected=[];headers=None
for ws in wb:
 ws.reset_dimensions()
 for row in ws.iter_rows(values_only=True):
  cells=['' if v is None else str(v).strip() for v in row]
  header_cells=[re.sub(r'\s+','',x) for x in cells]
  if headers is None and sum(bool(x) for x in cells)>=5 and any('단지명' in x or 'kaptname' in x.lower() for x in header_cells):headers=header_cells;continue
  if headers and any('분당구' in x or '성남분당' in x for x in cells):
   value={k:v for k,v in zip(headers,cells) if k and not re.search('전화|연락|팩스|이메일|담당자',k)};selected.append(value)
(OUT/'kapt-basic-probe.json').write_text(json.dumps({'sheets':wb.sheetnames,'headers':headers,'selectedCount':len(selected),'fileName':attachment['fileName']},ensure_ascii=False),encoding='utf-8')
(OUT/'kapt-basics.json').write_text(json.dumps({'source':notice,'downloadUrl':url,'fileName':attachment['fileName'],'collectedAt':NOW,'columns':headers,'rows':selected},ensure_ascii=False,separators=(',',':')),encoding='utf-8')
print('Bundang official K-apt basic records:',len(selected),headers,flush=True)
