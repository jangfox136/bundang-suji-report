import unittest
from daily_minimum import normalize,collect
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
if __name__=='__main__':unittest.main()
