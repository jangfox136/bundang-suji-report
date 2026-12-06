import unittest
from unittest.mock import patch
import daily_minimum
from daily_minimum import normalize,collect,coverage_status,public_samples,normalize_hogang,collect_public_samples,verified_area_pair,collect_naver,retain_same_day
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


 def test_hogang_sample_requires_sale_open_numeric_fields_and_identity(self):
  item={'aptHash':'abc','itemId':123,'tradeType':0,'itemStatus':'open',
        'deposit':200000,'sizeM2':84.99,'floor':9}
  source='https://hogangnono.com/apt/abc'
  self.assertEqual(normalize_hogang(item,'now',source)['price'],200000)
  for update in [{'tradeType':1},{'tradeType':False},{'itemStatus':'closed'},
                 {'aptHash':'other'},{'deposit':'200000'},{'deposit':True},
                 {'sizeM2':None},{'floor':'중층'},{'floor':1},{'floor':True}]:
   self.assertIsNone(normalize_hogang({**item,**update},'now',source))
 def test_shared_provider_complex_is_not_assigned_to_one_book(self):
  observation={'provider':'호갱노노','sourceUrl':'https://hogangnono.com/api/v2/apts/abc/items',
               'pageUrl':'https://hogangnono.com/apt/abc'}
  books=[{'id':'a','marketObservations':[observation]},
         {'id':'b','marketObservations':[observation]}]
  samples,audit=collect_public_samples(books,Session([]))
  self.assertEqual(dict(samples),{})
  self.assertEqual(audit['attempted'],0)
  self.assertEqual(audit['errors']['provider complex ownership unresolved'],1)


 def test_provider_area_requires_recorded_exclusive_supply_pair(self):
  book={'sourceTypes':[{'exclusiveArea':84.99,'supplyArea':104.16}]}
  self.assertTrue(verified_area_pair({'sizeM2':84.99,'sizeContractM2':104.16},book))
  self.assertFalse(verified_area_pair({'sizeM2':104.16,'sizeContractM2':84.99},book))
  self.assertFalse(verified_area_pair({'sizeM2':84.99,'sizeContractM2':110.5},book))
  self.assertFalse(verified_area_pair({'sizeM2':84.99},book))


 def test_live_provider_sample_keeps_source_identity_and_original_response_time(self):
  url='https://hogangnono.com/api/v2/apts/abc/items'
  book={'id':'a','sourceTypes':[{'exclusiveArea':84.99,'supplyArea':104.16}],
        'marketObservations':[{'provider':'호갱노노','sourceUrl':url,
                              'pageUrl':'https://hogangnono.com/apt/abc'}]}
  item={'aptHash':'abc','itemId':123,'tradeType':0,'itemStatus':'open',
        'deposit':200000,'sizeM2':84.99,'sizeContractM2':104.16,'floor':9}
  samples,audit=collect_public_samples([book],Session([Response({'data':{'aptItems':[item]}})]))
  self.assertEqual(audit['eligibleSampleCount'],1)
  self.assertEqual(samples['a'][0]['sourceUrl'],'https://hogangnono.com/apt/abc')
  self.assertEqual(samples['a'][0]['provider'],'호갱노노')
  self.assertEqual(samples['a'][0]['scope'],'provider-public-sample')

 def test_default_run_never_requests_retired_naver_host(self):
  with patch.dict('os.environ',{},clear=True), patch.object(daily_minimum,'collect',side_effect=AssertionError('Retired host requested')):
   results,stop,status=collect_naver({'123':{'book'}},Session([]),'now')
  self.assertFalse(results['123'][1])
  self.assertIn('provider disabled:',results['123'][3])
  self.assertIsNone(stop)
  self.assertIsNone(status)
 def test_explicit_diagnostic_can_enable_direct_provider(self):
  with patch.object(daily_minimum,'collect',return_value=([],True,[],None)) as request:
   results,stop,status=collect_naver({'123':{'book'}},Session([]),'now',enabled=True)
  request.assert_called_once()
  self.assertTrue(results['123'][1])

 def test_failed_retry_retains_sample_original_evidence_time(self):
  winner={'price':200000,'checkedAt':'2026-12-06T11:32:04+09:00'}
  old={'complexId':'a','areaGroup':84,'complete':False,'sampleMinimum':200000,
       'sampleWinner':winner,'sampleCount':1}
  failed={'complexId':'a','areaGroup':84,'complete':False,'sampleMinimum':None,
          'sampleWinner':None,'reason':'source unavailable'}
  rows=retain_same_day([old],[failed],'2026-12-06T16:00:00+09:00')
  self.assertEqual(rows[0]['sampleMinimum'],200000)
  self.assertEqual(rows[0]['sampleWinner']['checkedAt'],winner['checkedAt'])
  self.assertEqual(rows[0]['latestAttemptError'],'source unavailable')
  self.assertEqual(coverage_status([failed]),'failed')
 def test_new_valid_sample_replaces_prior_without_carrying_low_price(self):
  old={'complexId':'a','areaGroup':84,'complete':False,'sampleMinimum':200000,
       'sampleWinner':{'price':200000}}
  current={**old,'sampleMinimum':210000,'sampleWinner':{'price':210000}}
  self.assertIs(retain_same_day([old],[current],'now')[0],current)


 def test_partial_pages_survive_later_transport_failure(self):
  import requests
  from unittest.mock import Mock
  session=Session([]);session.get=Mock(side_effect=[Response({'articleList':[self.item()],'isMoreData':True}),requests.Timeout('temporary')])
  with patch.object(daily_minimum.time,'sleep'):
   rows,complete,pages,error=collect('1',session,'now')
  self.assertEqual(len(rows),1);self.assertFalse(complete);self.assertEqual(len(pages),1)
  self.assertIn('Timeout',error)
 def test_session_access_denial_is_recorded_and_stops_provider(self):
  import requests
  from unittest.mock import Mock
  response=requests.Response();response.status_code=403;response.url='https://new.land.naver.com/api/articles/complex/1'
  error=requests.HTTPError('access restricted',response=response)
  session=Session([]);session.get=Mock(side_effect=error)
  with patch.object(daily_minimum.time,'sleep'):
   results,stop,status=collect_naver({'1':{'a'},'2':{'b'}},session,'now',enabled=True)
  self.assertEqual(session.get.call_count,1);self.assertEqual(status,403)
  self.assertFalse(results['1'][1]);self.assertIn('not attempted',results['2'][3])
if __name__=='__main__':unittest.main()

