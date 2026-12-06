import unittest
from unittest.mock import patch,Mock
import requests
from minimum_recovery import PublicSession,collect_daangn_samples
from minimum_health import assess

def response(status=200,text='public'):
 r=requests.Response();r.status_code=status;r.url='https://example.org';r._content=text.encode();return r

class Tests(unittest.TestCase):
 def test_transport_retry_then_success(self):
  s=PublicSession(lambda:float('inf'))
  with patch('requests.Session.get',side_effect=[requests.Timeout('temporary'),response()]) as get,patch('minimum_recovery.time.sleep'):
   self.assertEqual(s.get('https://example.org').status_code,200)
  self.assertEqual(get.call_count,2)
  self.assertEqual(s.audit['example.org']['retries'],1)
 def test_access_denial_is_not_retried_and_other_provider_still_works(self):
  s=PublicSession(lambda:float('inf'))
  with patch('requests.Session.get',side_effect=[response(429),response()]) as get:
   with self.assertRaises(requests.HTTPError):s.get('https://example.org')
   with self.assertRaises(RuntimeError):s.get('https://example.org/next')
   self.assertEqual(s.get('https://other.org').status_code,200)
  self.assertEqual(get.call_count,2)
 def test_current_complex_links_are_owned_and_attributed(self):
  url='https://realty.daangn.com/complexes/123';link='https://realty.daangn.com/articles/456'
  book={'id':'a','legalDong':'정자동','portalUrl':url}
  page={'id':'123','legalDong':'정자동','listingUrls':[link]}
  item={'id':'456','sourceUrl':link,'tradeType':'매매','priceUnit':'만원','price':120000,'exclusiveArea':59.9,'floorNumber':2}
  s=Mock();s.blocked={};s.get.return_value=response()
  with patch('portal_parser.parse_property_page',side_effect=[page,item]),patch('minimum_recovery.time.sleep'):
   samples,audit=collect_daangn_samples([book],s,lambda:float('inf'))
  self.assertEqual(audit['eligibleSampleCount'],1)
  self.assertEqual(samples['a'][0]['price'],120000)
  self.assertEqual(samples['a'][0]['provider'],'당근부동산')
 def test_shared_complex_identity_does_not_assign_prices(self):
  books=[{'id':key,'portalUrl':'https://realty.daangn.com/complexes/123'} for key in ['a','b']]
  samples,audit=collect_daangn_samples(books,Mock(),lambda:float('inf'))
  self.assertEqual(audit['attempted'],0);self.assertEqual(dict(samples),{})
 def test_identity_change_is_not_used(self):
  url='https://realty.daangn.com/complexes/123';s=Mock();s.blocked={};s.get.return_value=response()
  with patch('portal_parser.parse_property_page',return_value={'id':'999','legalDong':'정자동'}),patch('minimum_recovery.time.sleep'):
   samples,audit=collect_daangn_samples([{'id':'a','legalDong':'정자동','portalUrl':url}],s,lambda:float('inf'))
  self.assertEqual(audit['eligibleSampleCount'],0)
 def test_health_never_passes_samples_or_old_day(self):
  row={'complexId':'a','name':'test','areaGroup':59,'complete':False,'sampleMinimum':120000}
  data={'days':[{'date':'2026-12-06','rows':[row]}]}
  self.assertFalse(assess(data,'2026-12-06')['healthy'])
  self.assertFalse(assess(data,'2026-12-07')['healthy'])
  row['complete']=True
  self.assertTrue(assess(data,'2026-12-06')['healthy'])
 def test_time_budget_does_not_starve_the_same_complexes_each_run(self):
  from minimum_recovery import prioritize_sources
  books=[{'id':key} for key in ['a','b','c']]
  status={'steps':[{'name':'daily-minimum','daangnSamples':{'checkedComplexIds':['a','b']}}]}
  self.assertEqual([book['id'] for book in prioritize_sources(books,status)],['c','a','b'])
if __name__=='__main__':unittest.main()
