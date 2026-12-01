from pathlib import Path
import json,unittest,copy
from kb_parser import type_records,public_plans
FIXTURE=Path(__file__).resolve().parents[1]/'tests/fixtures/kb-public-type.json'

class PublicKBTypes(unittest.TestCase):
 def setUp(self):self.row=json.loads(FIXTURE.read_text(encoding='utf-8'))
 def test_exact_types_counts_and_price_separation(self):
  rows=type_records(self.row);a=next(t for t in rows if t['exclusiveArea']==49.83)
  self.assertEqual(a['supplyArea'],70.54);self.assertEqual(a['saleRegistrationCount'],7)
  self.assertEqual(a['naverComplexId'],1705);self.assertNotIn('price',a)
  self.assertTrue(a['galleryUrl'].startswith('https://land.naver.com/'))
 def test_identity_and_inactive_types_are_not_assigned(self):
  self.row['types'][0]['단지기본일련번호']=999
  self.row['types'][1]['사용여부']='0'
  self.assertEqual(len(type_records(self.row)),len(self.row['types'])-2)
 def test_only_public_host_and_source_paths(self):
  rows=public_plans(self.row);self.assertTrue(rows)
  self.assertTrue(all(x['typeMatch']=='exact-source-type-area' and x['exclusiveArea']>0 for x in rows))
  self.row['types'][0]['이미지도메인URL']='https://internal.invalid'
  self.assertNotIn('internal.invalid',json.dumps(public_plans(self.row)))
  for t in self.row['types']:t['평면도노출여부']='0'
  self.assertEqual(public_plans(self.row),[])
 def test_missing_count_is_not_zero(self):
  self.row['types'][0].pop('매매건수',None)
  self.assertIsNone(type_records(self.row)[0]['saleRegistrationCount'])

if __name__=='__main__':unittest.main()
