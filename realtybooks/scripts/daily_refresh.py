"""Token-free collector orchestration with rollback and a compact GPT status file."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import json,sys,subprocess,hashlib,tempfile,shutil
ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'data/sources';TZ=timezone(timedelta(hours=9))
def now():return datetime.now(TZ).isoformat(timespec='seconds')
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def count(d):
 if not isinstance(d,dict):return 0
 for key in ['rows','elements','features']:
  if isinstance(d.get(key),list):return len(d[key])
 if isinstance(d.get('datasets'),list):return sum(len(x.get('records',[])) for x in d['datasets'])
 return 0
def acceptable(old,new):
 if not isinstance(new,dict) or new.get('error'):return False
 if any(x.get('status')=='failed' for x in new.get('sources',{}).values() if isinstance(x,dict)):return False
 a,b=count(old),count(new)
 if not a and not b and not any(k in new for k in ['rows','elements','features','datasets']):return bool(new)
 return b>=max(1,int(a*.9)) if a else b>0
def main():
 status={'startedAt':now(),'mode':'script-only-no-model-api','steps':[],'manualReview':['Development interpretations and verified type mappings retain their evidence dates; source changes require review.'],'site':'https://jangfox136.github.io/bundang-suji-report/realtybooks/'}
 steps=[('asking-index',['collect_asking_index.py'],120),('registry',['collect_enrichment.py'],720),('kapt',['collect_kapt_basics.py'],240),('trades',['collect_bundang.py','trades'],900),('daangn',['refresh_portal.py'],900),('hogang',['collect_hogang_public.py'],600),('kb',['collect_kb_public.py'],600),('map',['collect_geo_extract.py'],900),('lh-plans',['collect_lh_plans.py'],600),('rental-plans',['collect_rental_extra.py'],360),('hayan-plan',['collect_hayan_plan.py'],180)]
 for name,args,timeout in steps:
  before={p:p.read_bytes() for p in SRC.glob('*') if p.is_file() and p.suffix in ['.json','.geojson']};row={'name':name,'checkedAt':now(),'restored':[]}
  try:
   result=subprocess.run([sys.executable,str(ROOT/'scripts'/args[0]),*args[1:]],cwd=ROOT,capture_output=True,text=True,timeout=timeout)
   row['status']='success' if result.returncode==0 else 'failed';row['exitCode']=result.returncode
   if result.returncode:row['error']=(result.stderr or result.stdout)[-650:]
  except subprocess.TimeoutExpired:row.update(status='failed',error='Collector timeout')
  for p,raw in before.items():
   if p.exists() and p.read_bytes()==raw:continue
   try:valid=acceptable(json.loads(raw),read(p))
   except (ValueError,OSError):valid=False
   if not valid or row['status']=='failed':p.write_bytes(raw);row['restored'].append(p.name)
  if row['restored'] and row['status']=='success':row['status']='partial'
  status['steps'].append(row)
  (ROOT/'data/daily-status.json').write_text(json.dumps(status,ensure_ascii=False),encoding='utf-8')
 status['completedAt']=now();status['status']='success' if all(x['status']=='success' for x in status['steps']) else 'partial'
 (ROOT/'data/daily-status.json').write_text(json.dumps(status,ensure_ascii=False),encoding='utf-8')
 print(json.dumps({'status':status['status'],'steps':[{k:x[k] for k in ['name','status','restored']} for x in status['steps']]},ensure_ascii=False))
if __name__=='__main__':main()
