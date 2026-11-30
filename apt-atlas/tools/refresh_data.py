"""Fetch MOLIT trades once per district/month; publish only a complete collection.

MOLIT_SERVICE_KEY must be a decoded data.go.kr service key. No credentials are
written to output, error messages, browser assets, caches, or command arguments.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import tempfile
import time
from urllib.parse import urlencode, unquote
from urllib.request import urlopen
import xml.etree.ElementTree as ET

ENDPOINT = 'https://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev'
SOURCE = 'https://www.data.go.kr/data/15126468/openapi.do'
KST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parents[1]

class CollectionError(Exception):
    pass

def months_back(end: str, count: int) -> list[str]:
    if len(end) != 6 or not end.isdigit() or not 1 <= int(end[4:]) <= 12:
        raise CollectionError('end-month must be YYYYMM')
    if not 1 <= count <= 240:
        raise CollectionError('months must be between 1 and 240')
    serial = int(end[:4]) * 12 + int(end[4:]) - 1
    return [f'{(serial-i)//12:04d}{(serial-i)%12+1:02d}' for i in range(count)]

def text_of(item, key, default=''):
    return (item.findtext(key) or default).strip()

def parse_page(body: bytes) -> tuple[list[dict], int]:
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        raise CollectionError('API response is not valid XML') from None
    code = root.findtext('.//resultCode')
    if code not in ('000', '00', '0000'):
        # Never include raw API errors: a proxy may echo a credential-bearing URL.
        raise CollectionError('API returned a non-success result; check key approval and quota')
    try:
        total = int(root.findtext('.//totalCount'))
    except (ValueError, TypeError):
        raise CollectionError('API totalCount missing or invalid') from None
    items = [{child.tag: (child.text or '').strip() for child in item} for item in root.findall('.//items/item')]
    if total < 0:
        raise CollectionError('API totalCount negative')
    return items, total

def fetch_month(key, district, month, opener=urlopen):
    all_items, page, expected = [], 1, None
    fingerprints = set()
    while True:
        params = {'serviceKey':unquote(key), 'LAWD_CD':district, 'DEAL_YMD':month, 'pageNo':page, 'numOfRows':1000}
        body = None
        for attempt in range(3):
            try:
                with opener(ENDPOINT + '?' + urlencode(params), timeout=40) as response:
                    body = response.read()
                break
            except Exception:
                if attempt == 2:
                    raise CollectionError(f'Network collection failed: district {district}, month {month}, page {page}') from None
                time.sleep(attempt + 1)
        items, total = parse_page(body)
        if expected is None:
            expected = total
        elif expected != total:
            raise CollectionError('API total changed during paging; retry the collection')
        if not items and len(all_items) < expected:
            raise CollectionError('API returned an empty page before all records were fetched')
        fingerprint = json.dumps(items, ensure_ascii=False, sort_keys=True)
        if items and fingerprint in fingerprints:
            raise CollectionError('API repeated a page; refusing an incomplete collection')
        fingerprints.add(fingerprint)
        all_items.extend(items)
        if len(all_items) >= expected:
            if len(all_items) != expected:
                raise CollectionError('API row count does not match totalCount')
            return all_items
        page += 1
        if page > 100:
            raise CollectionError('Paging limit exceeded')

def normalize(item, observed_at):
    try:
        price = int(item['dealAmount'].replace(',', '').strip())
        area = Decimal(item['excluUseAr'])
        date = datetime(int(item['dealYear']),int(item['dealMonth']),int(item['dealDay'])).date().isoformat()
        floor = str(int(item['floor']))
    except (KeyError, ValueError, InvalidOperation):
        raise CollectionError('A matched apartment record contains invalid fields') from None
    if price <= 0 or area <= 0:
        raise CollectionError('Price and exclusive area must be positive')
    cancel = item.get('cdealType','').strip() == 'O' or bool(item.get('cdealDay','').strip())
    # Do not deduplicate by date/area/floor: separate units may share all of them.
    return {'date':date, 'area':float(area), 'areaExact':format(area.normalize(),'f'),
            'floor':floor, 'price':price, 'source':'국토교통부 공식 API',
            'sourceUrl':SOURCE, 'verification':'공식 API 수집', 'cancelled':cancel,
            'cancelledAt':item.get('cdealDay') or None, 'tradeType':item.get('dealingGbn','미확인'),
            'registrationDate':item.get('rgstDate') or None,
            'apartmentName':item.get('aptNm'), 'aptSeq':item.get('aptSeq') or None,
            'observedAt':observed_at}

def apply_records(data, records_by_district, months, observed_at):
    # Work on a copy so malformed responses cannot partially mutate the archive.
    result = json.loads(json.dumps(data))
    period = set(months)
    for complex_ in result['complexes']:
        rows = [r for r in records_by_district[complex_['lawdCode']]
                if r.get('umdNm','').strip()==complex_['legalDong'] and r.get('aptNm','').strip() in complex_['aliases']]
        normalized = [normalize(row, observed_at) for row in rows]
        cancelled = [r for r in normalized if r['cancelled']]
        for row in normalized:
            area_key = str(int(Decimal(row['areaExact'])))
            if not any(a['key']==area_key for a in complex_['areas']):
                complex_['areas'].append({'key':area_key,'label':area_key+'㎡','kbCount':None,'coverage':'unobserved','listings':[],'trades':[]})
        for area in complex_['areas']:
            # Replace the freshly queried window, preserving older observations.
            previous = [t for t in area['trades'] if t['date'][:7].replace('-','') not in period]
            fresh = [r for r in normalized if not r['cancelled'] and str(int(Decimal(r['areaExact'])))==area['key']]
            area['trades'] = sorted(previous+fresh,key=lambda r:r['date'],reverse=True)
            area['tradeCoverage'] = {'source':SOURCE,'queriedMonths':months,'fetchedAt':observed_at,
                                     'matchedRows':len(fresh),'status':'complete-api-window',
                                     'note':'단지명 별칭·법정동 매칭 범위. 직거래·극저층은 화면에서 별도 평가 필요.'}
        complex_['tradeRefresh'] = {'fetchedAt':observed_at,'matchedRows':len(rows),
                                    'cancelledRows':cancelled,'aliasMatched':bool(rows),
                                    'status':'matched' if rows else 'no-alias-match-review-required'}
    # snapshotAt describes the listings snapshot. Do not make old listings fresh.
    result['tradesUpdatedAt'] = observed_at
    return result

def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix='.atlas-', suffix='.json')
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(value,f,ensure_ascii=False,indent=2)
            f.write('\n')
        os.replace(temporary,path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--months',type=int,default=12)
    parser.add_argument('--end-month',default=datetime.now(KST).strftime('%Y%m'))
    parser.add_argument('--data',type=Path,default=ROOT/'data'/'complexes.json')
    args=parser.parse_args()
    try:
        key=os.environ.get('MOLIT_SERVICE_KEY','').strip()
        if not key:
            raise CollectionError('MOLIT_SERVICE_KEY is missing. Register the data.go.kr key as a GitHub Actions secret.')
        months=months_back(args.end_month,args.months)
        data=json.loads(args.data.read_text(encoding='utf-8'))
        records={}
        for district in sorted({c['lawdCode'] for c in data['complexes']}):
            rows=[]
            for month in months:
                page=fetch_month(key,district,month)
                rows.extend(page)
                print(f'Collected district={district} month={month} rows={len(page)}')
            records[district]=rows
        timestamp=datetime.now(KST).isoformat(timespec='seconds')
        updated=apply_records(data,records,months,timestamp)
        # No alias match must be reviewed before replacing a real archive.
        missing=[c['id'] for c in updated['complexes'] if not c['tradeRefresh']['aliasMatched']]
        if missing:
            raise CollectionError('No matching records for '+', '.join(missing)+'. Verify aliases or select a longer collection window; output unchanged.')
        atomic_json(args.data,updated)
        print('Trade archive updated. Listings, plans, discussions and their timestamps were not refreshed.')
    except (CollectionError, OSError, ValueError, KeyError) as error:
        if isinstance(error,CollectionError):
            print(str(error))
        else:
            print('Collection or validation failed; output unchanged.')
        return 1
    return 0

if __name__=='__main__':
    raise SystemExit(main())
