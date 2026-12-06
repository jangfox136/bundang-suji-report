import unittest
from daily_minimum import normalize,collect,coverage_status,public_samples
class Response:
 status_code=200;url='public-test'
 def __init__(self,data):self.data=data
 def json(self):return self.data
 def raise_for_status(self):pass
class Session:
 def __init__(self,pages):self.pages=iter(pages)
 def get(self,*a,**k):return next(self.pages)
class Tests(unittest.TestCase):
 def item(self,**kw):return dict(articleNo='1',tradeTypeCode='A1',area2='59.98',dealOrWarrantPrc='18억 5,000',floorInfo='2/15',**kw)
 def test_prices_and_floors(self):
  a=self.item();self.assertEqual(normalize(a,'now')['price'],185000)
  for raw,expected in [('1/15',1),('저/15',None),('B1/15',None),('15/15',15)]:
   a['floorInfo']=raw;self.assertEqual(normalize(a,'now')['floor'],expected)
 def test_full_pagination_and_duplicate(self):
  s=Session([Response({'articleList':[self.item()],'isMoreData':True}),Response({'articleList':[self.item()],'isMoreData':False})])
  vals,ok,pages,error=collect('1',s,'now');self.assertTrue(ok);self.assertEqual(len(vals),1);self.assertEqual(len(pages),2)
 def test_denial(self):
  r=Response({});r.status_code=403
  self.assertEqual(collect('1',Session([r]),'now')[3],'access-limited')
 def test_unknown_schema_not_empty(self):
  with self.assertRaises(ValueError):collect('1',Session([Response({})]),'now')

 def test_acquisition_failure_is_not_success(self):
  self.assertEqual(coverage_status([{'complete':False,'sampleMinimum':None}]),'failed')
  self.assertEqual(coverage_status([{'complete':False,'sampleMinimum':123000}]),'partial')
  self.assertEqual(coverage_status([{'complete':True,'minimum':None}]),'success')
  self.assertEqual(coverage_status([]),'failed')
 def test_public_sample_requires_exact_fields_and_original_date(self):
  item={'tradeType':'매매','priceUnit':'만원','price':120000,'exclusiveArea':59.9,
        'floorNumber':2,'checkedAt':'2026-12-05T23:00:00+09:00',
        'sourceUrl':'https://example.com/listing/1','provider':'테스트'}
  self.assertEqual(public_samples({'listings':[item]},'2026-12-05')[0]['price'],120000)
  for update in [{'floorNumber':1},{'floorNumber':True},{'floorNumber':'중층'},
                 {'priceUnit':'원'},{'tradeType':'전세'},{'exclusiveArea':None},
                 {'checkedAt':'2026-12-04T23:00:00+09:00'},{'checkedAt':'2026-12-05'}]:
   self.assertEqual(public_samples({'listings':[{**item,**update}]},'2026-12-05'),[])
 def test_public_sample_uses_kst_day(self):
  item={'tradeType':'매매','priceUnit':'만원','price':120000,'exclusiveArea':59.9,
        'floorNumber':2,'checkedAt':'2026-12-05T18:00:00Z',
        'sourceUrl':'https://example.com/listing/1'}
  self.assertEqual(public_samples({'listings':[item]},'2026-12-05'),[])
  self.assertEqual(len(public_samples({'listings':[item]},'2026-12-06')),1)

if __name__=='__main__':unittest.main()
