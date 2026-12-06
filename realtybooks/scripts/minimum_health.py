"""Fail incomplete coverage independently of publishing usable observations."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
import json,os,sys
def assess(data,today):
 day=next((d for d in data.get('days',[]) if d['date']==today),None)
 rows=day.get('rows',[]) if day else []
 verified=sum(bool(r.get('complete')) for r in rows)
 prices=sum(r.get('minimum') is not None or r.get('sampleMinimum') is not None for r in rows)
 return {'date':today,'totalRows':len(rows),'verifiedRows':verified,'priceRows':prices,
         'missingPriceRows':len(rows)-prices,'healthy':bool(rows) and verified==len(rows),
         'missingScopes':[{'complexId':r['complexId'],'name':r['name'],'areaGroup':r['areaGroup']}
                          for r in rows if not r.get('complete')]}
if __name__=='__main__':
 root=Path(__file__).resolve().parents[1]
 today=datetime.now(timezone(timedelta(hours=9))).date().isoformat()
 result=assess(json.loads((root/'data/daily-minimum.json').read_text(encoding='utf-8')),today)
 lines=[f"## Daily minimum coverage — {today} KST",
        f"Verified scopes: {result['verifiedRows']}/{result['totalRows']}; scopes with observed prices: {result['priceRows']}; without prices: {result['missingPriceRows']}.",
        'Provider samples and older observations are not verified census coverage.','','| Complex | Exclusive area group |','|---|---|']
 lines += [f"| {r['name']} | {r['areaGroup']}㎡ |" for r in result['missingScopes']]
 print(json.dumps({k:v for k,v in result.items() if k!='missingScopes'},ensure_ascii=False))
 if os.environ.get('GITHUB_STEP_SUMMARY'):
  with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as stream:stream.write('\n'.join(lines)+'\n')
 if '--summary' not in sys.argv and not result['healthy']:
  raise SystemExit('Daily coverage incomplete. Missing scopes remain visible; next scheduled run will retry.')
