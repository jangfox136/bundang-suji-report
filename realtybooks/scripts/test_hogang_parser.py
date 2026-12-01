import unittest,json
from hogang_parser import public_reviews,property_document
class Tests(unittest.TestCase):
 def test_omits_people_and_hidden_comments(self):
  d=public_reviews({'data':{'total':90,'data':[{'id':1,'name':'private-name','userHash':'private-id','content':'탄천 산책과 주차','date':'2026-11-01'},{'content':'누수','isBlinded':True}]}},'https://hogangnono.com/apt/test')
  self.assertEqual(d['count'],1);self.assertEqual(d['from'],'2026-11-01');self.assertEqual(next(x['mentions'] for x in d['topics'] if x['topic']=='주차'),1)
  text=json.dumps(d);self.assertNotIn('private-name',text);self.assertNotIn('private-id',text);self.assertNotIn('탄천 산책',text)
 def test_own_plan_area_and_coordinates(self):
  payload={'altState':{'AptStore':{'detail':{'id':'test','region_code':'4113511400','name':'단지','address':'구미동 202','lat':37.33,'lng':127.11,'area':[{'private_area':49.83,'public_area':70.54,'images':[{'url':'https://image.example/49.png','title':'기본형'}]}]}}},'queryState':{'queries':[]}}
  h='<script id="__HGNN_DATA__">'+json.dumps(payload)+'</script>';d=property_document(h,'https://hogangnono.com/apt/test','구미동')
  self.assertEqual(d['plans'][0]['exclusiveArea'],49.83);self.assertEqual(d['coordinates'],[127.11,37.33])
  with self.assertRaises(ValueError):property_document(h,'https://hogangnono.com/apt/other','구미동')
if __name__=='__main__':unittest.main()
