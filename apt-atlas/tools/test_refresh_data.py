import copy
import json
from pathlib import Path
import tempfile
import unittest
from refresh_data import parse_page, fetch_month, apply_records, normalize, months_back, CollectionError, atomic_json

NOW='2026-11-30T21:00:00+09:00'
def row(**kw):
    return dict(aptNm='무지개(2단지)(엘지)',umdNm='구미동',dealYear='2026',dealMonth='11',dealDay='2',floor='4',dealAmount='156,000',excluUseAr='84.8220',dealingGbn='중개거래',**kw)

class CollectorTest(unittest.TestCase):
    def test_money_unit_area_cancellation(self):
        t=normalize(row(cdealType='O',cdealDay='20261120'),NOW)
        self.assertEqual(t['price'],156000)  # KRW 1,560,000,000 in 10,000-won units
        self.assertEqual(t['areaExact'],'84.822')
        self.assertTrue(t['cancelled'])
        with self.assertRaises(CollectionError):
            normalize({'dealAmount':'not a price'},NOW)

    def test_api_errors_and_incomplete_pages(self):
        with self.assertRaises(CollectionError):parse_page(b'<response><header><resultCode>30</resultCode></header></response>')
        class Response:
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def read(self):return b'<response><header><resultCode>000</resultCode></header><body><totalCount>2</totalCount><items/></body></response>'
        with self.assertRaises(CollectionError):fetch_month('never-log-this','41135','202611',opener=lambda *a,**kw:Response())

    def test_window_replacement_cancel_and_legaldong(self):
        d={'complexes':[{'id':'rainbow-2','lawdCode':'41135','legalDong':'구미동','aliases':['무지개(2단지)(엘지)'],'areas':[{'key':'84','listings':[{'price':160000}],'trades':[{'date':'2025-01-01','price':1},{'date':'2026-11-01','price':2}]}]}]}
        old=copy.deepcopy(d)
        rows=[row(),row(cdealType='O'),dict(row(),umdNm='다른동')]
        out=apply_records(d,{'41135':rows},['202611'],NOW)
        self.assertEqual(d,old)
        c=out['complexes'][0]
        self.assertEqual(len(c['areas'][0]['trades']),2)
        self.assertEqual(c['areas'][0]['trades'][0]['price'],156000)
        self.assertEqual(c['areas'][0]['listings'],[{'price':160000}])
        self.assertEqual(len(c['tradeRefresh']['cancelledRows']),1)

    def test_distinct_units_same_date_not_collapsed(self):
        d={'complexes':[{'id':'x','lawdCode':'41135','legalDong':'구미동','aliases':['무지개(2단지)(엘지)'],'areas':[{'key':'84','trades':[]}]}]}
        out=apply_records(d,{'41135':[row(),row()]},['202611'],NOW)
        self.assertEqual(len(out['complexes'][0]['areas'][0]['trades']),2)

    def test_month_rollover_and_atomic_output(self):
        self.assertEqual(months_back('202601',3),['202601','202512','202511'])
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'result.json'
            atomic_json(path,{'한글':True})
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')),{'한글':True})

if __name__=='__main__':unittest.main()
